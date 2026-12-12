"""Offline tests for the rules bot (rules/). No network, no keys: the broker is faked.
Run:  python -m unittest tests.test_rules -v"""
import json
import math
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
    """Alpaca stand-in. Orders report "filled" when asked, unless self.status says otherwise; stop orders and the
    stops of buy orders start working ("held"/"new"). Like Alpaca, it refuses a second order with a name (cid) it
    already has; `refuse` holds (side, symbol, type) orders it refuses."""
    def __init__(self, b, equity=100_000, last=100_000, positions=None):
        self.b, self.eq, self.last = b, equity, last
        self.cash = None        # set it to report cash, like Alpaca does (the bot then values the account at the close)
        self.pos = positions or {}
        self.orders, self.status = {}, {}
        self.cancelled = []
        self.refuse = set()
        self.by_cid, self.filled = {}, set()

    def clock(self):
        return {"is_open": False}

    def daily_bars(self, syms):
        return self.b

    def account(self):
        a = {"equity": str(self.eq), "last_equity": str(self.last)}
        if self.cash is not None:
            a["cash"] = str(self.cash)
        return a

    def positions(self):
        return dict(self.pos)

    def _new(self, cid=None, **o):
        if cid and cid in self.by_cid:
            raise RuntimeError("Alpaca POST /v2/orders -> 422: client_order_id must be unique")
        if (o["side"], o["symbol"], o.get("type", "market")) in self.refuse:
            raise RuntimeError("Alpaca POST /v2/orders -> 403: insufficient qty available for order")
        oid = f"o{len(self.orders) + 1}"
        o.update(id=oid, client_order_id=cid)
        if o.get("type") == "stop":
            self.status[oid] = {"status": "new", "stop_price": f"{o['stop_price']:.2f}", "filled_qty": "0"}
        elif o.get("stop_price"):
            o["legs"] = [{"id": oid + "-stop"}]
            self.status[oid + "-stop"] = {"status": "held", "stop_price": f"{o['stop_price']:.2f}", "filled_qty": "0"}
        self.orders[oid] = o
        if cid:
            self.by_cid[cid] = oid
        return o

    def buy(self, symbol, qty, stop_price=None, cid=None):
        return self._new(side="buy", symbol=symbol, qty=qty, stop_price=stop_price, cid=cid)

    def sell(self, symbol, qty, cid=None):
        return self._new(side="sell", symbol=symbol, qty=qty, cid=cid)

    def stop_sell(self, symbol, qty, stop_price, cid=None):
        return self._new(side="sell", symbol=symbol, qty=qty, stop_price=stop_price, type="stop", cid=cid)

    def order_by_cid(self, cid):
        return self.order(self.by_cid[cid]) if cid in self.by_cid else None

    def cancel(self, oid):
        self.cancelled.append(oid)
        st = self.status.get(oid)
        if st and st.get("status") != "filled":
            st["status"] = "canceled"

    def order(self, oid):
        if oid in self.status:
            return dict(self.status[oid], id=oid)
        o = self.orders[oid]
        return {"id": oid, "status": "filled", "filled_qty": o["qty"], "filled_avg_price": "100", "legs": o.get("legs"),
                "filled_at": "2026-12-08T14:30:00Z"}

    def fill_all(self):
        """The next open: every market order not filled yet fills (stops keep waiting)."""
        for oid, o in self.orders.items():
            if oid in self.filled or o.get("type") == "stop" or oid in self.status:
                continue
            self.filled.add(oid)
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
                   sell_all_path=self.tmp / "SELL_ALL", today=pd.Timestamp(day).date(), notify=self.sent.append,
                   sleep=lambda s: None)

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

    def test_fill_check_reports_gap_vs_open_and_close_without_trading(self):
        fb = FakeBroker(bars(trend=0.002))
        self.bot(fb).run()
        s = json.loads((self.tmp / "state" / "state.json").read_text())
        self.assertTrue(all("decide_px" in p for p in s["pending"]))   # the close it decided on is saved
        fb.fill_all()
        b2 = bars(trend=0.002, end="2026-12-08")
        fb.b = b2
        n_orders = len(fb.orders)
        self.bot(fb, "2026-12-08").run()
        msg = self.sent[-1]
        self.assertIn("Fill check: vs the open", msg)
        self.assertIn("overnight gap", msg)
        self.assertIn("Fill check so far: 1 fills", msg)
        s = json.loads((self.tmp / "state" / "state.json").read_text())
        opn = float(b2["O"]["QQQ"].iloc[-1])
        qty = s["core"]["qty"]
        self.assertAlmostEqual(s["fill_check"]["vs_open_usd"], (100 - opn) * qty, places=2)  # fake fills at $100
        self.assertEqual(len(fb.orders), n_orders)                       # reporting only: no extra orders

    def test_fill_check_never_breaks_a_fill(self):
        fb = FakeBroker(bars())
        b = self.bot(fb)
        self.assertIsNone(b.fill_check({"side": "buy", "symbol": "QQQ"}, 5, 100.0, {}))  # no bars loaded
        self.assertIsNone(b.fill_summary())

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

    def _held_at_close(self, fb, day):
        C = fb.b["C"]
        return sum(q * float(C[s].dropna().iloc[-1]) for s, q in fb.pos.items()), str(C.index[-1].date()) == day

    def test_equity_is_valued_at_the_close_not_after_hours(self):
        # Added 2026-12-11: after the close Alpaca's live equity prices positions at after-hours trades (0.5-1% off
        # the close on Dec 8-10, 2026). A -6% after-hours value must not auto-pause a day that was +1% at the close.
        fb = FakeBroker(bars(trend=0.002))
        self.bot(fb).run(); fb.fill_all()
        self.assertTrue(fb.pos)
        fb.b = bars(trend=0.002, end="2026-12-08")
        held, ok = self._held_at_close(fb, "2026-12-08")
        self.assertTrue(ok)
        fb.cash = 30_000.0
        at_close = 30_000.0 + held
        fb.last = at_close / 1.01                 # Alpaca's value at yesterday's close: +1% today at the close
        fb.eq = fb.last * 0.94                    # Alpaca's after-hours value: -6% (the old code paused here)
        self.bot(fb, "2026-12-08").run()
        self.assertFalse((self.tmp / "PAUSE").exists())
        line = (self.tmp / "state" / "runs.log").read_text().splitlines()[-1]
        self.assertIn(f"Equity ${at_close:,.0f} at the close (+1.00% today", line)
        st = json.loads((self.tmp / "state" / "state.json").read_text())
        self.assertAlmostEqual(st["closes"]["2026-12-08"], round(at_close, 2))
        # next night: "today" is measured from the bot's own value at the last close, not Alpaca's number
        fb.fill_all()
        fb.b = bars(trend=0.002, end="2026-12-09")
        held2, ok2 = self._held_at_close(fb, "2026-12-09")
        self.assertTrue(ok2)
        fb.cash = 31_000.0
        at_close2 = fb.cash + held2
        fb.last, fb.eq = 1.0, 1.0                 # nonsense from Alpaca: must not be used
        self.bot(fb, "2026-12-09").run()
        line2 = (self.tmp / "state" / "runs.log").read_text().splitlines()[-1]
        self.assertIn(f"Equity ${at_close2:,.0f} at the close ({at_close2 / at_close - 1:+.2%} today", line2)

    def test_equity_falls_back_to_alpaca_without_a_close_price(self):
        fb = FakeBroker(bars(), positions={"TSLA": 5}, equity=99_000, last=100_000)
        fb.cash = 98_000.0                        # TSLA has no daily bar: use Alpaca's own value, as before
        self.bot(fb).run()
        line = (self.tmp / "state" / "runs.log").read_text().splitlines()[-1]
        self.assertIn("Equity $99,000 (-1.00% today", line)
        self.assertNotIn("at the close", line)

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

    def test_spy_yardstick_is_reporting_only(self):
        b = bars(trend=0.002)
        fb = FakeBroker(b)
        self.bot(fb).run()
        orders_before = len(fb.orders)
        st = json.loads((self.tmp / "state" / "state.json").read_text())
        self.assertEqual(st["bench"]["start_date"], "2026-12-07")
        self.assertEqual(list(st["bench"]["closes"]), ["2026-12-07"])
        self.assertTrue(any(m.startswith("SPY yardstick: $100,000") for m in self.sent[-1].splitlines()))
        bot = self.bot(fb)
        bad = {k: v.drop(columns=["SPY"]) for k, v in b.items()}
        self.assertIsNone(bot.spy_yardstick(bad["C"], 100_000))       # missing data -> no line, no crash
        self.assertEqual(len(fb.orders), orders_before)

    def test_checkpoints_said_once_and_never_trade(self):
        b = bars(trend=0.002, end="2027-03-09")
        fb = FakeBroker(b)
        st = self.tmp / "state"
        st.mkdir()
        (st / "state.json").write_text(json.dumps({"start_equity": 100000.0, "worst_drop": -0.03,
                                                     "bench": {"symbol": "SPY", "start_date": "2026-12-07", "closes": {}}}))
        bot = self.bot(fb, day="2027-03-09")
        bot.state["bench"]["closes"] = {"2026-12-07": 100.0, "2027-01-15": 90.0, "2027-03-09": 105.0}
        msgs = bot.checkpoints(102_000)
        self.assertEqual(len(msgs), 1)
        self.assertIn("3-MONTH CHECK: bot +2.0% vs SPY +5.0%", msgs[0])
        self.assertIn("MET", msgs[0])
        self.assertTrue(bot.state["checkpoints"]["3-month"]["goal_met"])
        self.assertEqual(bot.checkpoints(102_000), [])                 # said once
        self.assertEqual(fb.orders, {})

    def test_holiday_or_stale_data_skips(self):
        fb = FakeBroker(bars(end="2026-12-04"))
        self.assertTrue(self.bot(fb).run().startswith("skipped"))

    def test_broker_is_paper_only(self):
        src = (ROOT / "rules" / "broker.py").read_text()
        self.assertIn('PAPER_URL = "https://paper-api.alpaca.markets"', src)
        self.assertNotIn("ALPACA_ENDPOINT", src)
        self.assertNotIn("ALLOW_LIVE", src)

    # ---- chart read (info only, added 2026-12-10) ----
    def orders_of(self, fb):
        return sorted((o["side"], o["symbol"], int(o["qty"])) for o in fb.orders.values())

    def test_chart_read_ends_the_message_and_changes_no_trade(self):
        from unittest import mock
        b = bars(trend=0.002)
        fb = FakeBroker(b)
        self.bot(fb).run()
        msg = self.sent[-1]
        self.assertIn("📐 Chart read (info only", msg)
        self.assertTrue(msg.index("Scorecard:") < msg.index("📐 Chart read"))       # after the bot's own report
        for sym in ("QQQ", "GLD", "XLF", "SPY"):
            self.assertIn(f"\n{sym} $", msg)
        self.assertNotIn("Chart read", (self.tmp / "state" / "runs.log").read_text())   # kept out of runs.log
        st = json.loads((self.tmp / "state" / "state.json").read_text())
        self.assertEqual([r["asset"] for r in st["chart_read"]["rows"]], ["QQQ", "GLD", "XLF", "SPY"])
        self.assertEqual(st["chart_read"]["day"], "2026-12-07")
        self.assertEqual(len((self.tmp / "state" / "chart_reads.csv").read_text().splitlines()), 5)
        with_read = self.orders_of(fb)
        # the same night with the chart read broken: same orders, no chart text, run still ok
        other = pathlib.Path(tempfile.mkdtemp())
        fb2 = FakeBroker(b)
        sent2 = []
        with mock.patch("chartread.read", side_effect=RuntimeError("boom")):
            st2 = Bot(fb2, state_dir=other / "state", approved_path=self.ap, pause_path=other / "PAUSE",
                      sell_all_path=other / "SELL_ALL", today=pd.Timestamp("2026-12-07").date(), notify=sent2.append).run()
        self.assertEqual(st2, "ok")
        self.assertNotIn("Chart read", sent2[-1])
        self.assertEqual(self.orders_of(fb2), with_read)

    def test_scorecard_win_rate_and_expectancy(self):
        b = self.bot(FakeBroker(bars()))
        b.dir.mkdir(parents=True, exist_ok=True)
        for ret in ("0.06", "-0.02", "-0.01"):
            b.log_trade(date="2026-12-01", role="sleeve", side="sell", symbol="XLF", ret=ret)
        text = b.scorecard()
        self.assertIn("3/50 closed trades, 1 wins (33%)", text)
        self.assertIn("expectancy +1.0% a trade", text)

    def test_long_discord_messages_are_split_at_lines(self):
        from rules.bot import chunks
        msg = "\n".join(f"line {i} " + "x" * 90 for i in range(60))
        parts = chunks(msg)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(len(p) <= 1900 for p in parts))
        self.assertEqual("\n".join(parts), msg)
        self.assertEqual(chunks("short"), ["short"])
        self.assertTrue(all(len(p) <= 1900 for p in chunks("y" * 5000)))


def hold_state(tmp, core=None, sleeves=None, **extra):
    """Writes a state.json in which the bot already holds `core` ({"symbol", "qty"}) and `sleeves`."""
    st = pathlib.Path(tmp) / "state"
    st.mkdir(parents=True, exist_ok=True)
    (st / "state.json").write_text(json.dumps(dict({"core": core or {"symbol": None, "qty": 0}, "sleeves": sleeves or {},
                                                    "pending": [], "start_equity": 100000.0}, **extra)))


class SafetyTests(unittest.TestCase):
    """Plumbing added 2026-12-11 (no rule changed): crashes, refused orders, re-runs, stops, SELL_ALL, late starts."""
    setUp = RulesTests.setUp
    bot = RulesTests.bot

    def state(self):
        return json.loads((self.tmp / "state" / "state.json").read_text())

    def sleeve(self, fb, stop_status="new", stop_px=None, qty=50):
        """The bot holds 50 XLF in the XLF-dip sleeve, with stop order s1 in the given state at Alpaca."""
        px = float(fb.b["C"]["XLF"].iloc[-1])
        stop_px = round(px * 0.92, 2) if stop_px is None else stop_px
        hold_state(self.tmp, sleeves={"XLF-dip": {"symbol": "XLF", "qty": qty, "entry_px": px, "entry_date": "2026-12-03",
                                                  "stop_order": "s1", "stop_px": stop_px}})
        fb.pos["XLF"] = qty
        fb.status["s1"] = {"status": stop_status, "stop_price": f"{stop_px:.2f}", "filled_qty": "0"}
        return stop_px

    def no_signals(self, exit=False):
        from unittest import mock
        return mock.patch.multiple(sg, entry_signal=mock.Mock(side_effect=lambda k, c, p: pd.Series(False, index=c.index)),
                                   exit_signal=mock.Mock(side_effect=lambda k, c, p: pd.Series(exit, index=c.index)))

    def test_crash_saves_orders_already_sent_and_alerts(self):
        import contextlib
        import io
        from unittest import mock
        from rules.bot import run_safely
        fb = FakeBroker(bars(trend=0.002))
        with mock.patch.object(Bot, "do_sleeves", side_effect=RuntimeError("boom")), \
                contextlib.redirect_stderr(io.StringIO()):
            status, code = run_safely(self.bot(fb))
        self.assertEqual((status, code), ("CRASHED", 1))
        self.assertEqual([p["symbol"] for p in self.state()["pending"]], ["QQQ"])   # the core buy sent before the crash
        self.assertIn("2026-12-07 CRASHED", (self.tmp / "state" / "runs.log").read_text())
        self.assertIn("ALERT: The run stopped with an error: RuntimeError: boom", self.sent[-1])
        # the next night the order is found and filled normally: no "foreign position" halt
        fb.fill_all()
        fb.b = bars(trend=0.002, end="2026-12-08")
        self.assertIn(self.bot(fb, "2026-12-08").run(), ("ok", "warning"))
        self.assertEqual(self.state()["core"]["symbol"], "QQQ")

    def test_refused_order_is_reported_and_the_run_goes_on(self):
        fb = FakeBroker(bars(trend=0.002))
        fb.refuse.add(("buy", "QQQ", "market"))
        self.assertEqual(self.bot(fb).run(), "warning")
        self.assertIn("ALERT: Core buy QQQ: Alpaca refused the order", self.sent[-1])
        self.assertIn("Scorecard:", self.sent[-1])                       # the rest of the night still ran
        self.assertEqual(self.state()["pending"], [])

    def test_core_switch_never_buys_when_the_old_core_cannot_be_sold(self):
        fb = FakeBroker(bars(trend=0.002), positions={"GLD": 100})        # QQQ trending up: switch GLD -> QQQ
        hold_state(self.tmp, core={"symbol": "GLD", "qty": 100})
        fb.refuse.add(("sell", "GLD", "market"))
        self.bot(fb).run()
        self.assertEqual(fb.orders, {})                                   # holding both would mean borrowing
        self.assertIn("not buying QQQ tonight, because selling GLD was refused", self.sent[-1])

    def test_second_run_the_same_night_never_sends_an_order_twice(self):
        fb = FakeBroker(bars(trend=0.002))
        self.bot(fb).run()
        n = len(fb.orders)
        self.assertTrue(n)
        self.assertTrue(all(o["client_order_id"].startswith("rb-2026-12-07-") for o in fb.orders.values()))
        for oid in fb.orders:                                             # the market is closed: nothing filled yet
            fb.status.setdefault(oid, {"status": "accepted", "filled_qty": "0"})
        (self.tmp / "state" / "state.json").unlink()                     # as if the first run's state was lost
        self.bot(fb).run()
        self.assertEqual(len(fb.orders), n)                               # Alpaca refused the repeats...
        self.assertEqual(len(self.state()["pending"]), n)                 # ...and the bot kept the first orders
        self.assertIn("already sent under the same name earlier tonight", self.sent[-1])
        self.bot(fb).run()                                                # a third run, state kept this time
        self.assertEqual(len(fb.orders), n)
        self.assertEqual(len(self.state()["pending"]), n)
        b = self.bot(fb)
        b.pend(fb.orders["o1"], side="buy", symbol="QQQ", role="core")    # an order already waited for
        self.assertEqual(len(b.state["pending"]), n)

    def test_new_sleeve_records_its_stop_and_reports_it(self):
        from unittest import mock
        fb = FakeBroker(bars(trend=0.002))
        with mock.patch.object(sg, "entry_signal", side_effect=lambda k, c, p: pd.Series(True, index=c.index)):
            self.bot(fb).run()
        buy = next(o for o in fb.orders.values() if o["symbol"] == "XLF")
        self.assertTrue(buy["stop_price"])
        fb.fill_all()
        # A realistic fill: at the close the bot decided on (the fake broker's default fill price is $100, and since
        # 2026-12-12 a stop is moved to 8% below the fill when the fill lands 0.1%+ away; tests/test_review_fixes.py).
        close = round(float(fb.b["C"]["XLF"].iloc[-1]), 2)
        fb.status[buy["id"]] = {"status": "filled", "filled_qty": str(buy["qty"]), "filled_avg_price": f"{close:.2f}",
                                "legs": [{"id": buy["id"] + "-stop"}], "filled_at": "2026-12-08T14:30:00Z"}
        fb.b = bars(trend=0.002, end="2026-12-08")
        with self.no_signals():
            self.bot(fb, "2026-12-08").run()
        rec = self.state()["sleeves"]["XLF-dip"]
        self.assertEqual(rec["stop_order"], buy["id"] + "-stop")
        self.assertAlmostEqual(rec["stop_px"], round(buy["stop_price"], 2))
        self.assertIn(f"Stops held at Alpaca: XLF-dip sells {rec['qty']} XLF at ${rec['stop_px']:.2f}.", self.sent[-1])

    def test_stop_alpaca_cancelled_is_put_back(self):
        fb = FakeBroker(bars(trend=0.002))
        stop_px = self.sleeve(fb, stop_status="canceled")
        with self.no_signals():
            self.assertEqual(self.bot(fb).run(), "warning")
        stops = [o for o in fb.orders.values() if o.get("type") == "stop"]
        self.assertEqual([(o["symbol"], o["qty"], o["stop_price"]) for o in stops], [("XLF", 50, stop_px)])
        self.assertEqual(self.state()["sleeves"]["XLF-dip"]["stop_order"], stops[0]["id"])
        self.assertIn("XLF-dip: its stop was canceled at Alpaca, so the bot placed it again", self.sent[-1])
        self.assertFalse([o for o in fb.orders.values() if o["symbol"] == "XLF" and o.get("type") != "stop"])

    def test_dead_stop_with_the_price_below_it_sells_at_the_open(self):
        fb = FakeBroker(bars(trend=0.002))
        self.sleeve(fb, stop_status="expired", stop_px=float(fb.b["C"]["XLF"].iloc[-1]) + 1)
        with self.no_signals():
            self.bot(fb).run()
        sells = [o for o in fb.orders.values() if o["symbol"] == "XLF"]
        self.assertEqual([(o["side"], o.get("type", "market"), o["qty"]) for o in sells], [("sell", "market", 50)])
        self.assertEqual([x["why"] for x in self.state()["pending"] if x["symbol"] == "XLF"],
                         ["stop (it had stopped working)"])

    def test_working_stop_is_left_alone(self):
        fb = FakeBroker(bars(trend=0.002))
        self.sleeve(fb)
        with self.no_signals():
            self.bot(fb).run()
        self.assertFalse([o for o in fb.orders.values() if o["symbol"] == "XLF"])
        self.assertEqual(fb.cancelled, [])

    def test_exit_cancels_the_stop_first_and_puts_it_back_if_the_sell_is_refused(self):
        fb = FakeBroker(bars(trend=0.002))
        stop_px = self.sleeve(fb)
        with self.no_signals(exit=True):                                 # the rule says sell tonight
            self.bot(fb).run()
        self.assertEqual(fb.cancelled, ["s1"])
        self.assertEqual([o["side"] for o in fb.orders.values() if o["symbol"] == "XLF"], ["sell"])
        # same night, but Alpaca refuses the sell: the stop comes back, never shares without one
        other = FakeBroker(bars(trend=0.002))
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.ap = self.tmp / "approved.json"
        self.ap.write_text(json.dumps(APPROVED))
        self.sleeve(other)
        other.refuse.add(("sell", "XLF", "market"))
        with self.no_signals(exit=True):
            self.bot(other).run()
        stops = [o for o in other.orders.values() if o.get("type") == "stop"]
        self.assertEqual([(o["qty"], o["stop_price"]) for o in stops], [(50, stop_px)])
        self.assertEqual(self.state()["sleeves"]["XLF-dip"]["stop_order"], stops[0]["id"])
        self.assertIn("Sleeve XLF-dip sell: Alpaca refused the order", self.sent[-1])

    def test_sell_all_works_even_when_positions_dont_match(self):
        fb = FakeBroker(bars(trend=0.002), positions={"GLD": 10, "TSLA": 5})   # TSLA: the bot never bought it
        hold_state(self.tmp, core={"symbol": "GLD", "qty": 10})
        (self.tmp / "SELL_ALL").write_text("x")
        self.assertTrue(self.bot(fb).run().startswith("SELL_ALL"))
        self.assertEqual(sorted((o["side"], o["symbol"], o["qty"]) for o in fb.orders.values()),
                         [("sell", "GLD", 10), ("sell", "TSLA", 5)])
        self.assertTrue((self.tmp / "PAUSE").exists())
        self.assertFalse((self.tmp / "SELL_ALL").exists())
        fb.fill_all()                                                    # sold at the next open
        fb.b = bars(trend=0.002, end="2026-12-08")
        st = self.bot(fb, "2026-12-08").run()
        self.assertFalse(st.startswith("HALTED"))
        self.assertEqual(self.state()["core"], {"symbol": None, "qty": 0})
        self.assertIn("Sold 5 TSLA at $100.00 (SELL_ALL)", self.sent[-1])

    def test_sell_all_logs_sleeve_results_for_the_scorecard(self):
        fb = FakeBroker(bars(trend=0.002))
        self.sleeve(fb)
        (self.tmp / "SELL_ALL").write_text("x")
        with self.no_signals():
            self.bot(fb).run()
        self.assertEqual(fb.cancelled, ["s1"])                           # the stop goes first
        fb.fill_all()
        fb.b = bars(trend=0.002, end="2026-12-08")
        with self.no_signals():
            self.bot(fb, "2026-12-08").run()
        self.assertEqual(self.state()["sleeves"], {})
        self.assertIn("1/50 closed trades", self.sent[-1])

    def late(self, now, end):
        tmp = pathlib.Path(tempfile.mkdtemp())
        fb, sent = FakeBroker(bars(trend=0.002, end=end)), []
        st = Bot(fb, state_dir=tmp / "state", approved_path=self.ap, pause_path=tmp / "PAUSE", sell_all_path=tmp / "SELL_ALL",
                 notify=sent.append, now=now, sleep=lambda s: None).run()
        return st, fb, sent, tmp

    def test_run_github_started_after_midnight_still_acts_on_the_last_close(self):
        from rules.bot import ET
        import datetime as dt
        st, fb, sent, tmp = self.late(dt.datetime(2026, 12, 8, 0, 40, tzinfo=ET), "2026-12-07")   # Tue 12:40 AM
        self.assertEqual(st, "ok")
        self.assertTrue(fb.orders)
        self.assertTrue((tmp / "state" / "runs.log").read_text().startswith("2026-12-07 ok"))
        self.assertIn("Late start", sent[-1])
        self.assertTrue(all("-2026-12-07-" in o["client_order_id"] for o in fb.orders.values()))
        monday = self.late(dt.datetime(2026, 12, 7, 1, 0, tzinfo=ET), "2026-12-04")   # Mon 1 AM, Friday's close
        self.assertEqual(monday[0], "ok")
        for now, end in ((dt.datetime(2026, 12, 8, 10, 0, tzinfo=ET), "2026-12-07"),    # after the open: too late
                         (dt.datetime(2026, 12, 8, 0, 40, tzinfo=ET), "2026-12-04"),    # a day missing: skip
                         (dt.datetime(2026, 12, 8, 8, 0, tzinfo=ET), "2026-12-08")):    # a pre-market bar for today
            st, fb, _, _ = self.late(now, end)
            self.assertTrue(st.startswith("skipped"), st)
            self.assertEqual(fb.orders, {})


def jumpy(n=400, end="2026-12-07", jump=0.04):
    """Rising prices whose last 20 days are 4x jumpier than usual (for the core volatility control)."""
    b = bars(n, end, trend=0.002, seed=1)
    rng = np.random.default_rng(5)
    c = b["C"]["QQQ"].to_numpy().copy()
    r = np.diff(np.log(c))
    r[-20:] = rng.normal(0.004, jump, 20)
    c = c[0] * np.exp(np.r_[0, np.cumsum(r)])
    for k, f in (("C", 1.0), ("O", 0.999), ("H", 1.01), ("L", 0.99)):
        b[k]["QQQ"] = c * f
    return b


class CoreVolTests(unittest.TestCase):
    """Core volatility control (v10, Dec 8, 2026): hold less of the core asset while it is jumpier than usual."""
    setUp = RulesTests.setUp
    bot = RulesTests.bot

    def hold(self, broker, sym, qty):
        st = self.tmp / "state"
        st.mkdir(parents=True, exist_ok=True)
        (st / "state.json").write_text(json.dumps({"core": {"symbol": sym, "qty": qty}, "sleeves": {}, "pending": [],
                                                   "start_equity": 100000.0}))
        broker.pos[sym] = qty

    def want(self, b, sym, equity=100_000):
        c = b["C"][sym].dropna()
        return math.floor(0.7 * float(sg.core_scale(c).iloc[-1]) * equity / float(c.iloc[-1]))

    def core_orders(self, fb, side):
        return [o for o in fb.orders.values() if o["symbol"] == "QQQ" and o["side"] == side]

    def test_core_scale_is_0_to_1_and_never_looks_ahead(self):
        c = jumpy()["C"]["QQQ"]
        s = sg.core_scale(c)
        self.assertTrue(((s >= 0) & (s <= 1)).all())
        self.assertLess(float(s.iloc[-1]), 0.5)                     # a 4x jumpier month -> much smaller core
        for d in c.index[300::23]:
            self.assertAlmostEqual(float(s.loc[d]), float(sg.core_scale(c.loc[:d]).loc[d]))

    def test_jumpy_core_is_sold_down_to_its_target(self):
        b = jumpy()
        fb = FakeBroker(b)
        full = math.floor(0.7 * 100_000 / float(b["C"]["QQQ"].iloc[-1]))
        self.hold(fb, "QQQ", full)
        self.bot(fb).run()
        sells = self.core_orders(fb, "sell")
        self.assertEqual(len(sells), 1)
        self.assertEqual(full - int(sells[0]["qty"]), self.want(b, "QQQ"))

    def test_small_change_holds(self):
        b = bars(trend=0.002)
        fb = FakeBroker(b)
        self.hold(fb, "QQQ", self.want(b, "QQQ") + 3)              # a few shares off: inside the 10% band
        self.bot(fb).run()
        self.assertEqual(self.core_orders(fb, "buy") + self.core_orders(fb, "sell"), [])

    def test_calmer_core_buys_back_up_but_never_while_paused(self):
        b = bars(trend=0.002)
        fb = FakeBroker(b)
        w = self.want(b, "QQQ")
        self.hold(fb, "QQQ", w // 3)
        (self.tmp / "PAUSE").write_text("x")
        self.bot(fb).run()
        self.assertEqual(self.core_orders(fb, "buy"), [])
        (self.tmp / "PAUSE").unlink()
        self.hold(fb, "QQQ", w // 3)
        self.bot(fb, "2026-12-07").run()
        buys = self.core_orders(fb, "buy")
        self.assertEqual([int(o["qty"]) for o in buys], [w - w // 3])

    def test_new_core_buy_is_sized_down_when_jumpy(self):
        b = jumpy()
        fb = FakeBroker(b)
        self.bot(fb).run()
        self.assertEqual([int(o["qty"]) for o in self.core_orders(fb, "buy")], [self.want(b, "QQQ")])

    def test_turning_it_off_restores_full_size(self):
        import unittest.mock as m
        b = jumpy()
        fb = FakeBroker(b)
        with m.patch.object(sg, "CORE_VOL", None):
            self.bot(fb).run()
        full = math.floor(0.7 * 100_000 / float(b["C"]["QQQ"].iloc[-1]))
        self.assertEqual([int(o["qty"]) for o in self.core_orders(fb, "buy")], [full])


if __name__ == "__main__":
    unittest.main()
