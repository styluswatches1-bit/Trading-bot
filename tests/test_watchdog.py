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
        return {"public": True, "bots": b, "stock": ["pre-market 2026-12-04", "market-open 2026-12-04"]}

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
        msgs, st = wd.plan_messages(t, {"crypto-stale": "x"}, {}, "s")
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


if __name__ == "__main__":
    unittest.main()
