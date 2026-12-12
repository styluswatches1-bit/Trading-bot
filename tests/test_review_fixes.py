"""Tests for the Dec 12, 2026 quant-review fixes (plumbing and reporting only; no trading rule changed).
Each fix makes the live bot do what the v9/v10 backtests already assume, or reports more.
Run:  python -m unittest tests.test_review_fixes -v"""
import contextlib
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_rules import APPROVED, FakeBroker, bars, hold_state  # noqa: E402

from rules import broker as br  # noqa: E402
from rules import signals as sg  # noqa: E402
from rules.bot import Bot  # noqa: E402


class FixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.ap = self.tmp / "approved.json"
        self.ap.write_text(json.dumps(APPROVED))
        self.sent = []

    def bot(self, broker, day="2026-12-07"):
        return Bot(broker, state_dir=self.tmp / "state", approved_path=self.ap, pause_path=self.tmp / "PAUSE",
                   sell_all_path=self.tmp / "SELL_ALL", today=pd.Timestamp(day).date(), notify=self.sent.append,
                   sleep=lambda s: None)

    def state(self):
        return json.loads((self.tmp / "state" / "state.json").read_text())

    @staticmethod
    def signals(entry=False, exit=False):
        """entry/exit: True/False for every day, or a date string = True only on that day."""
        def make(v):
            if isinstance(v, str):
                return lambda k, c, p: pd.Series(c.index == pd.Timestamp(v), index=c.index)
            return lambda k, c, p: pd.Series(v, index=c.index)
        return mock.patch.multiple(sg, entry_signal=mock.Mock(side_effect=make(entry)),
                                   exit_signal=mock.Mock(side_effect=make(exit)))

    def buys(self, fb, sym):
        return [o for o in fb.orders.values() if o["side"] == "buy" and o["symbol"] == sym]


class NoRebuyAfterStopTests(FixTests):
    """Fix 1. Backtest (signals.simulate_sleeve): a sleeve stopped out on day t can't buy on day t's close; its next buy
    fills on day t+2 at the earliest. Live used to buy again at the very next open."""

    def stopped_today(self, fb, filled_at):
        px = float(fb.b["C"]["XLF"].iloc[-1])
        entry = round(px / 0.9, 2)
        hold_state(self.tmp, sleeves={"XLF-dip": {"symbol": "XLF", "qty": 50, "entry_px": entry,
                                                  "entry_date": "2026-12-01", "stop_order": "s1",
                                                  "stop_px": round(entry * 0.92, 2)}})
        fb.status["s1"] = {"status": "filled", "filled_avg_price": f"{entry * 0.92:.2f}", "filled_qty": "50",
                           "filled_at": filled_at}

    def test_no_new_buy_on_the_night_its_stop_filled(self):
        fb = FakeBroker(bars(trend=0.002))
        self.stopped_today(fb, "2026-12-07T15:10:00Z")
        with self.signals(entry=True):
            self.bot(fb).run()
        self.assertNotIn("XLF-dip", self.state()["sleeves"])                    # the stop closed it
        self.assertEqual(self.buys(fb, "XLF"), [])

    def test_buys_when_the_stop_filled_on_an_earlier_day(self):
        # The bot missed the stop day's run: the backtest would buy on today's signal, and so does the bot.
        fb = FakeBroker(bars(trend=0.002))
        self.stopped_today(fb, "2026-12-04T15:10:00Z")
        with self.signals(entry=True):
            self.bot(fb).run()
        self.assertEqual(len(self.buys(fb, "XLF")), 1)

    def test_next_night_buys_again(self):
        fb = FakeBroker(bars(trend=0.002))
        self.stopped_today(fb, "2026-12-07T15:10:00Z")
        with self.signals(entry=True):
            self.bot(fb).run()
            fb.fill_all()
            fb.b = bars(trend=0.002, end="2026-12-08")
            self.bot(fb, "2026-12-08").run()
        self.assertEqual(len(self.buys(fb, "XLF")), 1)


class StopFromFillPriceTests(FixTests):
    """Fix 4. Backtest: the 8% stop sits 8% below the price paid (the open). Live set it 8% below the evening close."""

    def test_stop_moves_to_8pct_below_the_fill(self):
        fb = FakeBroker(bars(trend=0.002, end="2026-12-08"))
        hold_state(self.tmp, pending=[{"oid": "b1", "date": "2026-12-07", "role": "sleeve", "id": "XLF-dip",
                                       "side": "buy", "symbol": "XLF", "qty": 35, "why": "entry signal",
                                       "stop_px": 92.0, "decide_px": 100.0}])
        fb.status["b1"] = {"status": "filled", "filled_qty": "35", "filled_avg_price": "103.00",
                           "legs": [{"id": "b1-stop"}], "filled_at": "2026-12-08T14:30:00Z"}
        fb.status["b1-stop"] = {"status": "new", "stop_price": "92.00", "filled_qty": "0"}
        fb.pos["XLF"] = 35
        with self.signals():
            self.bot(fb, "2026-12-08").run()
        rec = self.state()["sleeves"]["XLF-dip"]
        self.assertEqual(rec["stop_px"], 94.76)                       # 103.00 x 0.92
        self.assertEqual(fb.status["b1-stop"]["status"], "canceled")
        new = fb.orders[rec["stop_order"]]
        self.assertEqual((new["type"], new["side"], int(new["qty"]), round(new["stop_price"], 2)),
                         ("stop", "sell", 35, 94.76))

    def test_stop_left_alone_when_the_fill_matches(self):
        fb = FakeBroker(bars(trend=0.002, end="2026-12-08"))
        hold_state(self.tmp, pending=[{"oid": "b1", "date": "2026-12-07", "role": "sleeve", "id": "XLF-dip",
                                       "side": "buy", "symbol": "XLF", "qty": 35, "why": "entry signal",
                                       "stop_px": 92.0, "decide_px": 100.0}])
        fb.status["b1"] = {"status": "filled", "filled_qty": "35", "filled_avg_price": "100.00",
                           "legs": [{"id": "b1-stop"}], "filled_at": "2026-12-08T14:30:00Z"}
        fb.status["b1-stop"] = {"status": "new", "stop_price": "92.00", "filled_qty": "0"}
        fb.pos["XLF"] = 35
        with self.signals():
            self.bot(fb, "2026-12-08").run()
        rec = self.state()["sleeves"]["XLF-dip"]
        self.assertEqual((rec["stop_order"], rec["stop_px"]), ("b1-stop", 92.0))
        self.assertEqual(fb.cancelled, [])

    def test_a_cent_of_rounding_does_not_move_the_stop(self):
        # Filled at $100.01 vs a $100.00 close: 8% below is $92.01 vs $92.00, under the 0.1% move minimum ($0.09).
        fb = FakeBroker(bars(trend=0.002, end="2026-12-08"))
        hold_state(self.tmp, pending=[{"oid": "b1", "date": "2026-12-07", "role": "sleeve", "id": "XLF-dip",
                                       "side": "buy", "symbol": "XLF", "qty": 35, "why": "entry signal",
                                       "stop_px": 92.0, "decide_px": 100.0}])
        fb.status["b1"] = {"status": "filled", "filled_qty": "35", "filled_avg_price": "100.01",
                           "legs": [{"id": "b1-stop"}], "filled_at": "2026-12-08T14:30:00Z"}
        fb.status["b1-stop"] = {"status": "new", "stop_price": "92.00", "filled_qty": "0"}
        fb.pos["XLF"] = 35
        with self.signals():
            self.bot(fb, "2026-12-08").run()
        self.assertEqual(self.state()["sleeves"]["XLF-dip"]["stop_order"], "b1-stop")
        self.assertEqual(fb.cancelled, [])


class CrossCatchUpTests(FixTests):
    """Fix 5. A crossover buy fires only on the crossover night; if GitHub skipped that night's run, live never took
    a trade the backtest takes. The next run now catches it up while the fast average is still above the slow one."""

    def setUp(self):
        super().setUp()
        cross = dict(APPROVED, sleeves=[{"id": "XLF-cross", "ticker": "XLF", "kind": "cross",
                                         "params": sg.sleeve_params("cross"), "weight": 0.1}])
        self.ap.write_text(json.dumps(cross))

    def run_with(self, last_day, cross_day, kind_exit=False):
        fb = FakeBroker(bars(trend=0.002))                                # Mon 2026-12-07
        hold_state(self.tmp, last_entries_day=last_day)
        with self.signals(entry=cross_day, exit=kind_exit):
            self.bot(fb).run()
        return fb

    def test_catches_up_a_crossover_from_a_night_the_bot_did_not_run(self):
        fb = self.run_with("2026-12-03", "2026-12-04")                    # ran Thu, missed Fri (the cross)
        self.assertEqual(len(self.buys(fb, "XLF")), 1)
        self.assertEqual(self.state()["last_entries_day"], "2026-12-07")

    def test_no_catch_up_when_the_bot_ran_that_night(self):
        fb = self.run_with("2026-12-04", "2026-12-04")                    # it saw Friday's cross (e.g. paused)
        self.assertEqual(self.buys(fb, "XLF"), [])

    def test_no_catch_up_when_the_trend_already_turned(self):
        fb = self.run_with("2026-12-03", "2026-12-04", kind_exit=True)    # fast back below slow tonight
        self.assertEqual(self.buys(fb, "XLF"), [])

    def test_no_catch_up_of_an_old_crossover(self):
        fb = self.run_with("2026-11-20", "2026-11-24")                    # 9 trading days back: too old
        self.assertEqual(self.buys(fb, "XLF"), [])

    def test_no_catch_up_before_the_first_run_with_this_fix(self):
        fb = FakeBroker(bars(trend=0.002))
        hold_state(self.tmp)                                              # no last_entries_day saved yet
        with self.signals(entry="2026-12-04"):
            self.bot(fb).run()
        self.assertEqual(self.buys(fb, "XLF"), [])

    def test_dip_sleeves_are_not_caught_up(self):
        self.ap.write_text(json.dumps(APPROVED))                          # XLF-dip: a short trade, no catch-up
        fb = self.run_with("2026-12-03", "2026-12-04")
        self.assertEqual(self.buys(fb, "XLF"), [])


class SipBarsTests(unittest.TestCase):
    """Fix 3. Live decisions used IEX-only prices (one exchange); the backtests use official all-exchange prices.
    Alpaca's free plan serves all-exchange (SIP) bars that end 15+ minutes ago."""

    NOW = dt.datetime(2026, 12, 8, 1, 31, tzinfo=dt.timezone.utc)        # 7:31 PM Central on Dec 7

    class Resp:
        def __init__(self, code, body):
            self.status_code, self.body = code, body
            self.text = json.dumps(body)

        def json(self):
            return self.body

    BARS = {"bars": {"SPY": [{"t": "2026-12-07T05:00:00Z", "o": 600.0, "h": 605.0, "l": 598.0, "c": 603.0}]},
            "next_page_token": None}

    def fetch(self, answers):
        calls = []

        def fake(method, url, headers=None, timeout=None, params=None, **kw):
            calls.append(dict(params or {}))
            return answers[params.get("feed")]
        a = br.Alpaca("k", "s")
        with mock.patch.object(br.requests, "request", side_effect=fake):
            out = a.daily_bars(["SPY"], now=self.NOW)
        return a, out, calls

    def test_asks_for_all_exchange_bars_ending_15_minutes_ago(self):
        a, out, calls = self.fetch({"sip": self.Resp(200, self.BARS)})
        self.assertEqual([c["feed"] for c in calls], ["sip"])
        end = dt.datetime.fromisoformat(calls[0]["end"].replace("Z", "+00:00"))
        self.assertLessEqual(end, self.NOW - dt.timedelta(minutes=15))
        self.assertGreater(end, self.NOW - dt.timedelta(hours=1))
        self.assertEqual(float(out["C"]["SPY"].iloc[-1]), 603.0)
        self.assertEqual(a.feed, "sip")

    def test_falls_back_to_iex_when_alpaca_refuses_sip(self):
        refused = self.Resp(422, {"code": 42210000, "message": "subscription does not permit querying recent SIP data"})
        iex = {"bars": {"SPY": [{"t": "2026-12-07T05:00:00Z", "o": 600.1, "h": 604.9, "l": 598.2, "c": 602.9}]},
               "next_page_token": None}
        a, out, calls = self.fetch({"sip": refused, "iex": self.Resp(200, iex)})
        self.assertEqual([c["feed"] for c in calls], ["sip", "iex"])
        self.assertEqual(float(out["C"]["SPY"].iloc[-1]), 602.9)
        self.assertEqual(a.feed, "iex")

    def test_any_sip_error_falls_back_to_iex_and_keeps_the_reason(self):
        # A night on the old IEX prices beats a crashed night with no trading; the reason goes in the alert.
        bad = self.Resp(422, {"message": "invalid end"})
        a, out, calls = self.fetch({"sip": bad, "iex": self.Resp(200, self.BARS)})
        self.assertEqual([c["feed"] for c in calls], ["sip", "iex"])
        self.assertEqual(a.feed, "iex")
        self.assertIn("invalid end", a.feed_error)

    def test_raises_when_iex_fails_too(self):
        down = self.Resp(500, {"message": "internal error"})
        with self.assertRaises(RuntimeError):
            self.fetch({"sip": down, "iex": down})

    def test_bot_alerts_when_it_had_to_use_iex(self):
        fb = FakeBroker(bars(trend=0.002))
        fb.feed, fb.feed_error = "iex", "Alpaca GET /v2/stocks/bars -> 422: invalid end"
        tmp = pathlib.Path(tempfile.mkdtemp())
        ap = tmp / "approved.json"
        ap.write_text(json.dumps(APPROVED))
        sent = []
        Bot(fb, state_dir=tmp / "state", approved_path=ap, pause_path=tmp / "PAUSE", sell_all_path=tmp / "SELL_ALL",
            today=pd.Timestamp("2026-12-07").date(), notify=sent.append, sleep=lambda s: None).run()
        alerts = [line for line in sent[-1].splitlines() if line.startswith("ALERT:") and "IEX" in line]
        self.assertEqual(len(alerts), 1)
        self.assertIn("422: invalid end", alerts[0])


class SameRiskSpyTests(FixTests):
    """Reporting. The 3/6/12-month checks also compare the bot with SPY held at the bot's own worst drop (the rest in
    cash at 0%, as in the bot's backtests): a bot holding cash gets smaller drops than SPY automatically."""

    def check(self, bot_worst, equity):
        hold_state(self.tmp, worst_drop=bot_worst,
                   bench={"symbol": "SPY", "start_date": "2026-09-01",
                          "closes": {"2026-09-01": 100.0, "2026-10-01": 110.0, "2026-11-01": 99.0, "2026-12-01": 105.0}})
        b = self.bot(FakeBroker(bars()), "2026-12-07")                    # 3-month check due 2026-12-01
        lines = b.checkpoints(equity)
        return lines, b.state["checkpoints"]["3-month"]

    def test_bot_with_half_of_spys_drop_is_judged_against_half_spy(self):
        # SPY: +5.0%, worst drop -10% (110 -> 99). Bot: +4.0%, worst drop -5% -> same risk = 50% SPY = +2.5%.
        lines, rec = self.check(-0.05, 104_000)
        self.assertAlmostEqual(rec["spy_same_risk_return"], 0.025, places=6)
        self.assertTrue(rec["beat_same_risk"])
        self.assertTrue(any("same risk" in line.lower() for line in lines))

    def test_bot_that_dropped_more_than_spy_needs_leveraged_spy(self):
        # Bot -12% vs SPY -10%: same risk = 120% SPY = +6.0% > the bot's +4.0%.
        lines, rec = self.check(-0.12, 104_000)
        self.assertAlmostEqual(rec["spy_same_risk_return"], 0.06, places=6)
        self.assertFalse(rec["beat_same_risk"])


if __name__ == "__main__":
    unittest.main()
