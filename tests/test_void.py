"""Tests for the 24/7 VOID bot (void/). Fake clients and a fake clock: no network, runs instantly.

    python -m unittest tests.test_void
"""
import copy
import datetime as dt
import os
import tempfile
import unittest

from void import bot, config, engine

MINT = "So1aNaCoin1111111111111111111111111111111111"[:44]
MINT2 = "AnotherCoin22222222222222222222222222222222"[:43]
T0 = dt.datetime(2026, 12, 4, 18, 0, 5, tzinfo=dt.timezone.utc)
HOUR_MS = 3600 * 1000


def pair(mint=MINT, price=1.0, m5=10.0, liq=250_000, mcap=500_000, buys=60, sells=30, age_h=5, now=T0):
    return {"baseToken": {"address": mint, "symbol": mint[:4]}, "priceUsd": str(price),
            "priceChange": {"m5": m5, "h1": 20, "h24": 50}, "liquidity": {"usd": liq}, "marketCap": mcap,
            "txns": {"h1": {"buys": buys, "sells": sells}},
            "pairCreatedAt": now.timestamp() * 1000 - age_h * HOUR_MS, "url": "https://dexscreener.com/x"}


GOOD = {"risks": [], "lpLockedPct": 100}


class FakeClients:
    def __init__(self):
        self.p = {MINT: pair()}
        self.rug = {MINT: copy.deepcopy(GOOD)}
        self.sent = []
        self.fail_prices = False

    def discover(self):
        return list(self.p)

    def pairs(self, mints):
        if self.fail_prices:
            return None
        return [copy.deepcopy(self.p[m]) for m in mints if m in self.p]

    def rugcheck(self, mint):
        return copy.deepcopy(self.rug.get(mint))

    def send(self, text):
        self.sent.append(text)


class Clock:
    def __init__(self, t=T0):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, sec):
        self.t += dt.timedelta(seconds=sec)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "state.json")
        self.c = FakeClients()
        self.s = engine.new_state()
        self.clock = Clock()

    def tearDown(self):
        self.tmp.cleanup()

    def runner(self):
        return bot.Runner(self.c, self.s, clock=self.clock, sleep=self.clock.sleep, state_path=self.path)

    def run_for(self, minutes, r=None):
        r = r or self.runner()
        r.run(self.clock.t + dt.timedelta(minutes=minutes))
        return r

    def set_price(self, price, mint=MINT, **kw):
        self.c.p[mint] = pair(mint, price=price, now=self.clock.t, **kw)


class BuyingTests(Base):
    def test_buys_a_safe_rising_coin(self):
        self.run_for(1)
        self.assertIn(MINT, self.s["pos"])
        self.assertAlmostEqual(self.s["cash"], 950.0)
        self.assertTrue(any("VOID bot: Bought $50.00" in m for m in self.c.sent))

    def test_no_buy_without_a_rugcheck_answer(self):
        self.c.rug = {}
        self.run_for(1)
        self.assertEqual(self.s["pos"], {})

    def test_no_buy_when_mint_authority_is_on(self):
        self.c.rug[MINT] = {"risks": [{"name": "Mint Authority still enabled", "level": "danger"}]}
        self.run_for(1)
        self.assertEqual(self.s["pos"], {})

    def test_entry_rules(self):
        for kw in ({"m5": 3}, {"m5": 40}, {"liq": 10_000}, {"age_h": 0.5}, {"buys": 10, "sells": 30}):
            with self.subTest(kw=kw):
                self.setUp()
                self.c.p[MINT] = pair(**kw)
                self.run_for(1)
                self.assertEqual(self.s["pos"], {}, kw)

    def test_max_positions_and_size(self):
        mints = [f"Coin{i}" + "x" * 36 for i in range(6)]
        self.c.p = {m: pair(m) for m in mints}
        self.c.rug = {m: copy.deepcopy(GOOD) for m in mints}
        self.run_for(1)
        self.assertEqual(len(self.s["pos"]), config.RULES["maxPos"])
        self.assertAlmostEqual(self.s["cash"], 1000 - 4 * 50)

    def test_cooldown_after_selling(self):
        self.run_for(1)
        self.set_price(0.5)                 # stop loss
        self.run_for(1)
        self.assertNotIn(MINT, self.s["pos"])
        self.set_price(0.5)
        self.run_for(30)                    # still inside the 60-minute cooldown
        self.assertNotIn(MINT, self.s["pos"])


class SellingTests(Base):
    def setUp(self):
        super().setUp()
        self.run_for(1)
        self.assertIn(MINT, self.s["pos"])

    def last_sell(self):
        return next(x for x in self.s["log"] if x["side"] == "SELL")

    def test_stop_loss(self):
        self.set_price(0.7)
        self.run_for(1)
        self.assertEqual(self.last_sell()["why"], "Stop loss")
        self.assertLess(self.last_sell()["pnl"], 0)

    def test_take_profit(self):
        self.set_price(1.6)
        self.run_for(1)
        self.assertEqual(self.last_sell()["why"], "Take profit")
        self.assertGreater(self.last_sell()["pnl"], 0)
        self.assertTrue(any(m.startswith("✅") for m in self.c.sent))

    def test_max_hold(self):
        self.set_price(1.02, m5=0)         # flat, no new buy signal
        self.run_for(125)
        self.assertEqual(self.last_sell()["why"], "Max hold")

    def test_turned_unsafe(self):
        self.c.rug[MINT] = {"risks": [{"name": "Freeze Authority still enabled", "level": "danger"}]}
        self.s["rug"][MINT]["at"] -= 31 * 60 * 1000           # make the 30-minute re-check due
        self.run_for(1)
        self.assertEqual(self.last_sell()["why"], "Turned unsafe")

    def test_never_sells_on_an_old_price(self):
        self.c.fail_prices = True
        r = self.run_for(10)
        self.assertIn(MINT, self.s["pos"])
        self.assertTrue(any("can't load prices" in m for m in self.c.sent))
        self.c.fail_prices = False
        self.set_price(1.0, m5=0)
        self.run_for(1, r)
        self.assertTrue(any("back online" in m for m in self.c.sent))

    def test_warns_when_a_held_coin_has_no_price(self):
        del self.c.p[MINT]
        self.c.p[MINT2] = pair(MINT2, m5=0)                   # other prices still load
        self.run_for(10)
        self.assertTrue(any("No fresh price" in m for m in self.c.sent))
        self.assertIn(MINT, self.s["pos"])


class SkipReasonTests(Base):
    def test_counts_why_coins_were_skipped(self):
        self.c.p[MINT] = pair(m5=2)
        r = self.run_for(1)
        self.assertEqual(self.s["pos"], {})
        self.assertGreater(r.skips.get("5m rise too small", 0), 0)


class ScoreTests(Base):
    def test_score_matches_the_app(self):
        now = T0.timestamp() * 1000
        c = {}
        engine.ingest(c, MINT, pair(liq=100_000, mcap=500_000, buys=60, sells=30, age_h=5), now)
        engine.score_coin(c[MINT], {MINT: GOOD}, now)
        # 50 +10 (liq 50k+) -0 (age 5h: between 3h and 24h) +5 (buys>sells) +10 (no danger risks) = 75
        self.assertEqual(c[MINT]["score"], 75)
        self.assertEqual(c[MINT]["tag"], "low")
        engine.score_coin(c[MINT], {}, now)                    # unknown RugCheck: -10 and no +10
        self.assertEqual(c[MINT]["score"], 55)
        self.assertFalse(c[MINT]["k"]["known"])


class LearningTests(Base):
    def fake_trades(self, n, m5_low_bad=True):
        for i in range(n):
            m5 = 6.5 if i % 2 else 9
            pnl = -10 if (m5 < 7 and m5_low_bad) else 5
            self.s["log"].insert(0, {"t": T0.timestamp() * 1000 - (n - i) * 60000, "side": "SELL", "bot": True,
                                     "pnl": pnl, "cost": 50, "f": {"score": 80, "liq": 100000, "age": 300, "m5": m5}})

    def test_raises_the_rule_that_lost_money(self):
        self.fake_trades(20)
        engine.learn(self.s, {}, T0.timestamp() * 1000, lambda k, t: self.c.sent.append(t))
        self.assertEqual(self.s["rules"]["minM5"], 7)
        self.assertTrue(any("Raised Min 5m change" in m for m in self.c.sent))

    def test_no_change_when_nothing_clearly_helps(self):
        self.fake_trades(20, m5_low_bad=False)
        engine.learn(self.s, {}, T0.timestamp() * 1000, lambda k, t: self.c.sent.append(t))
        self.assertEqual(self.s["rules"], config.RULES)
        self.assertTrue(any("nothing changed" in m for m in self.c.sent))


class LoopTests(Base):
    def test_stops_before_the_next_run(self):
        until = self.clock.t + dt.timedelta(minutes=5)
        r = self.runner()
        r.run(until)
        self.assertLessEqual(self.clock.t, until)
        self.assertGreaterEqual(r.counts["ticks"], 15)
        self.assertTrue(os.path.exists(self.path))

    def test_run_window(self):
        t = lambda h, m, s=0: dt.datetime(2026, 12, 4, h, m, s, tzinfo=dt.timezone.utc)
        self.assertEqual(bot.run_until(t(18, 0, 10)), t(18, 25, 10))      # 25 minutes per run
        self.assertEqual(bot.run_until(t(18, 47)), t(19, 12))

    def test_daily_summary_once_after_8pm_central(self):
        self.clock.t = dt.datetime(2026, 12, 5, 2, 30, tzinfo=dt.timezone.utc)    # 8:30 PM Central
        self.c.p[MINT] = pair(now=self.clock.t)
        self.run_for(3)
        self.run_for(3)
        self.assertEqual(sum("VOID daily summary" in m for m in self.c.sent), 1)

    def test_state_round_trip(self):
        self.run_for(1)
        bot.save_state(self.s, self.path)
        again = bot.load_state(self.path)
        self.assertEqual(again["pos"].keys(), self.s["pos"].keys())
        self.assertEqual(again["cash"], self.s["cash"])

    def test_paper_only(self):
        import importlib
        os.environ["VOID_MODE"] = "live"
        try:
            importlib.reload(config)
            with self.assertRaises(SystemExit):
                bot.main()
        finally:
            os.environ.pop("VOID_MODE")
            importlib.reload(config)


class ReviewHookTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.c = FakeClients()
        self.s = engine.new_state()

    def test_outbox_sent_once_then_deleted(self):
        p = os.path.join(self.d, "outbox.md")
        with open(p, "w") as f:
            f.write("📘 VOID weekly review\n" + "x" * 2500)
        self.assertFalse(bot.send_outbox(self.c, p, can_send=False))     # no webhook: keep it for later
        self.assertTrue(os.path.exists(p))
        self.assertTrue(bot.send_outbox(self.c, p))
        self.assertEqual(len(self.c.sent), 2)                             # split under Discord's limit
        self.assertTrue(all(len(m) <= 1900 for m in self.c.sent))
        self.assertFalse(os.path.exists(p))
        self.assertFalse(bot.send_outbox(self.c, p))

    def test_rule_change_applied_once(self):
        import json
        p = os.path.join(self.d, "rule_changes.json")
        with open(p, "w") as f:
            json.dump({"id": "2026-12-11-void-1", "rules": {"minM5": 4, "bogus": 9, "sl": "x"}}, f)
        sent = []
        self.assertTrue(bot.apply_rule_changes(self.s, lambda k, t: sent.append(t), p))
        self.assertEqual(self.s["rules"]["minM5"], 4)
        self.assertEqual(self.s["rules"]["sl"], config.RULES["sl"])
        self.assertNotIn("bogus", self.s["rules"])
        self.s["rules"]["minM5"] = 5                                      # learning moves it later
        self.assertFalse(bot.apply_rule_changes(self.s, lambda k, t: sent.append(t), p))
        self.assertEqual(self.s["rules"]["minM5"], 5)
        self.assertEqual(len(sent), 1)

    def test_no_rule_change_file(self):
        self.assertFalse(bot.apply_rule_changes(self.s, print, os.path.join(self.d, "missing.json")))


if __name__ == "__main__":
    unittest.main()
