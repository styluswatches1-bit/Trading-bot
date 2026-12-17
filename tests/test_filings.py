"""Offline tests for the SEC filings module (filings/) and the SpaceX watcher (spacex/). No network: SEC answers come
from real submissions files saved on 2026-12-16 (tests/data/sec/, trimmed to their recent filings), Alpaca and
Discord are faked. Only needs requests, like the watcher's GitHub job, which runs these before it posts.
The filings blocks inside the stock and crypto bots are tested in tests/test_filings_bots.py.

Run:  python -m unittest tests.test_filings -v
"""
import contextlib
import datetime as dt
import io
import json
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import filings  # noqa: E402
from spacex import watch  # noqa: E402

DATA = ROOT / "tests" / "data" / "sec"
NOW = dt.datetime(2026, 12, 17, 2, 0, tzinfo=dt.timezone.utc)          # Wed Dec 16, 9 PM Eastern
UA = "WB Capital Trading-bot wyattboening@gmail.com"


class Resp:
    def __init__(self, code=200, data=None, text=""):
        self.status_code, self._data, self.text = code, data, text

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data


class FakeSec:
    """SEC stand-in: serves the saved submissions files (404 for others) and records each request with its headers
    and the (fake) time it started. `answers` maps a piece of a URL to a Resp, an exception or a list of them."""

    def __init__(self, answers=None, cost=0.02):
        self.t, self.cost, self.calls = 0.0, cost, []
        self.answers = dict(answers or {})

    def clock(self):
        return self.t

    def sleep(self, s):
        self.t += s

    def get(self, url, headers, timeout):
        self.calls.append((url, dict(headers), self.t))
        self.t += self.cost
        for k, v in self.answers.items():
            if k in url:
                if isinstance(v, list):
                    v = v.pop(0) if len(v) > 1 else v[0]
                if isinstance(v, Exception):
                    raise v
                return v
        p = DATA / url.rsplit("/", 1)[-1]
        if p.exists():
            return Resp(200, json.loads(p.read_text()))
        return Resp(404, None, "Not Found")

    def sec(self, **kw):
        return filings.Sec(get=self.get, sleep=self.sleep, clock=self.clock, **kw)


def submissions(rows):
    """A submissions JSON in SEC's layout from (accession, filing day, form, items) rows."""
    keys = ("accessionNumber", "filingDate", "reportDate", "acceptanceDateTime", "form", "items", "primaryDocument")
    rec = {k: [] for k in keys}
    for acc, day, form, items in rows:
        for k, v in zip(keys, (acc, day, "", day + "T21:00:00.000Z", form, items, "doc.htm")):
            rec[k].append(v)
    return {"cik": "999", "filings": {"recent": rec, "files": []}}


class FilingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())

    # ---- SEC's fair-access rules ----
    def test_user_agent_and_under_10_requests_a_second(self):
        fake = FakeSec()
        watchlist = {"AAPL": 320193, "MSTR": 1050446, "GLD": 1222333, "COIN": 1679788, "HOOD": 1783879}
        new, problems = filings.check(watchlist, (), filings.FORMS, NOW, fake.sec())
        self.assertEqual(problems, [])
        self.assertEqual(len(fake.calls), 5)
        for url, headers, _ in fake.calls:
            self.assertEqual(headers["User-Agent"], UA)
            self.assertRegex(url, r"^https://data\.sec\.gov/submissions/CIK\d{10}\.json$")
        starts = [t for _, _, t in fake.calls]
        self.assertTrue(all(b - a >= 0.1 for a, b in zip(starts, starts[1:])), starts)   # under 10 a second
        self.assertEqual(filings.UA, UA)

    def test_busy_sec_is_tried_once_more(self):
        fake = FakeSec({"CIK0001050446": [Resp(503), Resp(200, json.loads((DATA / "CIK0001050446.json").read_text()))]})
        new, problems = filings.check({"MSTR": 1050446}, (), filings.FORMS, NOW, fake.sec())
        self.assertEqual(problems, [])
        self.assertEqual(len(fake.calls), 2)
        self.assertGreaterEqual(fake.calls[1][2] - fake.calls[0][2], 2)               # waited 2 s first
        self.assertEqual(len(new), 2)

    def test_time_budget_leaves_the_rest_for_next_run(self):
        fake = FakeSec(cost=25)                                                       # each request takes 25 s
        watchlist = {"AAPL": 320193, "MSTR": 1050446, "GLD": 1222333, "COIN": 1679788, "HOOD": 1783879}
        new, problems = filings.check(watchlist, (), filings.FORMS, NOW, fake.sec(budget=60))
        self.assertEqual(len(fake.calls), 3)
        self.assertEqual(problems, [("COIN", "not checked, out of time"), ("HOOD", "not checked, out of time")])
        text = filings.block(new, problems, len(watchlist))
        self.assertIn("COIN, HOOD (not checked, out of time). The next run catches up.", text)

    # ---- what counts as a new filing ----
    def test_mstr_8ks_with_labels_links_and_the_bitcoin_hint(self):
        new, _ = filings.check({"MSTR": 1050446}, (), filings.FORMS, NOW, FakeSec().sec())
        self.assertEqual([f["form"] for f in new], ["8-K", "8-K"])                   # no Form 4 / 144 in bot blocks
        self.assertEqual([f["day"] for f in new], ["2026-12-16", "2026-12-14"])     # newest first
        self.assertEqual(filings.label(new[0]), "Other events (often Strategy's bitcoin buys)")
        self.assertEqual(filings.label(new[1]), "Other events + Reg FD disclosure (often Strategy's bitcoin buys)")
        self.assertEqual(new[0]["url"], "https://www.sec.gov/Archives/edgar/data/1050446/000119312526498519/"
                                        "0001193125-26-498519-index.htm")
        self.assertEqual(filings.line(new[0]),
                         "MSTR 8-K: Other events (often Strategy's bitcoin buys), filed Dec 16 "
                         "<https://www.sec.gov/Archives/edgar/data/1050446/000119312526498519/0001193125-26-498519-index.htm>")

    def test_only_the_last_7_days_count_and_10k_label(self):
        new, _ = filings.check({"AAPL": 320193}, (), filings.FORMS, NOW, FakeSec().sec())
        self.assertEqual(new, [])                                    # Apple's last 8-K was Nov 9: too old on Dec 16
        early = dt.datetime(2026, 11, 9, 23, 0, tzinfo=dt.timezone.utc)          # Nov 9, 6 PM Eastern
        new, _ = filings.check({"AAPL": 320193}, (), filings.FORMS, early, FakeSec().sec())
        self.assertEqual([(f["form"], f["day"]) for f in new],
                         [("8-K", "2026-11-09"), ("10-K", "2026-11-03"), ("8-K", "2026-11-02")])
        self.assertEqual(filings.label(new[0]), "Other events")
        self.assertTrue(filings.label(new[1]).startswith("Annual report for the year ended "), filings.label(new[1]))
        self.assertEqual(filings.label(new[2]), "Earnings results")

    def test_8k_labels_from_the_brain3d_dashboard(self):
        self.assertEqual(filings.label_8k("2.02,9.01"), "Earnings results")
        self.assertEqual(filings.label_8k("7.01,8.01"), "Other events + Reg FD disclosure")
        self.assertEqual(filings.label_8k("1.01,2.03,9.01"), "Material agreement + New debt obligation")
        self.assertEqual(filings.label_8k("5.02"), "Leadership change")
        self.assertEqual(filings.label_8k("9.01"), "Exhibits")
        self.assertEqual(filings.label_8k(""), "Current report")
        self.assertEqual(filings.label_8k("6.05"), "Item 6.05")
        self.assertEqual(filings.label_8k("1.01,1.02,2.01,5.02"),
                         "Acquisition or sale + Material agreement + Agreement ended + 1 more")
        # the same tables as crawler/brain_update.py in Wyatt's Brain 3D dashboard
        self.assertEqual(sorted(filings.LABELS), sorted(filings.PRIORITY))
        self.assertEqual(len(filings.LABELS), 27)
        self.assertEqual(filings.PRIORITY[:6], ['1.03', '4.02', '1.05', '5.01', '2.01', '2.02'])

    def test_forms_and_amendments(self):
        w = filings.wanted
        self.assertTrue(w("8-K/A", filings.FORMS))
        self.assertTrue(w("10-Q", filings.FORMS))
        self.assertFalse(w("4", filings.FORMS))
        self.assertFalse(w("", filings.FORMS))
        for form in ("424B4", "424B5", "S-1/A", "S-3ASR", "SC 13G/A", "SCHEDULE 13D", "4/A", "144"):
            self.assertTrue(w(form, filings.SPACEX_FORMS), form)
        for form in ("S-8", "S-11", "D", "3", "FWP", "CORRESP", "DEF 14A"):
            self.assertFalse(w(form, filings.SPACEX_FORMS), form)

    def test_spacex_forms_labels_and_order(self):
        new, _ = filings.check(filings.SPACEX, (), filings.SPACEX_FORMS, NOW, FakeSec().sec(), max_age_days=100)
        forms = [f["form"] for f in new]
        self.assertNotIn("S-8", forms)                                # employee share plans aren't on the list
        self.assertEqual(len(new), 13)
        by = {f["acc"]: filings.label(f) for f in new}
        self.assertEqual(by["0001104659-26-136663"], "Insider bought or sold shares")
        self.assertEqual(by["0001213900-26-105393"], "Insider bought or sold shares (amended)")
        self.assertEqual(by["0001950047-26-009740"], "Insider plans to sell shares")
        self.assertEqual(by["0001213900-26-120715"], "A 5%+ owner reports a passive stake (amended)")
        self.assertEqual(by["0001628280-26-066880"], "Quarterly report for the quarter ended Sep 30, 2026")
        self.assertEqual(by["0001628280-26-077444"], "New debt obligation")
        text = filings.block(new, (), 1)
        lines = text.split("\n")[1:]
        firsts = [ln.split(":")[0] for ln in lines]
        self.assertEqual(firsts, ["SPCX 8-K", "SPCX 8-K", "SPCX SCHEDULE 13G/A", "SPCX SCHEDULE 13G/A", "SPCX 8-K",
                                  "SPCX 8-K", "SPCX 10-Q", "SPCX 8-K",          # newest first, then the insider forms
                                  "SPCX Form 4", "SPCX Form 4/A", "SPCX Form 4", "SPCX Form 144", "SPCX Form 4"])
        insider = [i for i, f in enumerate(firsts) if f.startswith("SPCX Form")]
        self.assertTrue(insider and min(insider) == len(firsts) - len(insider))     # Form 4 / 144 listed last

    def test_long_lists_are_capped(self):
        rows = [(f"0000000999-26-{i:06d}", "2026-12-15", "8-K", "8.01") for i in range(30)]
        fake = FakeSec({"CIK0000000999": Resp(200, submissions(rows))})
        new, problems = filings.check({"XYZ": 999}, (), filings.FORMS, NOW, fake.sec())
        text = filings.block(new, problems, 1)
        lines = text.split("\n")
        self.assertEqual(lines[0], "🏛️ SEC filings (info only): 30 new filings (no trading rule reads these)")
        self.assertEqual(len(lines), 1 + filings.MAX_LINES + 1)
        self.assertTrue(lines[-1].startswith("+15 more: 8-K ×15 <https://www.sec.gov/cgi-bin/browse-edgar?"
                                             "action=getcompany&CIK=0000000999"), lines[-1])

    # ---- posted once ----
    def test_each_filing_is_posted_once(self):
        path = self.tmp / "seen.json"
        first = filings.report({"MSTR": 1050446}, path, now=NOW, sec=FakeSec().sec())
        self.assertTrue(first.startswith("🏛️ SEC filings (info only): 2 new filings (no trading rule reads these)\n"),
                        first)
        self.assertEqual(first.count("\nMSTR 8-K: "), 2)
        seen = json.loads(path.read_text())["seen"]
        self.assertEqual(seen, {"0001193125-26-498519": "2026-12-16", "0001193125-26-495265": "2026-12-14"})
        again = filings.report({"MSTR": 1050446}, path, now=NOW + dt.timedelta(hours=1), sec=FakeSec().sec())
        self.assertEqual(again, "🏛️ SEC filings (info only): nothing new from the 1 company watched.")
        later = filings.remember(filings.load(path), [], NOW + dt.timedelta(days=40))
        self.assertEqual(later["seen"], {})                                    # old records are dropped

    # ---- never raises ----
    def test_problems_become_notes_never_errors(self):
        import requests
        cases = [
            (requests.exceptions.ConnectionError("down"), "couldn't connect to SEC"),
            (requests.exceptions.ReadTimeout("slow"), "SEC timed out"),
            (Resp(403, None, "Your Request Originates from an Undeclared Automated Tool"),
             "SEC refused the request (403, undeclared automated tool)"),
            (Resp(200, ValueError("bad json")), "SEC sent something unreadable"),
            (Resp(200, {"filings": "oops"}), "AttributeError"),
            (Resp(500), "SEC answered 500"),
        ]
        for i, (answer, why) in enumerate(cases):
            fake = FakeSec({"submissions": answer})
            text = filings.report({"MSTR": 1050446}, self.tmp / f"s{i}.json", now=NOW, sec=fake.sec())
            self.assertEqual(text, f"🏛️ SEC filings (info only): couldn't check SEC this time: {why}. "
                                   "The next run catches up.")
        # one company failing doesn't stop the others
        fake = FakeSec({"CIK0000320193": Resp(500)})
        text = filings.report({"AAPL": 320193, "MSTR": 1050446}, self.tmp / "mix.json", now=NOW, sec=fake.sec())
        self.assertIn("MSTR 8-K", text)
        self.assertTrue(text.endswith("Couldn't check AAPL (SEC answered 500). The next run catches up."), text)
        # a broken record file or watch list: still a note, never an exception
        bad = self.tmp / "bad.json"
        bad.write_text("{not json")
        self.assertIn("MSTR 8-K", filings.report({"MSTR": 1050446}, bad, now=NOW, sec=FakeSec().sec()))
        self.assertEqual(filings.report(None, self.tmp / "x.json", now=NOW, sec=FakeSec().sec()),
                         "🏛️ SEC filings (info only): skipped this time (AttributeError).")
        blocked = self.tmp / "file"                     # the record can't be written: the block still shows
        blocked.write_text("")
        self.assertIn("MSTR 8-K", filings.report({"MSTR": 1050446}, blocked / "seen.json", now=NOW,
                                                 sec=FakeSec().sec()))

    def test_remembered_only_after_the_post(self):
        path = self.tmp / "seen.json"
        text, posted = filings.prepare({"MSTR": 1050446}, path, now=NOW, sec=FakeSec().sec())
        self.assertIn("MSTR 8-K", text)
        self.assertFalse(path.exists())                 # nothing remembered until Discord took the message
        again, _ = filings.prepare({"MSTR": 1050446}, path, now=NOW, sec=FakeSec().sec())
        self.assertEqual(again, text)                   # a refused post shows the same filings next time
        posted()
        self.assertEqual(sorted(json.loads(path.read_text())["seen"]),
                         ["0001193125-26-495265", "0001193125-26-498519"])
        later, _ = filings.prepare({"MSTR": 1050446}, path, now=NOW, sec=FakeSec().sec())
        self.assertEqual(later, "🏛️ SEC filings (info only): nothing new from the 1 company watched.")

    def test_a_stuck_sec_is_dropped_after_the_hard_limit(self):
        import time as _time

        def stuck(url, headers, timeout):
            _time.sleep(1.0)                            # SEC hangs (real seconds)
            return Resp(200, {"filings": {"recent": {}}})
        path = self.tmp / "seen.json"
        t0 = _time.monotonic()
        text, posted = filings.prepare({"MSTR": 1050446}, path, now=NOW, sec=filings.Sec(get=stuck), limit=0.2)
        self.assertLess(_time.monotonic() - t0, 0.9)
        self.assertEqual(text, "🏛️ SEC filings (info only): skipped this time (SEC was too slow). "
                               "The next run catches up.")
        posted()
        self.assertFalse(path.exists())                 # nothing saved from a dropped check

    # ---- watch lists, info only ----
    def test_watch_lists(self):
        self.assertEqual(len(filings.STOCK), 21)
        for t in ("AAPL", "GLD", "MSFT", "GOOGL", "NVDA", "AMZN", "MU", "META", "TSLA", "AMD", "AVGO",
                  "GE", "RTX", "CAT", "GEV", "UNP", "DE", "LMT", "ADP", "ETN", "BA"):
            self.assertIn(t, filings.STOCK)
        self.assertNotIn("SPCX", filings.STOCK)              # spacex/ posts SpaceX's filings to the same channel
        self.assertEqual(filings.CRYPTO, {"COIN": 1679788, "HOOD": 1783879, "MSTR": 1050446})
        self.assertEqual(filings.SPACEX, {"SPCX": 1181412})
        self.assertEqual(filings.STOCK["AAPL"], 320193)
        self.assertEqual(filings.STOCK["GLD"], 1222333)

    def test_no_trading_rule_reads_filings(self):
        pat = re.compile(r"^\s*(import filings|from filings)", re.M)
        for rel in ("rules/signals.py", "crypto/trend.py", "research/backtest_v9_rules_first.py"):
            self.assertIsNone(pat.search((ROOT / rel).read_text()), rel)
        for p in (ROOT / "research").glob("backtest_c*.py"):
            self.assertIsNone(pat.search(p.read_text()), p.name)


class FakeAlpaca:
    """Alpaca market-data stand-in: daily bars for SPCX, or an error code. Records every URL asked for."""

    def __init__(self, bars, code=200):
        self.bars, self.code, self.urls = bars, code, []

    def get(self, url, params=None, headers=None, timeout=None):
        self.urls.append((url, dict(params or {})))
        if self.code != 200:
            return Resp(self.code, None, "forbidden")
        return Resp(200, {"bars": {"SPCX": [{"t": f"{d}T05:00:00Z", "o": c, "h": c, "l": c, "c": c, "v": 1}
                                            for d, c in self.bars]}, "next_page_token": None})


KEYS = {"ALPACA_API_KEY": "k", "ALPACA_SECRET_KEY": "s"}
BARS = [("2026-12-14", 165.0), ("2026-12-15", 168.0), ("2026-12-16", 172.4)]
FORM4 = ("SPCX Form 4: Insider bought or sold shares, filed Dec 11 "
         "<https://www.sec.gov/Archives/edgar/data/1181412/000110465926136663/0001104659-26-136663-index.htm>")


class SpaceXTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.state = self.tmp / "state" / "state.json"
        self.posted = []

    def post(self, msg):
        self.posted.append(msg)
        return True

    def go(self, now=NOW, bars=BARS, code=200, sec=None, post=None, env=KEYS):
        alpaca = FakeAlpaca(bars, code)
        with contextlib.redirect_stdout(io.StringIO()):                # the watcher prints what it posts
            line, rc = watch.run(now=now, state_path=self.state, env=env, sec=sec or FakeSec().sec(), get=alpaca.get,
                                 post=post or self.post)
        return line, rc, alpaca

    def test_posts_close_change_and_new_filings_once(self):
        line, rc, alpaca = self.go()
        self.assertEqual(rc, 0)
        self.assertEqual(line, "posted to Discord: 1 new filing, the 2026-12-16 close")
        self.assertEqual(self.posted, ["🚀 SpaceX (SPCX) after the close · info only: no orders, no wallet\n"
                                       "Close Wed Dec 16: $172.40, +2.62% on the day\n"
                                       "🏛️ SEC filings (info only): 1 new filing (no trading rule reads these)\n"
                                       + FORM4])
        st = json.loads(self.state.read_text())
        self.assertEqual(st["last_close_day"], "2026-12-16")
        self.assertEqual(list(st["seen"]), ["0001104659-26-136663"])
        # the same evening again: nothing new, nothing posted
        line, rc, _ = self.go(now=NOW + dt.timedelta(hours=1))
        self.assertEqual((line, rc), ("nothing new: no new SEC filing and no new close", 0))
        self.assertEqual(len(self.posted), 1)
        # the next day: only the new close
        line, rc, _ = self.go(now=NOW + dt.timedelta(days=1), bars=BARS + [("2026-12-17", 170.0)])
        self.assertEqual(self.posted[-1].split("\n")[1:], ["Close Thu Dec 17: $170.00, -1.39% on the day",
                                                           "🏛️ SEC filings (info only): no new SpaceX filings since "
                                                           "the last post."])

    def test_discord_down_saves_nothing_so_the_next_run_posts_it(self):
        line, rc, _ = self.go(post=lambda msg: False)
        self.assertEqual(rc, 1)
        self.assertFalse(self.state.exists())
        line, rc, _ = self.go()
        self.assertEqual(rc, 0)
        self.assertIn(FORM4, self.posted[-1])
        self.assertIn("Close Wed Dec 16", self.posted[-1])

    def test_no_webhook_prints_only_and_saves_nothing(self):
        line, rc, _ = self.go(post=lambda msg: None)
        self.assertEqual((line, rc), ("no Discord webhook set: printed only, nothing saved", 0))
        self.assertFalse(self.state.exists())

    def test_market_hours_never_post_a_half_day_price(self):
        morning = dt.datetime(2026, 12, 17, 15, 30, tzinfo=dt.timezone.utc)      # 10:30 AM Eastern
        self.go(now=morning, bars=BARS + [("2026-12-17", 180.0)])
        self.assertIn("Close Wed Dec 16: $172.40", self.posted[-1])               # yesterday's close, not today's
        self.assertNotIn("180", self.posted[-1])
        after = dt.datetime(2026, 12, 17, 21, 30, tzinfo=dt.timezone.utc)        # 4:30 PM Eastern
        self.go(now=after, bars=BARS + [("2026-12-17", 181.0)])
        self.assertIn("Close Thu Dec 17: $181.00, +4.99% on the day", self.posted[-1])

    def test_price_or_sec_problems_dont_stop_the_rest(self):
        line, rc, alpaca = self.go(code=403)
        self.assertEqual(rc, 0)
        self.assertIn("Close: couldn't get SPCX prices from Alpaca (Alpaca answered 403)", self.posted[-1])
        self.assertIn(FORM4, self.posted[-1])
        self.assertEqual([p["feed"] for _, p in alpaca.urls], ["sip", "iex"])     # all exchanges, then IEX
        other = pathlib.Path(tempfile.mkdtemp()) / "s.json"
        with contextlib.redirect_stdout(io.StringIO()):
            line, rc = watch.run(now=NOW, state_path=other, env=KEYS, sec=FakeSec({"submissions": Resp(503)}).sec(),
                                 get=FakeAlpaca(BARS).get, post=self.post)
        self.assertIn("Close Wed Dec 16: $172.40", self.posted[-1])
        self.assertIn("couldn't check SEC this time: SEC answered 503", self.posted[-1])
        line, rc, _ = self.go(env={})
        self.assertIn("Close: no Alpaca keys set, so no price", self.posted[-1])

    def test_missing_prices_are_reported(self):
        line, rc, alpaca = self.go(bars=[])                     # Alpaca answers but sends no SPCX bars
        self.assertEqual([p["feed"] for _, p in alpaca.urls], ["sip", "iex"])
        self.assertIn("Close: couldn't get SPCX prices from Alpaca (Alpaca sent no SPCX prices)", self.posted[-1])
        self.assertIn(FORM4, self.posted[-1])

    def test_a_wave_of_filings_is_still_one_discord_message(self):
        rows = [(f"0001181412-26-{i:06d}", "2026-12-15", "4", "") for i in range(40)]
        rows += [(f"0001181412-26-{900 + i:06d}", "2026-12-14", "8-K", "8.01") for i in range(3)]
        fake = FakeSec({"CIK0001181412": Resp(200, submissions(rows))})
        line, rc, _ = self.go(sec=fake.sec())
        msg = self.posted[-1]
        self.assertLessEqual(len(msg), watch.ONE_POST)
        self.assertEqual(len(watch.pieces(msg)), 1)              # Discord takes all of it or none of it
        self.assertEqual(msg.count("SPCX 8-K: "), 3)            # the 8-Ks are listed before the Form 4s
        self.assertRegex(msg.split("\n")[-1], r"^\+\d+ more: Form 4 ×\d+ <https://www\.sec\.gov/cgi-bin/browse-edgar")
        self.assertEqual(len(json.loads(self.state.read_text())["seen"]), 43)   # every one counts as posted

    def test_quiet_day_posts_nothing(self):
        self.go()
        n = len(self.posted)
        line, rc, _ = self.go(now=NOW + dt.timedelta(days=1))          # a holiday: no new bar, no new filing
        self.assertEqual(len(self.posted), n)
        self.assertEqual(rc, 0)

    def test_no_orders_no_wallet(self):
        src = (ROOT / "spacex" / "watch.py").read_text()
        for bad in ("paper-api", "api.alpaca.markets/v2/orders", "/v2/orders", "/v2/positions", "/v2/account",
                    "submit_order", "PAPER_URL", "rules.broker"):
            self.assertNotIn(bad, src)
        _, _, alpaca = self.go()
        self.assertTrue(alpaca.urls and all(u.startswith("https://data.alpaca.markets/v2/stocks/bars")
                                            for u, _ in alpaca.urls))
        wf = (ROOT / ".github" / "workflows" / "spacex-watch.yml").read_text()
        self.assertIn('cron: "47 22 * * 1-5"', wf)                    # weekdays, after the close
        self.assertIn("secrets.STOCK_DISCORD_WEBHOOK_URL || secrets.DISCORD_WEBHOOK_URL", wf)
        self.assertIn("python -m spacex.watch", wf)
        self.assertIn("python -m unittest tests.test_filings", wf)

    def test_discord_parts_and_retry(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self._discord_parts_and_retry()
        self.assertNotIn("discord.test/hook", out.getvalue())          # the webhook address is never printed

    def _discord_parts_and_retry(self):
        self.assertIsNone(watch.discord("hi", url=""))
        calls = []

        def ok(url, json, timeout):
            calls.append(json["content"])
            return Resp(204)
        self.assertTrue(watch.discord("x\n" * 1500, url="https://discord.test/hook", http_post=ok))
        self.assertTrue(all(len(c) <= 2000 for c in calls) and len(calls) == 2)
        answers = [Resp(429, {"retry_after": 1}), Resp(204)]
        self.assertTrue(watch.discord("hi", url="https://discord.test/hook",
                                      http_post=lambda url, json, timeout: answers.pop(0), sleep=lambda s: None))
        self.assertFalse(watch.discord("hi", url="https://discord.test/hook",
                                       http_post=lambda url, json, timeout: Resp(500, None, "err")))


if __name__ == "__main__":
    unittest.main()
