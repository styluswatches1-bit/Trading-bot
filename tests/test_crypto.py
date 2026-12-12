#!/usr/bin/env python3
"""Offline tests for crypto/bot.py (the run loop around the BTC/ETH/SOL wallets). No network.
The wallets' own rules are tested in tests/test_trend.py. The memecoin wallet's tests were removed with it on
2026-12-08.

Run:  python3 -m unittest discover -s tests -v
"""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from crypto import bot, trend  # noqa: E402

NOON_CT = dt.datetime(2026, 12, 9, 18, 0, tzinfo=dt.timezone.utc)
EVENING_CT = dt.datetime(2026, 12, 10, 2, 30, tzinfo=dt.timezone.utc)   # 8:30 PM Central, Dec 9


class BotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.msgs = []
        self.outbox = os.path.join(self.tmp.name, "outbox.md")
        s = trend.new_state()
        s["slots"]["BTC"].update(cash=0.0, qty=0.0002, entry=50_000.0)
        s["history"].append({"day": "2026-12-08", "equity": 31.5, "held": ["BTC"]})
        self.trend_file = os.path.join(self.tmp.name, "trend.json")
        trend.save(s, self.trend_file)
        self.wallets = [("Trend wallet", self.trend_file, trend.COINS),
                        ("Hold wallet", os.path.join(self.tmp.name, "missing.json"), trend.COINS)]
        os.environ.pop("CRYPTO_FORCE_SUMMARY", None)

    def tearDown(self):
        self.tmp.cleanup()

    def go(self, now, state, daily_all=lambda notify: None):
        return bot.run(self.msgs.append, now=now, state=state, outbox_path=self.outbox, wallets=self.wallets,
                       daily_all=daily_all)

    def test_quiet_run_still_logs_a_line(self):
        line = self.go(NOON_CT, {})
        self.assertIn("no new daily close", line)
        self.assertEqual(self.msgs, [])

    def test_wallet_line_is_logged(self):
        line = self.go(NOON_CT, {}, daily_all=lambda notify: "trend wallet 2026-12-08: $31.50 (BTC)")
        self.assertIn("trend wallet 2026-12-08", line)

    def test_alerts_once_a_day_when_kraken_prices_stay_missing(self):
        note = f"{trend.WAITING} for the 2026-12-09 close: Trend wallet"
        waiting = lambda notify: note   # noqa: E731
        alerts = lambda: [m for m in self.msgs if m.startswith("⚠️ Crypto bot")]   # noqa: E731
        state, dec10 = {}, dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc)
        self.go(dec10 + dt.timedelta(hours=5, minutes=30), state, waiting)        # 5:30 UTC: Kraken may just be slow
        self.assertEqual(alerts(), [])
        line = self.go(dec10 + dt.timedelta(hours=6, minutes=7), state, waiting)
        self.assertIn(note, line)
        self.assertEqual(len(alerts()), 1)
        self.assertIn(f"Crypto bot: {note} (6 hours after that close)", alerts()[0])
        self.go(dec10 + dt.timedelta(hours=9), state, waiting)                    # once a day
        self.go(dec10 + dt.timedelta(hours=9), state, lambda notify: "trend wallet 2026-12-09: $31.50")
        self.assertEqual(len(alerts()), 1)
        self.go(dec10 + dt.timedelta(days=1, hours=7), state, waiting)
        self.assertEqual(len(alerts()), 2)

    def test_daily_summary_once_after_8pm(self):
        state = {}
        self.go(EVENING_CT, state)
        self.go(EVENING_CT + dt.timedelta(hours=1), state)
        sums = [m for m in self.msgs if "daily summary" in m]
        self.assertEqual(len(sums), 1)
        self.assertIn("Trend wallet: $31.50 (+5.0% since start), BTC", sums[0])
        self.assertIn("Hold wallet: not started yet", sums[0])

    def test_outbox_sent_once(self):
        with open(self.outbox, "w") as f:
            f.write("📘 Crypto weekly review")
        state = {}
        self.go(NOON_CT, state)
        self.go(NOON_CT + dt.timedelta(hours=1), state)
        self.assertEqual(sum("weekly review" in m for m in self.msgs), 1)

    def test_only_paper_mode(self):
        os.environ["CRYPTO_MODE"] = "live"
        try:
            self.assertEqual(bot.main(), 1)
        finally:
            del os.environ["CRYPTO_MODE"]

    def test_state_round_trip(self):
        path = os.path.join(self.tmp.name, "s.json")
        bot.save_state({"outbox_sent": "abc", "last_summary": "2026-12-09"}, path)
        self.assertEqual(bot.load_state(path), {"outbox_sent": "abc", "last_summary": "2026-12-09"})

    def test_dashboard_export(self):
        from crypto import dashboard_export
        s = trend.load(self.trend_file)
        s["log"].insert(0, {"day": "2026-12-08", "coin": "BTC", "side": "BUY", "price": 50_000.0})
        s["log"].insert(0, {"day": "2026-12-09", "coin": "ETH", "side": "SELL", "price": 3_000.0, "pnl": 0.5})
        trend.save(s, self.trend_file)
        wallets = {"trend": dict(trend.WALLETS["trend"], file=self.trend_file),
                   "hold": dict(trend.WALLETS["hold"], file=os.path.join(self.tmp.name, "missing.json"))}
        out = os.path.join(self.tmp.name, "dashboard.json")
        self.assertTrue(dashboard_export.write(NOON_CT, out, wallets))
        with open(out) as f:
            d = json.load(f)
        self.assertEqual(set(d), {"summary", "wallets", "wallet", "positions", "trades", "watch", "review",
                                  "chart_read"})
        sm = d["summary"][0]
        self.assertEqual(sm["updated_at"], "2026-12-09T18:00+00:00")
        self.assertEqual((sm["total"], sm["start"], sm["held"]), (61.5, 60.0, 1))
        tw, hw = d["wallets"]
        self.assertEqual((tw["value"], tw["change_pct"], tw["held_list"], tw["realized"]), (31.5, 5.0, "BTC", 0.5))
        self.assertEqual((hw["value"], hw["started"]), (30.0, False))
        self.assertEqual(d["positions"], [{"wallet": "Trend wallet", "coin": "BTC", "entry": 50_000.0,
                                           "since": "", "qty": 0.0002}])
        self.assertEqual([t["side"] for t in d["trades"]], ["SELL", "BUY"])
        self.assertEqual(d["wallet"], [{"day": "2026-12-08", "wallet": "Trend wallet", "value": 31.5,
                                        "change_pct": 5.0}])

    def test_dashboard_vs_hold_and_watch(self):
        from crypto import dashboard_export
        hold = trend.new_state()
        hold["history"] = [{"day": "2026-12-07", "equity": 30.0, "held": []},
                           {"day": "2026-12-08", "equity": 27.0, "held": ["BTC", "ETH", "SOL"]}]   # -10%
        hold_file = os.path.join(self.tmp.name, "hold.json")
        trend.save(hold, hold_file)
        s = trend.load(self.trend_file)
        s["history"] = [{"day": "2026-12-06", "equity": 30.0, "held": []},
                        {"day": "2026-12-07", "equity": 30.0, "held": []},
                        {"day": "2026-12-08", "equity": 30.0, "held": []}]              # flat, all cash
        s["slots"]["BTC"].update(cash=10.0, qty=0.0, entry=None)
        s["watch"] = {"BTC": {"day": "2026-12-08", "close": 50.0, "sma200": 60.0},
                      "ETH": {"day": "2026-12-08", "close": 100.0, "sma200": 101.0}}
        s["log"] = [{"day": "2026-12-08", "coin": "ETH", "side": "SELL", "price": 1.0, "pnl": -1.0},
                    {"day": "2026-12-05", "coin": "ETH", "side": "SELL", "price": 1.0, "pnl": 2.0}]
        trend.save(s, self.trend_file)
        wallets = {"trend": dict(trend.WALLETS["trend"], file=self.trend_file),
                   "hold": dict(trend.WALLETS["hold"], file=hold_file)}
        d = dashboard_export.build(NOON_CT, wallets)
        tw, hw = d["wallets"]
        self.assertEqual((tw["vs_hold_pts"], hw["vs_hold_pts"]), (10.0, None))   # flat vs -10%
        self.assertEqual(tw["win_rate"], 50.0)
        self.assertEqual(d["summary"][0]["hold_from"], "2026-12-07")
        self.assertEqual(tw["vs_hold_from"], "2026-12-07")
        self.assertEqual([(r["coin"], r["to_buy_pct"]) for r in d["watch"]], [("ETH", 1.0), ("BTC", 20.0)])

    def test_dashboard_vs_hold_uses_the_same_days(self):
        """Since 2026-12-12 (quant review): a wallet that started after the hold wallet is compared over its own
        days, and the basket against holding its own coins (history "hold_equity"), not the 3-coin hold wallet."""
        from crypto import dashboard_export
        hold = trend.new_state()
        hold["history"] = [{"day": "2026-12-07", "equity": 30.0, "held": []},
                           {"day": "2026-12-08", "equity": 27.0, "held": ["BTC", "ETH", "SOL"]},
                           {"day": "2026-12-09", "equity": 24.0, "held": ["BTC", "ETH", "SOL"]}]
        late = trend.new_state()                                         # starts Dec 8, all cash
        late["history"] = [{"day": "2026-12-08", "equity": 30.0, "held": []},
                           {"day": "2026-12-09", "equity": 30.0, "held": []}]
        basket = trend.new_state(trend.BASKET)
        basket["history"] = [{"day": "2026-12-07", "equity": 200.0, "held": []},
                             {"day": "2026-12-08", "equity": 200.0, "held": []},
                             {"day": "2026-12-09", "equity": 210.0, "held": [], "hold_equity": 150.0}]
        files = {}
        for k, s in (("hold", hold), ("sma50", late), ("basket", basket)):
            files[k] = os.path.join(self.tmp.name, f"{k}.json")
            trend.save(s, files[k])
        wallets = {k: dict(trend.WALLETS[k], file=files[k]) for k in files}
        rows = {r["key"]: r for r in dashboard_export.build(NOON_CT, wallets)["wallets"]}
        # hold went 27 -> 24 over the 50-day wallet's own days (-11.1%), not 30 -> 24 (-20%) since Dec 7
        self.assertEqual((rows["sma50"]["vs_hold_pts"], rows["sma50"]["vs_hold_from"]), (11.11, "2026-12-08"))
        self.assertEqual((rows["basket"]["vs_hold_pts"], rows["basket"]["vs_hold_from"]), (30.0, "2026-12-07"))
        self.assertIsNone(rows["hold"]["vs_hold_pts"])
        del basket["history"][-1]["hold_equity"]                       # not tracked yet: no comparison at all
        trend.save(basket, files["basket"])
        rows = {r["key"]: r for r in dashboard_export.build(NOON_CT, wallets)["wallets"]}
        self.assertEqual((rows["basket"]["vs_hold_pts"], rows["basket"]["vs_hold_from"]), (None, ""))

    def test_summary_extra_lines(self):
        fake = lambda now: {"summary": [{"hold_from": "2026-12-07"}],
                            "wallets": [{"wallet": "Trend wallet", "vs_hold_pts": 10.0},
                                        {"wallet": "Hold wallet", "vs_hold_pts": None}],
                            "watch": [{"coin": "ETH", "wallet": "Breakout basket", "to_buy_pct": 1.0},
                                      {"coin": "BTC", "wallet": "Trend wallet", "to_buy_pct": None}]}
        self.assertEqual(bot.extra_lines(fake), ["Vs just holding, same days (basket: vs its own 20 coins): "
                                                 "Trend +10.0 pts",
                                                 "Closest to a buy: ETH (Breakout basket) needs +1.0%"])
        self.assertEqual(bot.extra_lines(lambda now: 1 / 0), [])

    def test_dashboard_export_never_raises(self):
        from crypto import dashboard_export
        self.assertFalse(dashboard_export.write(NOON_CT, os.path.join(self.tmp.name, "d.json"), {"x": {}}))

    def test_no_memecoin_code_left(self):
        for name in ("scout", "rug_checker", "executor", "risk", "news", "learning", "config"):
            self.assertFalse(os.path.exists(os.path.join(ROOT, "crypto", name + ".py")), name)


def sawtooth_ohlc(cycles=20, step=2.0, start="2025-01-01"):
    """[(day, high, low, close)] rising in a zigzag (up 14 days, down 6), like a coin in an uptrend."""
    out, base, d0 = [], 100.0, dt.date.fromisoformat(start)
    closes = []
    for _ in range(cycles):
        closes += [base + 10 * i / 14 for i in range(14)] + [base + 10 - 8 * i / 6 for i in range(6)]
        base += step
    for i, c in enumerate(closes):
        out.append(((d0 + dt.timedelta(days=i)).isoformat(), c * 1.01, c * 0.99, c))
    return out


class ChartReadAndScorecardTests(unittest.TestCase):
    """Chart read (info only) and the closed-trade scorecard, added 2026-12-10 from the AI trading course."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.json = os.path.join(self.tmp.name, "chart_read.json")
        self.csv = os.path.join(self.tmp.name, "chart_reads.csv")
        self.ohlc = {pair: sawtooth_ohlc() for pair in trend.COINS.values()}

    def tearDown(self):
        self.tmp.cleanup()

    def test_chart_update_saves_once_per_daily_close(self):
        note = bot.chart_update(self.json, self.csv, self.ohlc)
        last_day = self.ohlc["XBTUSD"][-1][0]
        self.assertEqual(note, f"chart read {last_day}")
        with open(self.json) as f:
            saved = json.load(f)
        self.assertEqual([r["asset"] for r in saved["rows"]], ["BTC", "ETH", "SOL"])
        self.assertIsNone(bot.chart_update(self.json, self.csv, self.ohlc))       # same close: nothing new
        with open(self.csv) as f:
            self.assertEqual(len(f.read().splitlines()), 4)                        # header + 3 coins, no repeats
        lines = bot.chart_lines(self.json)
        self.assertTrue(lines[0].startswith("📐 Chart read (info only"))
        self.assertEqual([ln.split(" ")[0] for ln in lines[1:]], ["BTC", "ETH", "SOL"])

    def test_chart_update_never_raises_and_skips_without_prices(self):
        self.assertIsNone(bot.chart_update(self.json, self.csv, {}))
        self.assertIsNone(bot.chart_update(self.json, self.csv, {"XBTUSD": [("bad",)]}))
        self.assertEqual(bot.chart_lines(os.path.join(self.tmp.name, "missing.json")), [])
        self.assertFalse(os.path.exists(self.json))

    def test_run_logs_the_chart_note_and_trades_nothing_more(self):
        msgs = []
        line = bot.run(msgs.append, now=NOON_CT, state={}, outbox_path=os.path.join(self.tmp.name, "o.md"),
                       wallets=[], daily_all=lambda notify: None, chart=lambda: "chart read 2026-12-09")
        self.assertIn("chart read 2026-12-09", line)
        self.assertEqual(msgs, [])

    def test_trade_stats_from_the_log(self):
        from crypto import dashboard_export as de
        log = [{"day": "2026-12-20", "coin": "BTC", "side": "SELL", "price": 90.0, "pnl": -1.0},
               {"day": "2026-12-15", "coin": "BTC", "side": "BUY", "price": 100.0},
               {"day": "2026-12-12", "coin": "ETH", "side": "SELL", "price": 120.0, "pnl": 2.0},
               {"day": "2026-12-11", "coin": "ETH", "side": "BUY", "price": 100.0}]   # newest first
        fee = (1 - trend.COST) ** 2
        rets = de.closed_returns(log)
        self.assertEqual(len(rets), 2)
        self.assertAlmostEqual(rets[0], 1.2 * fee - 1)
        self.assertAlmostEqual(rets[1], 0.9 * fee - 1)
        st = de.trade_stats(log)
        self.assertAlmostEqual(st["expectancy_pct"], round(100 * (rets[0] + rets[1]) / 2, 2))
        self.assertEqual(de.trade_stats([])["expectancy_pct"], None)
        old = [{"day": "2026-12-09", "coin": "SOL", "side": "SELL", "price": 110.0, "pnl": 1.0},
               {"day": "2026-12-05", "coin": "SOL", "side": "BUY", "price": 100.0}]
        self.assertAlmostEqual(de.closed_returns(old)[0], 1.1 * (1 - trend.OLD_COST) ** 2 - 1)  # before the fee change

    def test_summary_scorecard_line(self):
        fake = lambda now: {"summary": [{"hold_from": "2026-12-08"}], "watch": [],
                            "wallets": [{"wallet": "Trend wallet", "key": "trend", "sells": 0, "wins": 0,
                                         "expectancy_pct": None, "vs_hold_pts": None},
                                        {"wallet": "50-day wallet", "key": "sma50", "sells": 3, "wins": 1,
                                         "expectancy_pct": -0.84, "vs_hold_pts": None},
                                        {"wallet": "Hold wallet", "key": "hold", "sells": 0, "wins": 0,
                                         "expectancy_pct": None, "vs_hold_pts": None}]}
        self.assertEqual(bot.extra_lines(fake), ["Closed trades (30 before real money is discussed): Trend 0, "
                                                 "50-day 3 (1 won, avg trade -0.8%)"])

    def test_watch_rows_for_the_50_day_wallet(self):
        from crypto import dashboard_export as de
        s = trend.new_state()
        s["watch"] = {"BTC": {"day": "2026-12-11", "close": 100.0, "sma50": 104.0}}
        rows = de.watch_rows("50-day wallet", s)
        self.assertEqual((rows[0]["rule"], rows[0]["buy_at"], rows[0]["to_buy_pct"]), ("50-day average", 104.0, 4.0))

    def test_long_messages_split_at_line_breaks(self):
        from crypto.clients import pieces
        msg = "\n".join("z" * 120 for _ in range(40))
        parts = pieces(msg)
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(len(p) <= 1900 for p in parts))
        self.assertEqual("\n".join(parts), msg)


class ReviewTests(unittest.TestCase):
    def test_outbox_review_on_dashboard(self):
        import tempfile as tf
        from crypto import dashboard_export as de
        with tf.TemporaryDirectory() as d:
            p = os.path.join(d, "outbox.md")
            self.assertIsNone(de.latest_review(p))
            with open(p, "w") as f:
                f.write("📘 Crypto weekly review: 2026-12-11\nTrend wallet: $30.00\nVerdict: too early.\nSuggestions:\n- None this week: no trades yet\n")
            r = de.latest_review(p)
            self.assertEqual(r["date"], "2026-12-11")
            self.assertTrue(r["text"].endswith("Verdict: too early."))
            self.assertEqual(r["suggestions"], ["None this week: no trades yet"])


if __name__ == "__main__":
    unittest.main()
