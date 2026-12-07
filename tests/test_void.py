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


def pair(mint=MINT, price=1.0, m5=-15.0, liq=250_000, mcap=500_000, buys=60, sells=30, age_h=5, now=T0):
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
        self.held_by_crypto = set()

    def crypto_held(self):
        return set(self.held_by_crypto)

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
        self.s["rules"]["bounce"] = 0       # most tests check other rules; KnifeTests checks the bounce rule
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
    def test_buys_a_safe_coin_on_a_dip(self):
        self.run_for(1)
        self.assertIn(MINT, self.s["pos"])
        self.assertAlmostEqual(self.s["cash"], 950.0)
        self.assertTrue(any("VOID bot: Bought $50.00" in m for m in self.c.sent))
        buy = next(x for x in self.s["log"] if x["side"] == "BUY")
        self.assertIn("Dip: 5m -15.0%", buy["why"])
        self.assertEqual(self.s["pos"][MINT]["rule"], config.STRATEGY)

    def test_skips_a_coin_the_crypto_bot_holds(self):
        self.c.held_by_crypto = {MINT}
        self.run_for(1)
        self.assertNotIn(MINT, self.s["pos"])

    def test_dip_window_edges(self):
        for m5, bought in ((-10, True), (-25, True), (-9.9, False), (-25.1, False)):
            with self.subTest(m5=m5):
                self.setUp()
                self.c.p[MINT] = pair(m5=m5)
                self.run_for(1)
                self.assertEqual(MINT in self.s["pos"], bought, m5)

    def test_buys_a_dip_even_with_more_sellers(self):
        # The "more buyers than sellers" rule is gone. A 2-day-old pair with more sellers still scores
        # 50 +15 (pool 200k+) +10 (over 24h old) +10 (no danger risks) = 85, so it is bought.
        self.c.p[MINT] = pair(buys=30, sells=40, age_h=48)
        self.run_for(1)
        self.assertIn(MINT, self.s["pos"])

    def test_no_buy_without_a_rugcheck_answer(self):
        self.c.rug = {}
        self.run_for(1)
        self.assertEqual(self.s["pos"], {})

    def test_no_buy_when_mint_authority_is_on(self):
        self.c.rug[MINT] = {"risks": [{"name": "Mint Authority still enabled", "level": "danger"}]}
        self.run_for(1)
        self.assertEqual(self.s["pos"], {})

    def test_entry_rules(self):
        # dip too small, dip too big, a rise (the old rule's buy), pool too small, pair too new, low score
        for kw in ({"m5": -3}, {"m5": -40}, {"m5": 10}, {"liq": 10_000}, {"age_h": 0.5},
                   {"buys": 10, "sells": 30}):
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


class CooldownAfterLongHoldTests(Base):
    def test_no_instant_rebuy_after_a_late_sell(self):
        # Bought at T0, still dipping 130 minutes later: sold at max hold, and must NOT be bought again
        # in the same check (the buy was over 60 minutes ago, but the sell was just now).
        self.run_for(1)
        self.assertIn(MINT, self.s["pos"])
        self.clock.t += dt.timedelta(minutes=130)
        self.set_price(0.9)                                  # -10%: no stop loss, still a dip signal
        self.run_for(1)
        self.assertNotIn(MINT, self.s["pos"])
        self.assertEqual(sum(x["side"] == "BUY" for x in self.s["log"]), 1)
        self.set_price(0.9)
        self.run_for(30)                                     # still inside 60 minutes of the sell
        self.assertNotIn(MINT, self.s["pos"])
        self.clock.t += dt.timedelta(minutes=31)
        self.set_price(0.9)
        self.run_for(1)                                      # cooldown over: may buy again
        self.assertIn(MINT, self.s["pos"])


class KnifeTests(Base):
    """dip-v2 falling-knife check: buy a dip only after it stops falling."""
    def setUp(self):
        super().setUp()
        self.s["rules"]["bounce"] = 1.5

    def test_no_buy_while_still_falling(self):
        r = self.runner()
        for px in (1.0, 0.97, 0.94, 0.91, 0.88):            # a new low on every check
            self.set_price(px)
            r.tick(-1e18)
            self.clock.sleep(15)
        self.assertNotIn(MINT, self.s["pos"])
        self.assertGreater(r.skips.get("still falling", 0), 0)

    def test_buys_once_it_bounces(self):
        r = self.runner()
        for px in (1.0, 0.95, 0.90, 0.91, 0.92):            # bottomed at 0.90, now +2.2%
            self.set_price(px)
            r.tick(-1e18)
            self.clock.sleep(15)
        self.assertIn(MINT, self.s["pos"])
        buy = next(x for x in self.s["log"] if x["side"] == "BUY")
        self.assertIn("bounced +2.2%", buy["why"])
        self.assertIn("Dip: 5m -15.0%", buy["why"])

    def test_needs_some_history_first(self):
        r = self.runner()
        r.tick(-1e18)
        self.assertNotIn(MINT, self.s["pos"])
        self.assertEqual(r.skips.get("waiting for price history"), 1)

    def test_a_drop_on_the_last_check_blocks(self):
        r = self.runner()
        for px in (0.90, 0.95, 0.96, 0.94):                 # still +4% off the low, but falling again
            self.set_price(px)
            r.tick(-1e18)
            self.clock.sleep(15)
        self.assertNotIn(MINT, self.s["pos"])

    def test_switch_from_dip_v1(self):
        self.s["strategy"] = "dip-v1"
        sent = []
        self.assertTrue(engine.switch_strategy(self.s, 1000, lambda k, t: sent.append(t)))
        self.assertEqual(self.s["rules"]["bounce"], 1.5)
        self.assertIn("no falling-knife check", sent[0])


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
        self.assertGreater(r.skips.get("5m dip too small", 0), 0)
        self.assertNotIn("sellers winning", r.skips)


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
    def fake_trades(self, n, low_score_bad=True):
        for i in range(n):
            score = 79 if i % 2 else 90
            pnl = -10 if (score < 83 and low_score_bad) else 5
            self.s["log"].insert(0, {"t": T0.timestamp() * 1000 - (n - i) * 60000, "side": "SELL", "bot": True,
                                     "pnl": pnl, "cost": 50, "f": {"score": score, "liq": 100000, "age": 300, "m5": -15}})

    def learn(self):
        engine.learn(self.s, {}, T0.timestamp() * 1000, lambda k, t: self.c.sent.append(t))

    def test_learning_is_on(self):
        self.assertTrue(config.LEARNING)
        self.assertTrue(engine.fix_state(engine.new_state())["learn"]["on"])

    def test_old_state_file_that_says_off_is_turned_on(self):
        s = engine.new_state()
        s["learn"]["on"] = False                           # the live state file said off before 2026-12-05
        self.assertTrue(engine.fix_state(s)["learn"]["on"])

    def test_learning_raises_a_rule_after_20_trades(self):
        self.s["learn"]["on"] = True
        self.fake_trades(20)
        self.learn()
        self.assertEqual(self.s["rules"]["minScore"], 83)
        self.assertTrue(any("Raised Min safety score" in m for m in self.c.sent))

    def test_switching_learning_off_still_stops_it(self):
        old = config.LEARNING
        config.LEARNING = False
        try:
            self.assertFalse(engine.fix_state(self.s)["learn"]["on"])
            self.fake_trades(20)
            self.learn()
            self.assertEqual(self.s["learn"]["hist"], [])
            self.assertEqual(self.c.sent, [])
        finally:
            config.LEARNING = old

    def test_learning_keeps_counting_after_the_log_is_full(self):
        self.s["learn"]["on"] = True
        self.fake_trades(20)                       # the log only holds the last 20 trades...
        self.s["learn"].update({"n": 220, "since": 200})    # ...but 220 have closed, last review at 200
        self.learn()
        self.assertEqual(self.s["learn"]["since"], 220)
        self.assertTrue(any("Review after 220 bot trades" in m for m in self.c.sent))

    def test_trade_counter_seeded_and_counts_sells(self):
        self.fake_trades(3)
        s = engine.fix_state(self.s)
        self.assertEqual(s["learn"]["n"], 3)
        s["pos"][MINT] = {"sym": "X", "tokens": 50.0, "cost": 50.0, "opened": 0, "bot": True, "f": {"score": 90}}
        engine.sell(s, {MINT: {"price": 1.0, "liq": 1e9}}, MINT, "test", T0.timestamp() * 1000)
        self.assertEqual(s["learn"]["n"], 4)


class StrategySwitchTests(Base):
    def old_state(self):
        s = engine.new_state()
        s.pop("strategy")
        s["rules"] = {"size": 50, "maxPos": 4, "minScore": 78, "minLiq": 30000, "minAge": 60, "minM5": 7,
                      "maxM5": 25, "tp": 40, "sl": 20, "maxHold": 120, "cool": 60}
        s["learn"]["on"] = True
        s["cash"] = 949.31
        s["pos"] = {MINT: {"sym": "OLD", "tokens": 10.0, "cost": 50.0, "opened": 0, "bot": True, "f": {}}}
        return s

    def test_old_state_moves_to_the_dip_rule_once(self):
        path = os.path.join(self.tmp.name, "old.json")
        bot.save_state(self.old_state(), path)
        s = bot.load_state(path)
        self.assertEqual(s["strategy"], "momentum")
        sent = []
        self.assertTrue(engine.switch_strategy(s, 1000, lambda k, t: sent.append(t)))
        self.assertEqual(s["rules"], config.RULES)
        self.assertNotIn("minM5", s["rules"])
        self.assertEqual(s["learn"]["on"], config.LEARNING)
        self.assertEqual(s["strategyStart"]["from"], "momentum")
        self.assertEqual(s["strategyStart"]["cash"], 949.31)
        self.assertIn(MINT, s["pos"])                       # open coins and cash are kept
        self.assertEqual(s["cash"], 949.31)
        self.assertEqual(len(sent), 1)
        self.assertIn("buy the dip", sent[0])
        self.assertFalse(engine.switch_strategy(s, 2000, lambda k, t: sent.append(t)))
        self.assertEqual(len(sent), 1)
        self.assertEqual([h["id"] for h in s["strategyHist"]], [config.STRATEGY])   # history kept

    def test_new_state_needs_no_switch(self):
        self.assertFalse(engine.switch_strategy(self.s, 1000, lambda k, t: None))

    def test_old_position_sells_as_momentum_trade(self):
        self.s["pos"][MINT] = {"sym": "OLD", "tokens": 50.0, "cost": 50.0, "opened": 0, "bot": True, "f": {}}
        self.s["cash"] = 950.0
        self.set_price(2.0)                                 # take profit
        self.run_for(1)
        sell = next(x for x in self.s["log"] if x["side"] == "SELL")
        self.assertEqual(sell["rule"], "momentum")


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
        daily = next(m for m in self.c.sent if "VOID daily summary" in m)
        self.assertIn("buy the dip", daily)
        self.assertIn("Learning on", daily)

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
            json.dump({"id": "2026-12-11-void-1", "rules": {"minDip": 12, "bogus": 9, "sl": "x"}}, f)
        sent = []
        self.assertTrue(bot.apply_rule_changes(self.s, lambda k, t: sent.append(t), p))
        self.assertEqual(self.s["rules"]["minDip"], 12)
        self.assertEqual(self.s["rules"]["sl"], config.RULES["sl"])
        self.assertNotIn("bogus", self.s["rules"])
        self.s["rules"]["minDip"] = 11                                    # changed again later
        self.assertFalse(bot.apply_rule_changes(self.s, lambda k, t: sent.append(t), p))
        self.assertEqual(self.s["rules"]["minDip"], 11)
        self.assertEqual(len(sent), 1)

    def test_rule_change_out_of_range_is_ignored(self):
        import json
        p = os.path.join(self.d, "rule_changes.json")
        with open(p, "w") as f:
            json.dump({"id": "x-1", "rules": {"sl": 0.5, "size": 1000, "maxPos": 2.5, "tp": 30}}, f)
        sent = []
        self.assertTrue(bot.apply_rule_changes(self.s, lambda k, t: sent.append(t), p))
        self.assertEqual(self.s["rules"]["tp"], 30)
        for k in ("sl", "size", "maxPos"):
            self.assertEqual(self.s["rules"][k], config.RULES[k])
        self.assertIn("out of range", sent[0])

    def test_no_rule_change_file(self):
        self.assertFalse(bot.apply_rule_changes(self.s, print, os.path.join(self.d, "missing.json")))


if __name__ == "__main__":
    unittest.main()
