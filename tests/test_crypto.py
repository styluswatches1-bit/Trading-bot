#!/usr/bin/env python3
"""Offline tests for crypto/bot.py (the run loop around the BTC/ETH/SOL wallets). No network.
The wallets' own rules are tested in tests/test_trend.py. The memecoin wallet's tests were removed with it on
2026-12-08.

Run:  python3 -m unittest discover -s tests -v
"""
import datetime as dt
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

    def test_no_memecoin_code_left(self):
        for name in ("scout", "rug_checker", "executor", "risk", "news", "learning", "config"):
            self.assertFalse(os.path.exists(os.path.join(ROOT, "crypto", name + ".py")), name)


if __name__ == "__main__":
    unittest.main()
