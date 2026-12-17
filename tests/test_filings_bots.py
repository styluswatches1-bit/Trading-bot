"""Offline tests: the SEC filings block (info only, filings/) in the stock bot's nightly Discord message and in the
crypto bot's daily summary. No network: the stock bot's broker and SEC are faked (saved SEC data in tests/data/sec/).
Needs pandas (the stock bot's own test helpers). Not run by the bots' workflows, so a filings test can never stop a
bot; run it with the full suite:  python3 -m unittest discover -s tests
"""
import contextlib
import datetime as dt
import inspect
import io
import json
import os
import pathlib
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import pandas as pd  # noqa: E402

import filings  # noqa: E402
from crypto import bot as cbot, trend  # noqa: E402
from rules import bot as rbot  # noqa: E402
from test_filings import NOW, UA, FakeSec  # noqa: E402
from test_rules import APPROVED, FakeBroker, bars  # noqa: E402

BLOCK = ("🏛️ SEC filings (info only): 1 new filing (no trading rule reads these)\n"
         "AAPL 8-K: Earnings results, filed Dec 7 <https://www.sec.gov/Archives/edgar/data/320193/x/y-index.htm>")


class StockBlockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.ap = self.tmp / "approved.json"
        self.ap.write_text(json.dumps(APPROVED))

    def night(self, broker, filings_fn=None, day="2026-12-07", where=None):
        where = where or self.tmp / "night"
        sent = []
        status = rbot.Bot(broker, state_dir=where / "state", approved_path=self.ap, pause_path=where / "PAUSE",
                          sell_all_path=where / "SELL_ALL", today=pd.Timestamp(day).date(), notify=sent.append,
                          sleep=lambda s: None, filings=filings_fn).run()
        return status, sent, where

    @staticmethod
    def orders(fb):
        return sorted((o["side"], o["symbol"], int(o["qty"])) for o in fb.orders.values())

    def test_block_comes_after_the_chart_read_and_after_every_order(self):
        b = bars(trend=0.002)
        fb = FakeBroker(b)
        calls = []

        def fake(now):
            calls.append((now, len(fb.orders)))
            return BLOCK
        status, sent, where = self.night(fb, fake)
        self.assertEqual(status, "ok")
        msg = sent[-1]
        self.assertTrue(msg.endswith(BLOCK), msg[-400:])
        self.assertLess(msg.index("📐 Chart read (info only"), msg.index("🏛️ SEC filings (info only)"))
        self.assertEqual(len(calls), 1)                                   # once a night
        self.assertEqual(calls[0][1], len(fb.orders))                     # after every order was sent
        self.assertGreater(len(fb.orders), 0)
        self.assertNotIn("SEC filings", (where / "state" / "runs.log").read_text())       # kept out of runs.log
        # the same night without the block: the same orders (no rule reads it)
        fb2 = FakeBroker(b)
        status2, sent2, _ = self.night(fb2, None, where=self.tmp / "plain")
        self.assertEqual(status2, "ok")
        self.assertNotIn("SEC filings", sent2[-1])
        self.assertEqual(self.orders(fb2), self.orders(fb))

    def test_a_broken_filings_check_never_stops_the_night(self):
        b = bars(trend=0.002)
        fb = FakeBroker(b)

        def boom(now):
            raise RuntimeError("SEC exploded")
        status, sent, _ = self.night(fb, boom)
        self.assertEqual(status, "ok")
        self.assertIn("📐 Chart read (info only", sent[-1])
        self.assertNotIn("SEC filings", sent[-1])
        fb2 = FakeBroker(b)
        self.night(fb2, None, where=self.tmp / "plain")
        self.assertEqual(self.orders(fb), self.orders(fb2))

    def test_no_block_on_nights_without_trading(self):
        calls = []
        status, sent, _ = self.night(FakeBroker(bars(end="2026-12-04")), lambda now: calls.append(now) or BLOCK)
        self.assertTrue(status.startswith("skipped"))
        self.assertEqual(calls, [])
        # a night that sends a message but doesn't trade (no approved rules): the message has no SEC block
        self.ap.write_text(json.dumps(dict(APPROVED, synthetic=True)))
        status, sent, _ = self.night(FakeBroker(bars(trend=0.002)), lambda now: calls.append(now) or BLOCK,
                                     where=self.tmp / "unapproved")
        self.assertEqual(status, "not approved")
        self.assertTrue(sent and "Alpaca keys work" in sent[-1])
        self.assertNotIn("SEC filings", sent[-1])
        self.assertEqual(calls, [])

    def test_filings_count_as_posted_only_when_discord_took_the_message(self):
        for answer, remembered in ((False, 0), (True, 1), (None, 1)):        # None: a sender that can't tell
            marks = []
            where = self.tmp / f"n{answer}"
            rbot.Bot(FakeBroker(bars(trend=0.002)), state_dir=where / "state", approved_path=self.ap,
                     pause_path=where / "PAUSE", sell_all_path=where / "SELL_ALL",
                     today=pd.Timestamp("2026-12-07").date(), notify=lambda body, a=answer: a, sleep=lambda s: None,
                     filings=lambda now: (BLOCK, lambda: marks.append(1))).run()
            self.assertEqual(len(marks), remembered, answer)

        def refuse(body):
            raise RuntimeError("Discord down")
        marks = []
        where = self.tmp / "raises"
        status = rbot.Bot(FakeBroker(bars(trend=0.002)), state_dir=where / "state", approved_path=self.ap,
                          pause_path=where / "PAUSE", sell_all_path=where / "SELL_ALL",
                          today=pd.Timestamp("2026-12-07").date(), notify=refuse, sleep=lambda s: None,
                          filings=lambda now: (BLOCK, lambda: marks.append(1))).run()
        self.assertEqual((status, marks), ("ok", []))

    def test_off_unless_main_turns_it_on(self):
        status, sent, _ = self.night(FakeBroker(bars(trend=0.002)))              # tests never reach SEC
        self.assertNotIn("SEC filings", sent[-1])
        self.assertIn("Bot(broker, filings=stock_filings)", inspect.getsource(rbot.main))

    def test_stock_filings_checks_every_watched_company(self):
        fake = FakeSec()
        path = self.tmp / "filings_seen.json"
        text, posted = rbot.stock_filings(NOW, state_path=path, sec=fake.sec())
        self.assertTrue(text.startswith("🏛️ SEC filings (info only)"), text)
        asked = [int(u.rsplit("CIK", 1)[1][:10]) for u, _, _ in fake.calls]
        self.assertEqual(asked, list(filings.STOCK.values()))                    # AAPL, GLD, QQQ and XLI leaders
        self.assertTrue(all(h["User-Agent"] == UA for _, h, _ in fake.calls))
        self.assertFalse(path.exists())                                          # not until Discord took it
        posted()
        self.assertTrue(path.exists())
        # a broken check: a short note instead of the block, never an error
        note, posted = rbot.stock_filings(NOW, state_path=self.tmp / "f" / "x.json", sec="not a Sec")
        self.assertEqual(note, "🏛️ SEC filings (info only): skipped this time (AttributeError).")
        self.assertIsNone(posted())


class CryptoBlockTests(unittest.TestCase):
    EVENING = dt.datetime(2026, 12, 10, 2, 30, tzinfo=dt.timezone.utc)     # 8:30 PM Central, Dec 9
    NOON = dt.datetime(2026, 12, 9, 18, 0, tzinfo=dt.timezone.utc)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.msgs = []
        s = trend.new_state()
        self.trend_file = os.path.join(self.tmp.name, "trend.json")
        trend.save(s, self.trend_file)
        self.wallets = [("Trend wallet", self.trend_file, trend.COINS)]
        os.environ.pop("CRYPTO_FORCE_SUMMARY", None)

    def tearDown(self):
        os.environ.pop("CRYPTO_FORCE_SUMMARY", None)
        self.tmp.cleanup()

    def go(self, now, state, filings_fn):
        return cbot.run(self.msgs.append, now=now, state=state, outbox_path=os.path.join(self.tmp.name, "o.md"),
                        wallets=self.wallets, daily_all=lambda notify: None, chart=lambda: None, filings=filings_fn)

    def test_daily_summary_ends_with_the_block_once_a_day(self):
        calls = []

        def fake(now):
            calls.append(now)
            return "🏛️ SEC filings (info only): nothing new from the 3 companies watched."
        state = {}
        self.go(self.NOON, state, fake)
        self.assertEqual(calls, [])                                      # no summary at noon, no SEC check
        self.go(self.EVENING, state, fake)
        self.assertEqual(len(calls), 1)
        self.assertTrue(self.msgs[-1].startswith("📊 Crypto bot daily summary"), self.msgs[-1][:80])
        self.assertTrue(self.msgs[-1].endswith("\n\n🏛️ SEC filings (info only): nothing new from the 3 companies "
                                               "watched."))
        self.go(self.EVENING + dt.timedelta(hours=1), state, fake)       # the next hourly run: no second summary
        self.assertEqual(len(calls), 1)

    def test_a_broken_filings_check_never_stops_the_summary(self):
        def boom(now):
            raise RuntimeError("SEC exploded")
        line = self.go(self.EVENING, {}, boom)
        self.assertIn("sent the daily summary", line)
        self.assertTrue(self.msgs[-1].startswith("📊 Crypto bot daily summary"))
        self.assertNotIn("SEC filings", self.msgs[-1])

    def test_manual_summary_has_it_too(self):
        os.environ["CRYPTO_FORCE_SUMMARY"] = "true"
        self.go(self.NOON, {}, lambda now: "🏛️ SEC filings (info only): x")
        self.assertTrue(self.msgs[-1].endswith("🏛️ SEC filings (info only): x\n(manual run)"))

    def test_off_unless_main_turns_it_on(self):
        cbot.run(self.msgs.append, now=self.EVENING, state={}, outbox_path=os.path.join(self.tmp.name, "o.md"),
                 wallets=self.wallets, daily_all=lambda notify: None, chart=lambda: None)
        self.assertNotIn("SEC filings", self.msgs[-1])
        self.assertIn("run(notify, state=state, filings=crypto_filings)", inspect.getsource(cbot.main))

    def test_crypto_filings_coinbase_robinhood_strategy(self):
        fake = FakeSec()
        path = os.path.join(self.tmp.name, "filings_seen.json")
        with contextlib.redirect_stdout(io.StringIO()):
            text, posted = cbot.crypto_filings(NOW, state_path=path, sec=fake.sec())
        asked = [int(u.rsplit("CIK", 1)[1][:10]) for u, _, _ in fake.calls]
        self.assertEqual(asked, [1679788, 1783879, 1050446])
        self.assertEqual(text.split("\n")[0], "🏛️ SEC filings (info only): 2 new filings (no trading rule reads these)")
        self.assertIn("MSTR 8-K: Other events (often Strategy's bitcoin buys), filed Dec 16 <", text)
        self.assertNotIn("Form 4", text)                              # the bots' blocks are 8-K, 10-Q and 10-K only
        posted()
        again, _ = cbot.crypto_filings(NOW + dt.timedelta(days=1), state_path=path, sec=FakeSec().sec())
        self.assertEqual(again, "🏛️ SEC filings (info only): nothing new from the 3 companies watched.")

    def test_filings_count_as_posted_only_when_discord_took_the_summary(self):
        for answer, remembered in ((False, 0), (True, 1), (None, 1)):
            marks = []
            cbot.run(lambda msg, a=answer: a, now=self.EVENING, state={},
                     outbox_path=os.path.join(self.tmp.name, "o.md"), wallets=self.wallets,
                     daily_all=lambda notify: None, chart=lambda: None,
                     filings=lambda now: ("🏛️ SEC filings (info only): x", lambda: marks.append(1)))
            self.assertEqual(len(marks), remembered, answer)

    def test_the_crypto_discord_sender_says_if_it_worked(self):
        from unittest import mock
        from crypto import clients
        with mock.patch.dict(os.environ, {"DISCORD_WEBHOOK_URL": ""}), contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(clients.notify("hi"))                        # no webhook: nothing was posted
        for code, ok in ((204, True), (500, False)):
            r = mock.Mock(status_code=code, ok=code < 400, text="")
            with mock.patch.dict(os.environ, {"DISCORD_WEBHOOK_URL": "https://discord.test/x"}), \
                    mock.patch.object(clients.requests, "post", return_value=r), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertIs(clients.notify("hi"), ok)


if __name__ == "__main__":
    unittest.main()
