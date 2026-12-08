"""Offline tests for the rules bot (rules/). No network, no keys: the broker is faked.
Run:  python -m unittest tests.test_rules -v"""
import json
import pathlib
import tempfile
import unittest

import numpy as np
import pandas as pd

from rules import signals as sg
from rules import sync_signals
from rules.bot import Bot

ROOT = pathlib.Path(__file__).resolve().parents[1]


def bars(n=400, end="2026-12-07", trend=0.001, seed=0, syms=("QQQ", "GLD", "SPY", "XLF")):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(end=end, periods=n)
    out = {k: {} for k in "OHLC"}
    for s in syms:
        c = 100 * np.exp(np.cumsum(rng.normal(trend, 0.01, n)))
        out["C"][s], out["O"][s] = c, c * 0.999
        out["H"][s], out["L"][s] = c * 1.01, c * 0.99
    return {k: pd.DataFrame(v, index=idx) for k, v in out.items()}


class FakeBroker:
    def __init__(self, b, equity=100_000, last=100_000, positions=None):
        self.b, self.eq, self.last = b, equity, last
        self.pos = positions or {}
        self.orders, self.status = {}, {}
        self.cancelled = []

    def clock(self):
        return {"is_open": False}

    def daily_bars(self, syms):
        return self.b

    def account(self):
        return {"equity": str(self.eq), "last_equity": str(self.last)}

    def positions(self):
        return dict(self.pos)

    def _new(self, **o):
        oid = f"o{len(self.orders) + 1}"
        o["id"] = oid
        if o.get("stop_price"):
            o["legs"] = [{"id": oid + "-stop"}]
        self.orders[oid] = o
        return o

    def buy(self, symbol, qty, stop_price=None):
        return self._new(side="buy", symbol=symbol, qty=qty, stop_price=stop_price)

    def sell(self, symbol, qty):
        return self._new(side="sell", symbol=symbol, qty=qty)

    def cancel(self, oid):
        self.cancelled.append(oid)

    def order(self, oid):
        if oid in self.status:
            return self.status[oid]
        o = self.orders[oid]
        return {"status": "filled", "filled_qty": o["qty"], "filled_avg_price": "100", "legs": o.get("legs"),
                "filled_at": "2026-12-08T14:30:00Z"}

    def fill_all(self):
        for o in self.orders.values():
            q = int(o["qty"]) * (1 if o["side"] == "buy" else -1)
            self.pos[o["symbol"]] = self.pos.get(o["symbol"], 0) + q
            if self.pos[o["symbol"]] == 0:
                del self.pos[o["symbol"]]


APPROVED = {"version": "v9", "synthetic": False, "backtester_ok": True, "core_ok": True,
            "core": {"engine": "QQQ", "safe": "GLD", "n": 200, "kind": "sma", "weight": 0.7},
            "sleeves": [{"id": "XLF-dip", "ticker": "XLF", "kind": "dip", "params": sg.sleeve_params("dip"), "weight": 0.1}],
            "half_size_volatile": False}


class RulesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.ap = self.tmp / "approved.json"
        self.ap.write_text(json.dumps(APPROVED))
        self.sent = []

    def bot(self, broker, day="2026-12-07"):
        return Bot(broker, state_dir=self.tmp / "state", approved_path=self.ap, pause_path=self.tmp / "PAUSE",
                   sell_all_path=self.tmp / "SELL_ALL", today=pd.Timestamp(day).date(), notify=self.sent.append)

    def test_signals_block_matches_backtest(self):
        a = sync_signals.block(sync_signals.SRC.read_text())
        b = sync_signals.block(sync_signals.DST.read_text())
        self.assertEqual(a, b, "run: python -m rules.sync_signals")

    def test_signals_never_look_ahead(self):
        c = bars(600)["C"]["QQQ"]
        for fn in (lambda x: sg.core_in_engine(x), lambda x: sg.entry_signal("dip", x, sg.sleeve_params("dip")),
                   lambda x: sg.exit_signal("breakout", x, sg.sleeve_params("breakout"))):
            full = fn(c)
            for d in c.index[300::37]:
                self.assertEqual(bool(full.loc[d]), bool(fn(c.loc[:d]).loc[d]))

    def test_cross_never_looks_ahead(self):
        c = bars(600)["C"]["QQQ"]
        cp = sg.sleeve_params("cross")
        for fn in (lambda x: sg.entry_signal("cross", x, cp), lambda x: sg.exit_signal("cross", x, cp)):
            full = fn(c)
            for d in c.index[300::37]:
                self.assertEqual(bool(full.loc[d]), bool(fn(c.loc[:d]).loc[d]))

    def test_cross_buys_only_on_the_cross_day_and_sells_on_cross_down(self):
        # Falls for 60 days, rises for 60, then falls again: one buy (cross up), then a sell (cross down).
        px = np.r_[np.linspace(150, 100, 60), np.linspace(100, 160, 60), np.linspace(160, 100, 60)]
        c = pd.Series(px, index=pd.bdate_range("2020-01-01", periods=len(px)))
        p = sg.sleeve_params("cross")
        ent, ex = sg.entry_signal("cross", c, p), sg.exit_signal("cross", c, p)
        self.assertEqual(int(ent.sum()), 1)
        d = ent[ent].index[0]
        f, s = sg.sma(c, 20), sg.sma(c, 50)
        self.assertTrue(f.loc[d] > s.loc[d] and f.shift(1).loc[d] <= s.shift(1).loc[d])
        self.assertTrue(ex[ex.index > d].any())
        tr, _ = sg.simulate_sleeve(c, c * 1.001, c * 0.999, c, "cross", dict(p, stop=0))
        self.assertEqual(len(tr), 1)
        self.assertEqual(tr[0]["why"], "rule")

    def test_stop_exits_trade(self):
        idx = pd.bdate_range("2020-01-01", periods=5)
        C = pd.Series([100, 100, 100, 100, 100.0], index=idx)
        L = pd.Series([100, 100, 80, 100, 100.0], index=idx)
        p = {"stop": 0.08}
        import unittest.mock as m
        with m.patch.object(sg, "entry_signal", return_value=pd.Series([True, False, False, False, False], index=idx)), \
             m.patch.object(sg, "exit_signal", return_value=pd.Series(False, index=idx)):
            tr, _ = sg.simulate_sleeve(C, C, L, C, "dip", p)
        self.assertEqual(tr[0]["why"], "stop")
        self.assertAlmostEqual(tr[0]["exit_px"], 92.0)

    def test_not_approved_means_no_orders(self):
        self.ap.write_text(json.dumps(dict(APPROVED, synthetic=True)))
        fb = FakeBroker(bars())
        self.assertEqual(self.bot(fb).run(), "not approved")
        self.assertEqual(fb.orders, {})

    def test_core_buys_engine_in_uptrend_then_tracks_fill(self):
        fb = FakeBroker(bars(trend=0.002))
        self.bot(fb).run()
        core = [o for o in fb.orders.values() if o["symbol"] == "QQQ"]
        self.assertEqual(len(core), 1)
        self.assertEqual(core[0]["side"], "buy")
        fb.fill_all()
        b2 = bars(trend=0.002, end="2026-12-08")
        fb.b = b2
        st = self.bot(fb, "2026-12-08").run()
        self.assertIn(st, ("ok", "warning"))
        s = json.loads((self.tmp / "state" / "state.json").read_text())
        self.assertEqual(s["core"]["symbol"], "QQQ")

    def test_core_holds_safe_in_downtrend(self):
        fb = FakeBroker(bars(trend=-0.002, seed=3))
        self.bot(fb).run()
        self.assertTrue(any(o["symbol"] == "GLD" and o["side"] == "buy" for o in fb.orders.values()))

    def test_foreign_position_halts(self):
        fb = FakeBroker(bars(), positions={"TSLA": 5})
        st = self.bot(fb).run()
        self.assertTrue(st.startswith("HALTED"))
        self.assertEqual(fb.orders, {})

    def test_bad_day_pauses_and_blocks_new_buys(self):
        fb = FakeBroker(bars(trend=0.002), equity=94_000, last=100_000)
        self.bot(fb).run()
        self.assertTrue((self.tmp / "PAUSE").exists())
        self.assertEqual(fb.orders, {})          # paused: no core switch-in, no sleeve buys

    def test_sell_all(self):
        fb = FakeBroker(bars(trend=0.002))
        self.bot(fb).run(); fb.fill_all()
        fb.b = bars(trend=0.002, end="2026-12-08")
        (self.tmp / "SELL_ALL").write_text("x")
        n0 = len(fb.orders)
        self.bot(fb, "2026-12-08").run()
        sells = [o for o in list(fb.orders.values())[n0:] if o["side"] == "sell"]
        self.assertTrue(sells)
        self.assertTrue((self.tmp / "PAUSE").exists())
        self.assertFalse((self.tmp / "SELL_ALL").exists())

    def test_scorecard_reports_track_record_only(self):
        fb = FakeBroker(bars(trend=0.002))
        b = self.bot(fb)
        b.dir.mkdir(parents=True, exist_ok=True)
        for ret in ("0.05", "-0.02", "0.03", ""):          # "" = a buy row, not a closed trade
            b.log_trade(date="2026-12-01", role="sleeve", side="sell", symbol="XLF", ret=ret)
        b.state["worst_drop"] = -0.04
        text = b.scorecard()
        self.assertIn("3/50 closed trades, 2 wins", text)
        self.assertIn("avg win +4.0%", text)
        self.assertIn("avg loss -2.0%", text)
        self.assertIn("worst drop from peak -4.0%", text)
        self.assertNotIn("READY", text)
        b.run()
        self.assertTrue(any("Scorecard:" in m for m in self.sent))

    def test_holiday_or_stale_data_skips(self):
        fb = FakeBroker(bars(end="2026-12-04"))
        self.assertTrue(self.bot(fb).run().startswith("skipped"))

    def test_broker_is_paper_only(self):
        src = (ROOT / "rules" / "broker.py").read_text()
        self.assertIn('PAPER_URL = "https://paper-api.alpaca.markets"', src)
        self.assertNotIn("ALPACA_ENDPOINT", src)
        self.assertNotIn("ALLOW_LIVE", src)


if __name__ == "__main__":
    unittest.main()
