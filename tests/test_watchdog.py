import datetime as dt
import importlib.util
import os
import unittest

spec = importlib.util.spec_from_file_location("watchdog", os.path.join(os.path.dirname(__file__), "..", "scripts", "watchdog.py"))
wd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wd)

UTC = dt.timezone.utc
FRI_NOON_CT = dt.datetime(2026, 12, 4, 18, 0, tzinfo=UTC)      # Fri 12:00 PM Central
SAT_NIGHT_CT = dt.datetime(2026, 12, 6, 5, 30, tzinfo=UTC)     # Sat 11:30 PM Central (after the daily check hour)


def bot(now, quiet_min=10, started_min=12, running=True, fails=0):
    return {"last": now - dt.timedelta(minutes=quiet_min), "started": now - dt.timedelta(minutes=started_min),
            "running": running, "fails": fails}


class Problems(unittest.TestCase):
    def info(self, now, **bots):
        b = {"crypto": bot(now)}
        b.update(bots)
        return {"public": True, "bots": b, "stock": ["rules-bot 2026-12-08", "pre-market 2026-12-04"]}

    def test_all_good(self):
        self.assertEqual(wd.find_problems(FRI_NOON_CT, self.info(FRI_NOON_CT)), ({}, []))

    def test_stalled_bot_is_flagged_and_restarted(self):
        now = SAT_NIGHT_CT
        probs, restart = wd.find_problems(now, self.info(now, crypto=bot(now, quiet_min=200, started_min=190, running=False)))
        self.assertIn("crypto-stale", probs)
        self.assertEqual(restart, ["crypto"])

    def test_recent_start_is_not_stale(self):
        now = SAT_NIGHT_CT
        probs, _ = wd.find_problems(now, self.info(now, crypto=bot(now, quiet_min=55, started_min=20)))
        self.assertEqual(probs, {})

    def test_failing_runs(self):
        probs, _ = wd.find_problems(SAT_NIGHT_CT, self.info(SAT_NIGHT_CT, crypto=bot(SAT_NIGHT_CT, fails=2)))
        self.assertIn("crypto-failing", probs)

    def test_private_repo_no_restart(self):
        now = SAT_NIGHT_CT
        i = self.info(now, crypto=bot(now, quiet_min=90, started_min=90, running=False))
        i["public"] = False
        probs, restart = wd.find_problems(now, i)
        self.assertIn("private", probs)
        self.assertEqual(restart, [])

    def test_stock_routine_missing_only_on_market_days(self):
        late = dt.datetime(2026, 12, 10, 5, 0, tzinfo=UTC)      # Wed Dec 9, 11 PM CT: rules bot due 10:30
        early = dt.datetime(2026, 12, 10, 3, 0, tzinfo=UTC)     # 9 PM CT: not due yet (GitHub often runs it late)
        self.assertIn("stock-rules-bot", wd.find_problems(late, self.info(late))[0])
        ok = self.info(late); ok["stock"] = ["rules-bot 2026-12-09"]
        self.assertNotIn("stock-rules-bot", wd.find_problems(late, ok)[0])
        self.assertNotIn("stock-rules-bot", wd.find_problems(early, self.info(early))[0])
        self.assertFalse([k for k in wd.find_problems(SAT_NIGHT_CT, self.info(SAT_NIGHT_CT))[0] if k.startswith("stock")])
        xmas = dt.datetime(2026, 12, 25, 23, 0, tzinfo=UTC)
        self.assertFalse(wd.market_day(xmas.astimezone(wd.CT).date()))


class Messages(unittest.TestCase):
    def test_alert_once_remind_then_clear(self):
        t = SAT_NIGHT_CT - dt.timedelta(hours=6, minutes=30)     # 5 PM CT, before the daily check
        msgs, st = wd.plan_messages(t, {"crypto-stale": "x"}, {"daily": "2026-12-04"}, "s")
        self.assertEqual(len(msgs), 1)
        msgs, st = wd.plan_messages(t + dt.timedelta(minutes=30), {"crypto-stale": "x"}, st, "s")
        self.assertEqual(msgs, [])
        msgs, st = wd.plan_messages(t + dt.timedelta(hours=6, minutes=1), {"crypto-stale": "x"}, st, "s")
        self.assertTrue(msgs[0].startswith("⏰"))
        self.assertTrue(any("✅ Watchdog daily" not in m for m in msgs))

    def test_fixed_and_daily_once(self):
        msgs, st = wd.plan_messages(SAT_NIGHT_CT, {}, {"open": {"crypto-stale": {"since": "2026-12-06T01:00+00:00", "alerted": "2026-12-06T01:00+00:00"}}}, "status")
        self.assertTrue(any(m.startswith("✅ Watchdog: fixed") for m in msgs))
        self.assertTrue(any("both bots are running" in m for m in msgs))
        msgs, st = wd.plan_messages(SAT_NIGHT_CT + dt.timedelta(minutes=30), {}, st, "status")
        self.assertEqual(msgs, [])



WED_9_45PM = dt.datetime(2026, 12, 10, 3, 45, tzinfo=UTC)       # Wed Dec 9, 9:45 PM Central
THU_1AM = dt.datetime(2026, 12, 10, 7, 0, tzinfo=UTC)           # Thu Dec 10, 1 AM Central


class StockNight(unittest.TestCase):
    """Added 2026-12-11: the missed-run alarm survives midnight, a dropped run is started, a failed run alerts."""
    def info(self, stock=("rules-bot 2026-12-08",), **kw):
        return dict({"public": True, "bots": {}, "stock": list(stock), "stock_running": False, "stock_failed": False}, **kw)

    def test_missed_night_stays_open_after_midnight_until_the_bot_runs_again(self):
        probs, _ = wd.find_problems(THU_1AM, self.info())
        self.assertIn("Wed Dec 09", probs["stock-rules-bot"])
        probs, _ = wd.find_problems(THU_1AM, self.info(stock=["rules-bot 2026-12-09"]))
        self.assertEqual(probs, {})
        later = dt.datetime(2026, 12, 11, 2, 0, tzinfo=UTC)       # Thu 8 PM: Thursday's run came, Wednesday's never did
        self.assertNotIn("stock-rules-bot", wd.find_problems(later, self.info(stock=["rules-bot 2026-12-10"]))[0])

    def test_dropped_run_is_started_once_that_night_or_before_the_next_open(self):
        self.assertEqual(wd.find_problems(WED_9_45PM, self.info())[1], ["stock:2026-12-09"])
        self.assertEqual(wd.find_problems(THU_1AM, self.info())[1], ["stock:2026-12-09"])
        for now, info in ((WED_9_45PM - dt.timedelta(minutes=30), self.info()),            # 9:15 PM: GitHub is often late
                          (WED_9_45PM, self.info(stock_running=True)),
                          (WED_9_45PM, self.info(stock_restarted="2026-12-09")),          # once a night
                          (WED_9_45PM, self.info(stock=["rules-bot 2026-12-09"])),
                          (WED_9_45PM, self.info(public=False)),
                          (dt.datetime(2026, 12, 10, 15, 0, tzinfo=UTC), self.info()),    # Thu 9 AM: the market is open
                          (dt.datetime(2026, 12, 26, 3, 45, tzinfo=UTC), self.info())):  # Christmas night: no run due
            self.assertEqual(wd.find_problems(now, info)[1], [], (now, info))

    def test_failed_stock_run_alerts(self):
        probs, _ = wd.find_problems(WED_9_45PM, self.info(stock_failed=True))
        self.assertIn("stock-failed", probs)

    def test_daily_check_comes_on_the_next_run_when_github_skipped_the_late_one(self):
        seen = []
        line = lambda day: seen.append(day) or f"status {day}"   # noqa: E731
        msgs, st = wd.plan_messages(THU_1AM, {}, {"daily": "2026-12-08"}, line)
        self.assertEqual(len(msgs), 1)
        self.assertIn("Watchdog daily check (Wed Dec 09)", msgs[0])
        self.assertEqual(seen, [dt.date(2026, 12, 9)])
        self.assertEqual(wd.plan_messages(THU_1AM + dt.timedelta(minutes=40), {}, st, line)[0], [])
        msgs, _ = wd.plan_messages(dt.datetime(2026, 12, 11, 5, 5, tzinfo=UTC), {}, st, line)   # Thu 11:05 PM
        self.assertIn("(Thu Dec 10)", msgs[0])

    def test_status_line_reports_that_night(self):
        night = dt.date(2026, 12, 9)
        ran = self.info(stock=["rules-bot 2026-12-09"])
        self.assertIn("Stock bot: ran on Wed Dec 09", wd.status_line(THU_1AM, ran, night))
        ran["stock_restarted"] = "2026-12-09"
        self.assertIn("(the watchdog had to start it)", wd.status_line(THU_1AM, ran, night))
        self.assertIn("Stock bot: no run logged on Wed Dec 09", wd.status_line(THU_1AM, self.info(), night))


if __name__ == "__main__":
    unittest.main()
