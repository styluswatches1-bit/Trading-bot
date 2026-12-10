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
        self.assertEqual(set(d), {"summary", "wallets", "wallet", "positions", "trades", "watch", "review"})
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
        self.assertEqual([(r["coin"], r["to_buy_pct"]) for r in d["watch"]], [("ETH", 1.0), ("BTC", 20.0)])

    def test_summary_extra_lines(self):
        fake = lambda now: {"summary": [{"hold_from": "2026-12-07"}],
                            "wallets": [{"wallet": "Trend wallet", "vs_hold_pts": 10.0},
                                        {"wallet": "Hold wallet", "vs_hold_pts": None}],
                            "watch": [{"coin": "ETH", "wallet": "Breakout basket", "to_buy_pct": 1.0},
                                      {"coin": "BTC", "wallet": "Trend wallet", "to_buy_pct": None}]}
        self.assertEqual(bot.extra_lines(fake), ["Vs just holding (since 2026-12-07): Trend +10.0 pts",
                                                 "Closest to a buy: ETH (Breakout basket) needs +1.0%"])
        self.assertEqual(bot.extra_lines(lambda now: 1 / 0), [])

    def test_dashboard_export_never_raises(self):
        from crypto import dashboard_export
        self.assertFalse(dashboard_export.write(NOON_CT, os.path.join(self.tmp.name, "d.json"), {"x": {}}))

    def test_no_memecoin_code_left(self):
        for name in ("scout", "rug_checker", "executor", "risk", "news", "learning", "config"):
            self.assertFalse(os.path.exists(os.path.join(ROOT, "crypto", name + ".py")), name)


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
