#!/usr/bin/env python3
"""Offline tests for scripts/pretrade.py. No network and no API keys: the broker is faked.

Run:  python3 -m unittest discover -s tests -v
"""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import pretrade  # noqa: E402

ET = pretrade.ET


def ts(day):
    return int(dt.datetime.fromisoformat(day + "T16:00:00").replace(tzinfo=ET).timestamp())


class FakeBroker:
    """Default: market open, $100k equity, $100k cash, no positions, price $100, no history dips."""

    def __init__(self, **kw):
        self.is_open = kw.get("is_open", True)
        self.equity = kw.get("equity", 100_000.0)
        self.cash = kw.get("cash", self.equity)
        self.positions = kw.get("positions", [])
        self.history = kw.get("history", [("2026-12-02", 100_000.0)])
        self.asset_class = kw.get("asset_class", "us_equity")
        self.daytrade_count = kw.get("daytrade_count", 0)

    def api(self, *args):
        cmd = args[0]
        if cmd == "clock":
            return {"is_open": self.is_open}
        if cmd == "positions":
            return self.positions
        if cmd == "asset":
            return {"class": self.asset_class}
        if cmd == "account":
            return {"equity": str(self.equity), "last_equity": str(self.equity), "cash": str(self.cash),
                    "daytrade_count": self.daytrade_count}
        if cmd == "history":
            return {"timestamp": [ts(d) for d, _ in self.history], "equity": [e for _, e in self.history]}
        if cmd == "orders":
            return []
        raise AssertionError(f"unexpected broker call {args}")


def buy(qty="100", stop="93", **extra):
    o = {"symbol": "XYZ", "qty": qty, "side": "buy", "type": "market", "time_in_force": "gtc",
         "order_class": "oto", "stop_loss": {"stop_price": stop}}
    o.update(extra)
    return o


class PretradeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False)
        self.tmp.write("# Weekly Reviews\n")
        self.tmp.close()
        self.addCleanup(os.unlink, self.tmp.name)

    def run_check(self, order, stop=93.0, price=100.0, broker=None, universe="PASS", review=None,
                  adv_cited=False, market_on=True):
        broker = broker or FakeBroker()
        if review is not None:
            with open(self.tmp.name, "w") as f:
                f.write(review)
        with mock.patch.object(pretrade, "api", broker.api), \
                mock.patch.object(pretrade, "live_price", lambda s: price), \
                mock.patch.object(pretrade, "REVIEW_FILE", self.tmp.name), \
                mock.patch.object(pretrade.indicators, "universe",
                                  lambda s: {"verdict": universe, "fails": [], "notes": []}), \
                mock.patch.object(pretrade.indicators, "market_filter",
                                  lambda: {"on": market_on, "spy_close": 600.0, "close_date": "2026-12-02",
                                           "spy_sma200": 580.0 if market_on else 620.0,
                                           "pct_vs_sma200": 3.45 if market_on else -3.23}):
            res = pretrade.check(order, stop, adv_cited)
        return {r["check"]: r for r in res}, all(r["result"] == "PASS" for r in res)

    def failed(self, res):
        return sorted(k for k, r in res.items() if r["result"] == "FAIL")

    # ---- things that should now PASS (old limits removed) ----
    def test_basic_buy_passes(self):
        res, ok = self.run_check(buy())
        self.assertTrue(ok, self.failed(res))

    def test_risk_between_1_and_2_pct_passes(self):  # old 1% limit is gone
        res, ok = self.run_check(buy(qty="200"))      # 200 x $7 = $1,400 = 1.4%
        self.assertTrue(ok, self.failed(res))

    def test_exactly_2_pct_passes(self):
        res, ok = self.run_check(buy(qty="400", stop="95"), stop=95.0)  # 400 x $5 = $2,000 = 2.0%
        self.assertTrue(ok, self.failed(res))

    def test_big_position_over_20pct_passes(self):    # old 20% cap and 15% cash floor are gone
        res, ok = self.run_check(buy(qty="500", stop="96"), stop=96.0)  # $50k cost, $2k risk
        self.assertTrue(ok, self.failed(res))

    def test_many_positions_pass(self):               # old max-5-positions limit is gone
        held = [{"symbol": s, "qty": "10"} for s in ("A", "B", "C", "D", "E", "F")]
        res, ok = self.run_check(buy(), broker=FakeBroker(positions=held))
        self.assertTrue(ok, self.failed(res))

    def test_tight_stop_allowed(self):                # tighter than the old 7% minimum
        res, ok = self.run_check(buy(stop="95"), stop=95.0)
        self.assertTrue(ok, self.failed(res))

    def test_day_loss_and_drawdown_no_longer_block(self):  # old -2% / 5% breakers gone
        b = FakeBroker(equity=93_000.0, history=[("2026-12-02", 100_000.0), ("2026-12-03", 96_000.0)])
        res, ok = self.run_check(buy(qty="100"), broker=b)
        self.assertTrue(ok, self.failed(res))

    def test_vix_and_regime_not_checked(self):
        res, _ = self.run_check(buy())
        self.assertFalse(any("regime" in k.lower() or "vix" in k.lower() for k in res))

    # ---- hard rule 2: stop attached, <= 7% below ----
    def test_stop_more_than_7pct_blocked(self):
        res, ok = self.run_check(buy(stop="92.5"), stop=92.5)
        self.assertFalse(ok)
        self.assertIn("stop at most 7% below entry (and not within 3% of price)", self.failed(res))

    def test_stop_exactly_7pct_passes(self):
        res, ok = self.run_check(buy(qty="100", stop="93"), stop=93.0)
        self.assertTrue(ok, self.failed(res))

    def test_stop_within_3pct_blocked(self):
        res, ok = self.run_check(buy(stop="98"), stop=98.0)
        self.assertFalse(ok)

    def test_buy_stop_order_blocked(self):           # fills above the ask: risk would be understated
        res, ok = self.run_check(buy(qty="550", stop="96.5", type="stop", stop_price="106"), stop=96.5)
        self.assertFalse(ok)
        self.assertIn("buy is a market or limit order (no buy-stop / trailing buy)", self.failed(res))

    def test_limit_above_ask_sizes_risk_on_limit(self):
        # ask 100, limit 104, stop 97: 7% check and 2% risk use 104, so 7 x 300 = $2,100 > $2,000
        res, ok = self.run_check(buy(qty="300", stop="97", type="limit", limit_price="104"), stop=97.0)
        self.assertFalse(ok)
        self.assertIn("max loss at stop <= 2% of equity", self.failed(res))
        res, ok = self.run_check(buy(qty="280", stop="97", type="limit", limit_price="104"), stop=97.0)
        self.assertTrue(ok, self.failed(res))

    def test_size_warns_when_stop_outside_3_to_7pct(self):
        self.assertIn("more than 7%", pretrade.indicators.size(100_000, 100, 91)["warning"])
        self.assertIn("within 3%", pretrade.indicators.size(100_000, 100, 98)["warning"])
        self.assertEqual(pretrade.indicators.size(100_000, 100, 95)["warning"], "")

    def test_no_attached_stop_blocked(self):
        o = buy(); o.pop("order_class"); o.pop("stop_loss")
        res, ok = self.run_check(o)
        self.assertFalse(ok)
        self.assertIn("stop-loss attached to the buy (order_class oto/bracket + stop_loss.stop_price)",
                      self.failed(res))

    def test_missing_stop_arg_blocked(self):
        res, ok = self.run_check(buy(), stop=None)
        self.assertFalse(ok)

    def test_attached_stop_differs_from_arg_blocked(self):
        res, ok = self.run_check(buy(stop="94"), stop=93.0)
        self.assertFalse(ok)

    def test_day_order_blocked(self):
        res, ok = self.run_check(buy(time_in_force="day"))
        self.assertFalse(ok)

    # ---- hard rule 3: max loss <= 2% of equity ----
    def test_risk_over_2pct_blocked(self):
        res, ok = self.run_check(buy(qty="401", stop="95"), stop=95.0)  # 401 x $5 = $2,005
        self.assertFalse(ok)
        self.assertEqual(self.failed(res), ["max loss at stop <= 2% of equity"])

    def test_risk_uses_current_equity(self):
        b = FakeBroker(equity=95_000.0)               # 2% = $1,900 -> 380 sh max at $5 risk
        _, ok = self.run_check(buy(qty="380", stop="95"), stop=95.0, broker=b)
        self.assertTrue(ok)
        _, ok = self.run_check(buy(qty="381", stop="95"), stop=95.0, broker=b)
        self.assertFalse(ok)

    # ---- hard rule 6: market filter ----
    def test_market_filter_off_blocks_buys(self):
        res, ok = self.run_check(buy(), market_on=False)
        self.assertFalse(ok)
        self.assertEqual(self.failed(res), ["market filter ON (SPY's last close above its 200-day average)"])

    def test_market_filter_off_does_not_block_sells(self):
        o = {"symbol": "XYZ", "qty": "50", "side": "sell", "type": "market", "time_in_force": "day"}
        _, ok = self.run_check(o, stop=None, market_on=False,
                               broker=FakeBroker(positions=[{"symbol": "XYZ", "qty": "50"}]))
        self.assertTrue(ok)

    # ---- hard rule 4: emergency brake ----
    def test_brake_on_when_equity_below_90k(self):
        b = FakeBroker(equity=89_999.0)
        res, ok = self.run_check(buy(qty="10"), broker=b)
        self.assertFalse(ok)
        self.assertTrue(any("emergency brake" in k for k in self.failed(res)))

    def test_brake_latches_after_recovery(self):
        b = FakeBroker(equity=92_000.0, history=[("2026-12-07", 89_500.0), ("2026-12-08", 92_000.0)])
        res, ok = self.run_check(buy(qty="10"), broker=b)
        self.assertFalse(ok)

    def test_brake_reset_unlatches(self):
        b = FakeBroker(equity=92_000.0, history=[("2026-12-07", 89_500.0), ("2026-12-11", 91_000.0),
                                                 ("2026-12-14", 92_000.0)])
        res, ok = self.run_check(buy(qty="10"), broker=b, review="## Week 2\nBRAKE-RESET: 2026-12-11\n")
        self.assertTrue(ok, self.failed(res))

    def test_brake_reset_does_not_override_equity_still_below(self):
        b = FakeBroker(equity=89_000.0, history=[("2026-12-07", 89_500.0)])
        _, ok = self.run_check(buy(qty="10"), broker=b, review="BRAKE-RESET: 2026-12-11\n")
        self.assertFalse(ok)

    def test_brake_retrips_after_reset(self):
        b = FakeBroker(equity=91_000.0, history=[("2026-12-07", 89_500.0), ("2026-12-15", 89_900.0)])
        _, ok = self.run_check(buy(qty="10"), broker=b, review="BRAKE-RESET: 2026-12-11\n")
        self.assertFalse(ok)

    def test_brake_does_not_block_sells_or_stops(self):
        b = FakeBroker(equity=85_000.0, positions=[{"symbol": "XYZ", "qty": "50"}])
        for o in ({"symbol": "XYZ", "qty": "50", "side": "sell", "type": "market", "time_in_force": "day"},
                  {"symbol": "XYZ", "qty": "50", "side": "sell", "type": "trailing_stop",
                   "trail_percent": "10", "time_in_force": "gtc"},
                  {"symbol": "XYZ", "qty": "50", "side": "sell", "type": "stop", "stop_price": "90",
                   "time_in_force": "gtc"}):
            res, ok = self.run_check(o, stop=None, broker=b)
            self.assertTrue(ok, (o["type"], self.failed(res)))

    # ---- kept scope rules ----
    def test_paper_lock_untouched(self):
        with open(os.path.join(ROOT, "scripts", "alpaca.sh")) as f:
            sh = f.read()
        self.assertIn('PAPER_URL="https://paper-api.alpaca.markets"', sh)
        self.assertIn('if [[ "$ENDPOINT" != "$PAPER_URL" && "${ALLOW_LIVE:-false}" != "true" ]]; then', sh)

    def test_market_closed_blocked(self):
        _, ok = self.run_check(buy(), broker=FakeBroker(is_open=False))
        self.assertFalse(ok)

    def test_no_leverage(self):
        _, ok = self.run_check(buy(qty="250"), broker=FakeBroker(cash=20_000.0))  # $25k cost
        self.assertFalse(ok)

    def test_universe_fail_blocked(self):
        _, ok = self.run_check(buy(), universe="FAIL")
        self.assertFalse(ok)

    def test_universe_unverified_needs_citation(self):
        _, ok = self.run_check(buy(), universe="UNVERIFIED")
        self.assertFalse(ok)
        _, ok = self.run_check(buy(), universe="UNVERIFIED", adv_cited=True)
        self.assertTrue(ok)

    def test_short_sell_blocked(self):
        o = {"symbol": "XYZ", "qty": "10", "side": "sell", "type": "market", "time_in_force": "day"}
        _, ok = self.run_check(o, stop=None)
        self.assertFalse(ok)

    def test_sell_more_than_held_blocked(self):
        o = {"symbol": "XYZ", "qty": "60", "side": "sell", "type": "market", "time_in_force": "day"}
        _, ok = self.run_check(o, stop=None, broker=FakeBroker(positions=[{"symbol": "XYZ", "qty": "50"}]))
        self.assertFalse(ok)

    def test_sell_stop_within_3pct_blocked(self):
        b = FakeBroker(positions=[{"symbol": "XYZ", "qty": "50"}])
        o = {"symbol": "XYZ", "qty": "50", "side": "sell", "type": "stop", "stop_price": "98",
             "time_in_force": "gtc"}
        _, ok = self.run_check(o, stop=None, broker=b)
        self.assertFalse(ok)
        o = {"symbol": "XYZ", "qty": "50", "side": "sell", "type": "trailing_stop", "trail_percent": "2",
             "time_in_force": "gtc"}
        _, ok = self.run_check(o, stop=None, broker=b)
        self.assertFalse(ok)

    def test_notional_and_fractional_blocked(self):
        _, ok = self.run_check(buy(qty="1.5"))
        self.assertFalse(ok)

    def test_main_old_vix_flag_still_parses_and_errors_block(self):
        # main() wraps any exception as BLOCKED, and --vix is accepted but ignored
        with mock.patch.object(sys, "argv", ["pretrade.py", json.dumps(buy()), "--stop", "92", "--vix", "30"]), \
                mock.patch.object(pretrade, "api", side_effect=RuntimeError("no network")), \
                mock.patch("builtins.print") as p:
            with self.assertRaises(SystemExit) as e:
                pretrade.main()
        self.assertEqual(e.exception.code, 1)
        self.assertIn('"BLOCKED"', p.call_args[0][0])


class SizeTest(unittest.TestCase):
    def test_size_default_is_2pct_and_capped(self):
        s = pretrade.indicators.size(100_000, 100, 92)
        self.assertEqual(s["qty"], 250)
        self.assertEqual(pretrade.indicators.size(100_000, 100, 92, 5)["qty"], 250)  # capped at 2%
        self.assertEqual(pretrade.indicators.size(100_000, 100, 92, 1)["qty"], 125)


if __name__ == "__main__":
    unittest.main()
