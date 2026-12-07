#!/usr/bin/env python3
"""Offline tests for the crypto bot. No network: every outside service is faked.

Run:  python3 -m unittest discover -s tests -v
"""
import copy
import csv
import datetime as dt
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from crypto import bot, config, executor, learning, risk, rug_checker, signals  # noqa: E402

NOW = dt.datetime(2026, 12, 3, 18, 0, tzinfo=dt.timezone.utc)  # noon Central
MINT = "GoodCoin1111111111111111111111111111111111"
HOUR_MS = 3_600_000


def make_pair(mint=MINT, symbol="GOOD", liq=80_000, age_h=48, h1=12.0, m5=1.0, h24=40.0,
              buys=300, sells=150, vol_h1=50_000):
    return {"chainId": "solana", "url": f"https://dexscreener.com/solana/{mint}",
            "baseToken": {"address": mint, "symbol": symbol}, "priceUsd": "0.01",
            "liquidity": {"usd": liq}, "pairCreatedAt": NOW.timestamp() * 1000 - age_h * HOUR_MS,
            "priceChange": {"m5": m5, "h1": h1, "h24": h24}, "volume": {"h1": vol_h1},
            "txns": {"h1": {"buys": buys, "sells": sells}}}


def good_report():
    return {"rugged": False, "mintAuthority": None, "freezeAuthority": None,
            "token": {"mintAuthority": None, "freezeAuthority": None},
            "risks": [{"name": "Low amount of LP providers", "level": "warn"}],
            "markets": [{"pubkey": "POOL1", "liquidityA": "VAULT_A", "lp": {"lpLockedPct": 100}}],
            "topHolders": [{"address": "VAULT_A", "owner": "POOL1", "pct": 30.0}]
                          + [{"address": f"H{i}", "owner": f"O{i}", "pct": 2.0} for i in range(10)],
            "graphInsidersDetected": 0}


class FakeClients:
    """Default: one healthy coin that passes everything; sell quotes return 97% of the buy."""

    def __init__(self):
        self.pairs = {MINT: make_pair()}
        self.reports = {MINT: good_report()}
        self.goplus = {MINT: {"mintable": {"status": "0"}, "freezable": {"status": "0"}}}
        self.price_mult = {}        # mint -> value multiplier on sell quotes
        self.no_sell = set()
        self.no_buy = set()
        self.news = None
        self.messages = []

    def trending_tokens(self):
        return list(self.pairs)

    def pairs_for_tokens(self, mints):
        return [self.pairs[m] for m in mints if m in self.pairs]

    def rugcheck_report(self, mint):
        return copy.deepcopy(self.reports.get(mint))

    def goplus_solana(self, mint):
        return self.goplus.get(mint)

    def quote(self, input_mint, output_mint, amount_raw):
        if input_mint == config.USDC_MINT:          # buying: 1 USDC unit -> 1000 token units
            if output_mint in self.no_buy:
                return None
            return {"outAmount": str(amount_raw * 1000), "priceImpactPct": "0.001"}
        if input_mint in self.no_sell:
            return None
        mult = self.price_mult.get(input_mint, 1.0)
        return {"outAmount": str(int(amount_raw / 1000 * 0.97 * mult)), "priceImpactPct": "0.001"}

    def news_check(self, symbol, mint):
        return self.news

    def notify(self, message):
        self.messages.append(message)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.trades = os.path.join(self.tmp.name, "trades.csv")
        self.rejects = os.path.join(self.tmp.name, "rejects.csv")
        self.weekly = os.path.join(self.tmp.name, "weekly.md")
        self.outbox = os.path.join(self.tmp.name, "outbox.md")
        self.c = FakeClients()
        self.state = bot.new_state()

    def tearDown(self):
        self.tmp.cleanup()

    def run_bot(self, now=NOW):
        return bot.run(self.c, self.state, now, self.trades, self.rejects, self.weekly, self.outbox)

    def vet(self):
        return rug_checker.check(self.c, MINT, self.c.pairs[MINT], NOW.timestamp())


class RugCheckerTests(Base):
    def test_healthy_coin_passes(self):
        v = self.vet()
        self.assertTrue(v.ok, v.reasons)
        self.assertIsNotNone(v.buy_quote)

    def test_mint_authority_rejected(self):
        self.c.reports[MINT]["mintAuthority"] = "Creator111"
        self.assertIn("mint authority", " ".join(self.vet().reasons))

    def test_freeze_authority_rejected(self):
        self.c.reports[MINT]["token"]["freezeAuthority"] = "Creator111"
        self.assertIn("freeze authority", " ".join(self.vet().reasons))

    def test_rugged_rejected(self):
        self.c.reports[MINT]["rugged"] = True
        self.assertFalse(self.vet().ok)

    def test_danger_risk_rejected(self):
        self.c.reports[MINT]["risks"].append({"name": "Large Amount of LP Unlocked", "level": "danger"})
        self.assertIn("danger", " ".join(self.vet().reasons))

    def test_unlocked_liquidity_rejected(self):
        self.c.reports[MINT]["markets"][0]["lp"]["lpLockedPct"] = 10
        self.assertIn("not locked", " ".join(self.vet().reasons))

    def test_whale_wallet_rejected_but_pool_vault_ignored(self):
        self.assertTrue(self.vet().ok)  # pool vault holds 30% but is ignored
        self.c.reports[MINT]["topHolders"].append({"address": "WHALE", "owner": "W", "pct": 25.0})
        self.assertIn("one wallet holds 25.0%", " ".join(self.vet().reasons))

    def test_top10_concentration_rejected(self):
        self.c.reports[MINT]["topHolders"] = [{"address": f"H{i}", "pct": 5.0} for i in range(10)]
        self.assertIn("top 10 wallets hold 50.0%", " ".join(self.vet().reasons))

    def test_insiders_rejected(self):
        self.c.reports[MINT]["graphInsidersDetected"] = 12
        self.assertIn("insider", " ".join(self.vet().reasons))

    def test_no_rugcheck_report_means_no_buy(self):
        self.c.reports.pop(MINT)
        self.assertIn("unavailable", " ".join(self.vet().reasons))

    def test_goplus_second_opinion_rejects(self):
        self.c.goplus[MINT]["balance_mutable_authority"] = {"status": "1"}
        self.assertIn("change balances", " ".join(self.vet().reasons))

    def test_goplus_missing_is_not_fatal(self):
        self.c.goplus.pop(MINT)
        self.assertTrue(self.vet().ok)

    def test_honeypot_no_sell_route_rejected(self):
        self.c.no_sell.add(MINT)
        self.assertIn("HONEYPOT", " ".join(self.vet().reasons))

    def test_hidden_tax_rejected(self):
        self.c.price_mult[MINT] = 0.8  # buy-then-sell loses ~22%
        self.assertIn("buy-then-sell loses", " ".join(self.vet().reasons))

    def test_small_pool_and_new_pair_rejected_without_api_calls(self):
        self.c.pairs[MINT] = make_pair(liq=5_000, age_h=0.5)
        self.c.reports.pop(MINT)
        reasons = " ".join(self.vet().reasons)
        self.assertIn("pool too small", reasons)
        self.assertIn("too new", reasons)
        self.assertNotIn("RugCheck", reasons)

    def test_established_coin_skips_lp_lock_rule(self):
        self.c.pairs[MINT] = make_pair(liq=5_000_000, age_h=24 * 400)
        self.c.reports[MINT]["markets"][0]["lp"]["lpLockedPct"] = 0
        self.assertTrue(self.vet().ok)


class SignalTests(unittest.TestCase):
    def test_good_momentum(self):
        self.assertIsNotNone(signals.evaluate(make_pair())[0])

    def test_rejects(self):
        for kw, word in [({"h1": 150}, "pumped"), ({"h1": -5}, "not rising"), ({"m5": -10}, "dumping"),
                         ({"sells": 400}, "sellers"), ({"vol_h1": 100}, "volume")]:
            score, reasons = signals.evaluate(make_pair(**kw))
            self.assertIsNone(score, kw)
            self.assertIn(word, " ".join(reasons))


class BotFlowTests(Base):
    def test_buys_good_coin_with_capped_size(self):
        self.run_bot()
        self.assertIn(MINT, self.state["positions"])
        p = self.state["positions"][MINT]
        self.assertAlmostEqual(p["cost_usd"], config.MAX_TRADE_USD + config.FEE_USD_PER_SWAP)
        self.assertAlmostEqual(self.state["cash"], config.START_BALANCE_USD - p["cost_usd"])
        self.assertTrue(any("BOUGHT" in m for m in self.c.messages))

    def test_news_scam_blocks(self):
        self.c.news = {"verdict": "scam", "reason": "dev dumped"}
        line = self.run_bot()
        self.assertEqual(self.state["positions"], {})
        self.assertIn("dev dumped", line)

    def test_max_open_positions(self):
        self.assertEqual(config.MAX_OPEN_POSITIONS, 5)
        for i in range(config.MAX_OPEN_POSITIONS + 3):
            m = f"Coin{i}" + "1" * 38
            self.c.pairs[m] = make_pair(mint=m, symbol=f"C{i}")
            self.c.reports[m] = good_report()
        self.run_bot()
        self.assertEqual(len(self.state["positions"]), config.MAX_OPEN_POSITIONS)

    def test_stop_loss_sells(self):
        self.run_bot()
        self.c.price_mult[MINT] = 0.8
        self.run_bot(NOW + dt.timedelta(minutes=30))
        self.assertNotIn(MINT, self.state["positions"])
        self.assertIn(MINT, self.state["cooldown"])
        self.assertTrue(any("stop-loss" in m for m in self.c.messages))

    def test_cooldown_prevents_rebuy(self):
        self.run_bot()
        self.c.price_mult[MINT] = 0.8
        self.run_bot(NOW + dt.timedelta(minutes=30))
        self.c.price_mult[MINT] = 1.0
        self.run_bot(NOW + dt.timedelta(minutes=60))
        self.assertNotIn(MINT, self.state["positions"])

    def test_trailing_stop(self):
        self.run_bot()
        self.c.price_mult[MINT] = 1.4
        self.run_bot(NOW + dt.timedelta(minutes=30))
        self.assertIn(MINT, self.state["positions"])  # up ~33%, below take-profit
        self.c.price_mult[MINT] = 1.15
        self.run_bot(NOW + dt.timedelta(minutes=60))
        self.assertNotIn(MINT, self.state["positions"])
        self.assertTrue(any("trailing stop" in m for m in self.c.messages))

    def test_liquidity_pulled_sells(self):
        self.run_bot()
        self.c.pairs[MINT] = make_pair(liq=10_000)
        self.run_bot(NOW + dt.timedelta(minutes=30))
        self.assertTrue(any("pool money dropped" in m for m in self.c.messages))

    def test_cant_sell_gets_written_off(self):
        self.run_bot()
        self.c.no_sell.add(MINT)
        for i in range(1, config.SELL_FAIL_WRITE_OFF + 1):
            self.run_bot(NOW + dt.timedelta(minutes=30 * i))
        self.assertNotIn(MINT, self.state["positions"])
        self.assertEqual(self.state["stats"]["writeoffs"], 1)
        with open(self.trades) as f:
            self.assertIn("written off", f.read())

    def test_short_quote_outage_is_not_a_write_off(self):
        self.run_bot()
        self.c.no_sell.add(MINT)
        for i in range(1, 5):                                  # 4 failed quotes 2 minutes apart (nonstop mode)
            self.run_bot(NOW + dt.timedelta(minutes=2 * i))
        self.assertIn(MINT, self.state["positions"])
        self.assertEqual(self.state["stats"]["writeoffs"], 0)
        self.c.no_sell.discard(MINT)                           # quotes come back: the clock resets
        self.run_bot(NOW + dt.timedelta(minutes=10))
        self.assertNotIn("fail_since", self.state["positions"][MINT])

    def test_sell_price_logged_without_a_live_pair(self):
        self.run_bot()
        p = self.state["positions"][MINT]
        entry = float(p["entry_price"])
        value = (p["cost_usd"] - config.FEE_USD_PER_SWAP) * 1.5
        executor.close(self.state, MINT, value, "test", NOW, self.trades)
        with open(self.trades) as f:
            sell = [r for r in csv.DictReader(f) if r["action"] == "SELL"][-1]
        self.assertAlmostEqual(float(sell["price"]), entry * 1.5, places=6)

    def test_daily_loss_limit_blocks_buys(self):
        self.state["daily"] = {"date": "2026-12-03", "realized": -config.DAILY_LOSS_LIMIT_USD}
        line = self.run_bot()
        self.assertEqual(self.state["positions"], {})
        self.assertIn("daily loss limit", line)

    def test_kill_switch_latches(self):
        self.state["cash"] = config.KILL_SWITCH_EQUITY_USD - 1
        self.run_bot()
        self.assertTrue(self.state["halted"])
        self.state["cash"] = 100
        line = self.run_bot(NOW + dt.timedelta(minutes=30))
        self.assertIn("kill switch", line)
        self.assertEqual(self.state["positions"], {})

    def test_only_paper_mode(self):
        old = config.MODE
        try:
            config.MODE = "live"
            self.assertFalse(risk.can_buy_anything(self.state, NOW)[0])
            self.assertEqual(bot.main(), 1)
        finally:
            config.MODE = old

    def test_daily_summary_once(self):
        evening = dt.datetime(2026, 12, 4, 2, 30, tzinfo=dt.timezone.utc)  # 8:30 PM Central
        self.run_bot(evening)
        self.run_bot(evening + dt.timedelta(minutes=30))
        self.assertEqual(sum("daily summary" in m for m in self.c.messages), 1)
        self.assertTrue(any("1/28 days, 0/30 closed trades, 0 write-offs" in m for m in self.c.messages))

    def test_old_state_file_still_loads(self):
        del self.state["started"]
        del self.state["stats"]["writeoffs"]
        self.run_bot()
        self.assertEqual(self.state["started"], "2026-12-03")

    def test_state_round_trip(self):
        self.run_bot()
        path = os.path.join(self.tmp.name, "s.json")
        bot.save_state(self.state, path)
        self.assertEqual(bot.load_state(path), self.state)


class LearningTests(Base):
    def test_tuning_is_clamped_and_ignores_locked_settings(self):
        path = os.path.join(self.tmp.name, "tuning.json")
        with open(path, "w") as f:
            f.write('{"values": {"STOP_LOSS_PCT": 90, "MIN_LIQUIDITY_USD": 100, "MAX_TRADE_USD": 500,'
                    ' "MAX_HOLD_HOURS": 12.7, "TRAIL_PCT": true}}')
        saved = {k: getattr(config, k) for k in ("STOP_LOSS_PCT", "MIN_LIQUIDITY_USD", "MAX_TRADE_USD",
                                                 "MAX_HOLD_HOURS", "TRAIL_PCT")}
        try:
            applied = config.apply_tuning(path)
            self.assertEqual(config.STOP_LOSS_PCT, 25)          # pulled back to the max
            self.assertEqual(config.MIN_LIQUIDITY_USD, 25_000)  # can't be loosened below the default
            self.assertEqual(config.MAX_TRADE_USD, saved["MAX_TRADE_USD"])  # money limits are locked
            self.assertEqual(config.MAX_HOLD_HOURS, 12)
            self.assertNotIn("TRAIL_PCT", applied)
            self.assertNotIn("MAX_TRADE_USD", applied)
        finally:
            for k, v in saved.items():
                setattr(config, k, v)

    def test_bad_tuning_file_is_ignored(self):
        path = os.path.join(self.tmp.name, "tuning.json")
        with open(path, "w") as f:
            f.write("not json")
        self.assertEqual(config.apply_tuning(path), {})

    def test_shipped_tuning_file_only_uses_allowed_names(self):
        import json
        with open(config.TUNING_FILE) as f:
            values = json.load(f).get("values") or {}
        for name in values:
            self.assertIn(name, config.TUNABLE)

    def test_small_pool_and_new_coins_skipped_before_rug_check_slots(self):
        # 10 small-pool and 5 brand-new coins with stronger signals than the good coin: they must not
        # use up the Rug Checker's slots, and the good coin (weaker signal) still gets bought.
        for i in range(config.MAX_RUG_CHECKS_PER_RUN):
            m = f"Small{i:037d}"
            self.c.pairs[m] = make_pair(mint=m, symbol=f"S{i}", liq=config.MIN_LIQUIDITY_USD - 1, h1=40.0)
        for i in range(5):
            m = f"New{i:039d}"
            self.c.pairs[m] = make_pair(mint=m, symbol=f"N{i}", age_h=config.MIN_PAIR_AGE_HOURS / 2, h1=40.0)
        line = self.run_bot()
        self.assertIn(MINT, self.state["positions"])
        self.assertEqual(learning.read_csv(self.rejects), [])   # never reached the Rug Checker
        self.assertIn("1 with a buy signal", line)
        self.assertIn(f"pool too small x{config.MAX_RUG_CHECKS_PER_RUN}", line)
        self.assertIn("too new x5", line)
        # The Rug Checker itself still rejects them (its rule is unchanged).
        v = rug_checker.check(self.c, "Small" + "0" * 37, self.c.pairs["Small" + "0" * 37], NOW.timestamp())
        self.assertIn("pool too small", " ".join(v.reasons))

    def test_rejects_are_recorded(self):
        self.c.no_sell.add(MINT)
        self.run_bot()
        rows = learning.read_csv(self.rejects)
        self.assertEqual(rows[0]["symbol"], "GOOD")
        self.assertIn("HONEYPOT", rows[0]["reason"])

    def test_outbox_sent_once_per_version(self):
        with open(self.outbox, "w") as f:
            f.write("Weekly review: lesson one")
        self.run_bot()
        self.run_bot(NOW + dt.timedelta(minutes=30))
        self.assertEqual(sum("lesson one" in m for m in self.c.messages), 1)
        with open(self.outbox) as f:
            self.assertIn("lesson one", f.read())      # the bot never edits the review's file
        with open(self.outbox, "w") as f:
            f.write("Weekly review: lesson two")
        self.run_bot(NOW + dt.timedelta(minutes=60))
        self.assertEqual(sum("lesson two" in m for m in self.c.messages), 1)

    def test_rejected_coin_not_rechecked_every_minute(self):
        self.c.no_sell.add(MINT)
        self.run_bot()
        self.run_bot(NOW + dt.timedelta(minutes=1))
        self.assertEqual(len(learning.read_csv(self.rejects)), 1)
        self.run_bot(NOW + dt.timedelta(minutes=config.REJECT_CACHE_MIN + 1))
        self.assertEqual(len(learning.read_csv(self.rejects)), 2)

    def test_removed_tuning_goes_back_to_default(self):
        path = os.path.join(self.tmp.name, "tuning.json")
        try:
            with open(path, "w") as f:
                f.write('{"values": {"STOP_LOSS_PCT": 20}}')
            config.apply_tuning(path)
            self.assertEqual(config.STOP_LOSS_PCT, 20)
            with open(path, "w") as f:
                f.write('{"values": {}}')
            config.apply_tuning(path)
            self.assertEqual(config.STOP_LOSS_PCT, config.DEFAULTS["STOP_LOSS_PCT"])
        finally:
            config.apply_tuning(os.path.join(self.tmp.name, "none.json"))

    def test_weekly_report_shows_what_happened_after(self):
        friday = dt.datetime(2026, 12, 4, 22, 0, tzinfo=dt.timezone.utc)  # Fri 4 PM Central
        bad = "BadCoin" + "1" * 35
        self.c.pairs[bad] = make_pair(mint=bad, symbol="BAD")
        self.c.reports[bad] = good_report()
        self.c.reports[bad]["mintAuthority"] = "Creator"
        self.run_bot(friday - dt.timedelta(hours=5))   # buys GOOD, rejects BAD
        self.c.price_mult[MINT] = 0.8
        self.c.pairs[MINT]["priceUsd"] = "0.008"
        self.run_bot(friday - dt.timedelta(hours=4))   # stop-loss sells GOOD at 0.008
        self.c.pairs[MINT]["priceUsd"] = "0.016"       # then GOOD doubles
        self.c.pairs.pop(bad)                          # and BAD disappears (rugged)
        self.run_bot(friday)
        with open(self.weekly) as f:
            text = f.read()
        self.assertIn("+100% since we sold", text)
        self.assertIn("mint authority active", text)
        self.assertIn("BAD DEAD", text)
        self.assertEqual(self.state["last_weekly"], "2026-12-04")
        os.remove(self.weekly)
        self.run_bot(friday + dt.timedelta(minutes=30))
        self.assertFalse(os.path.exists(self.weekly))  # only once per Friday
        # the review's rebuild writes it again on demand, without touching the bot's state
        before = copy.deepcopy(self.state)
        learning.rebuild_weekly(self.c, self.state, friday + dt.timedelta(hours=3), self.trades, self.rejects,
                                self.weekly)
        with open(self.weekly) as f:
            self.assertIn("+100% since we sold", f.read())
        self.assertEqual(self.state, before)
        self.assertEqual(learning.main(["nope"]), 2)


class DashboardExportTests(Base):
    def test_export_has_every_table(self):
        from crypto import dashboard_export
        self.run_bot()
        self.c.price_mult[MINT] = 0.8
        line = self.run_bot(NOW + dt.timedelta(minutes=30))
        log = os.path.join(self.tmp.name, "runs.log")
        with open(log, "w") as f:
            f.write(line.replace("coins |", "coins (skipped: low volume x3, not rising x2) |") + "\n")
        data = dashboard_export.write(self.state, NOW + dt.timedelta(minutes=31),
                                      out=os.path.join(self.tmp.name, "d.json"),
                                      equity_path=os.path.join(self.tmp.name, "eq.csv"),
                                      trades_path=self.trades, rejects_path=self.rejects, runlog_path=log)
        for key in ("summary", "equity", "positions", "trades", "rejects", "funnel", "skips", "checklist", "settings"):
            self.assertIn(key, data)
        self.assertEqual(data["summary"][0]["trades"], 1)
        self.assertEqual([t["action"] for t in data["trades"]], ["BUY", "SELL"])
        self.assertEqual(len(data["equity"]), 1)
        self.assertEqual(len(data["settings"]), len(config.TUNABLE))
        self.assertEqual(data["checklist"][1]["current"], 1)
    def test_funnel_reads_extra_lists_and_all_scout_totals(self):
        from crypto import dashboard_export
        log = os.path.join(self.tmp.name, "runs.log")
        with open(log, "w") as f:
            f.write(f"{NOW.isoformat()} equity $20.00 | scouted 40 coins (extra lists: gecko +5), 3 with a buy signal "
                    "(skipped: low volume x9)\n")
            f.write(f"{NOW.isoformat()} equity $20.00 | scouted 40 coins (extra lists: gecko +5), 3 with a buy signal "
                    "(skipped: low volume x9) | nonstop: 13 scouts | all scouts: scouted 500 coins, 30 with a buy "
                    "signal (skipped: low volume x100, not rising x7)\n")
        funnel, skips = dashboard_export.funnel_and_skips(NOW + dt.timedelta(minutes=1), path=log)[:2]
        self.assertEqual(funnel[0]["coins"], 540)
        self.assertEqual(funnel[1]["coins"], 33)
        self.assertEqual({r["reason"]: r["count"] for r in skips}, {"low volume": 109, "not rising": 7})


if __name__ == "__main__":
    unittest.main()


class WatchLoopTests(unittest.TestCase):
    """The watch loop between runs: re-checks held coins every 30 s, only sells, stops in time."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.trades = os.path.join(self.tmp, "trades.csv")
        self.c = FakeClients()
        self.state = bot.new_state()
        self.state["started"] = "2026-12-03"
        bot.run(self.c, self.state, now=NOW, trades_path=self.trades,
                rejects_path=os.path.join(self.tmp, "r.csv"), weekly_path=os.path.join(self.tmp, "w.md"),
                outbox_path=os.path.join(self.tmp, "o.md"))
        self.assertIn(MINT, self.state["positions"])

    def clock(self, start=NOW):
        t = {"now": start}
        def sleep(sec):
            t["now"] += dt.timedelta(seconds=sec)
        return (lambda: t["now"]), sleep

    def test_crash_between_runs_is_sold_within_seconds(self):
        clock, sleep = self.clock()
        calls = {"n": 0}
        real_quote = self.c.quote
        def quote(i, o, amt):          # coin crashes 50% after the 3rd look
            calls["n"] += 1
            if i == MINT and calls["n"] > 3:
                self.c.price_mult[MINT] = 0.5
            return real_quote(i, o, amt)
        self.c.quote = quote
        until = NOW + dt.timedelta(minutes=25)
        looks, sold = bot.watch(self.c, self.state, until, trades_path=self.trades, sleep=sleep, clock=clock)
        self.assertEqual(sold, 1)
        self.assertEqual(self.state["positions"], {})
        self.assertLess(looks, 6)                      # stopped watching once nothing was held
        self.assertTrue(any("SOLD" in m and "stop-loss" in m for m in self.c.messages))

    def test_never_buys_and_stops_before_the_next_run(self):
        clock, sleep = self.clock()
        until = NOW + dt.timedelta(minutes=10)
        cash = self.state["cash"]
        looks, sold = bot.watch(self.c, self.state, until, sleep=sleep, clock=clock)
        self.assertEqual(sold, 0)
        self.assertEqual(looks, 20)                    # 10 minutes / 30 s
        self.assertLessEqual(clock(), until)
        self.assertEqual(self.state["cash"], cash)
        self.assertEqual(len(self.state["positions"]), 1)

    def test_failed_quotes_in_the_watch_loop_are_not_write_offs(self):
        clock, sleep = self.clock()
        self.c.no_sell.add(MINT)
        bot.watch(self.c, self.state, NOW + dt.timedelta(minutes=10), sleep=sleep, clock=clock)
        self.assertIn(MINT, self.state["positions"])
        self.assertEqual(self.state["positions"][MINT]["sell_fails"], 0)
        self.assertEqual(self.state["stats"]["writeoffs"], 0)

    def test_watch_window_ends_before_the_next_run(self):
        t = lambda h, m, s=0: dt.datetime(2026, 12, 4, h, m, s, tzinfo=dt.timezone.utc)
        old, config.WATCH_MAX_MIN = config.WATCH_MAX_MIN, 12      # what the workflow sets on a public repo
        self.addCleanup(setattr, config, "WATCH_MAX_MIN", old)
        self.assertEqual(bot.watch_until(t(15, 0, 10)), t(15, 12, 10))   # 12-minute cap
        self.assertEqual(bot.watch_until(t(15, 3, 34)), t(15, 13))       # 2 min before 15:15
        self.assertEqual(bot.watch_until(t(15, 37)), t(15, 43))          # 2 min before 15:45
        self.assertLess(bot.watch_until(t(15, 14)), t(15, 14))           # too late: no watching

    def test_watching_is_off_unless_the_workflow_turns_it_on(self):
        import importlib
        os.environ.pop("CRYPTO_WATCH_MAX_MIN", None)
        fresh = importlib.reload(config)
        self.assertEqual(fresh.WATCH_MAX_MIN, 0)


class NonstopLoopTests(unittest.TestCase):
    """Nonstop mode: one GitHub run keeps scouting every 2 minutes for LOOP_MAX_MIN minutes."""

    def setUp(self):
        from unittest import mock
        for name, val in (("LOOP_MAX_MIN", 25), ("SCOUT_EVERY_SEC", 120), ("WATCH_MAX_MIN", 12)):
            old = getattr(config, name)
            setattr(config, name, val)
            self.addCleanup(setattr, config, name, old)
        self.state = bot.new_state()
        self.state["started"] = "2026-12-03"
        self.calls = []
        def fake_run(clients, state, now=None, budget=None, **kw):
            self.calls.append((now, dict(budget)))
            budget["news"] -= 1                     # pretend every scout used a news check
            return f"{now.isoformat(timespec='minutes')} equity $20.00 | scouted 5 coins, 0 with a buy signal"
        from crypto import dashboard_export, trend
        for target, attr, new in ((bot, "run", fake_run), (bot, "load_state", lambda *a: self.state),
                                  (bot, "save_state", lambda *a, **k: None), (bot, "append_run_log", lambda *a, **k: None),
                                  (trend, "daily", lambda *a, **k: ""), (dashboard_export, "write", lambda *a, **k: None)):
            p = mock.patch.object(target, attr, new)
            p.start()
            self.addCleanup(p.stop)

    def test_scouts_every_two_minutes_for_the_whole_run(self):
        t = {"now": NOW}
        def sleep(sec):
            t["now"] += dt.timedelta(seconds=sec)
        line = bot.cycle(FakeClients(), clock=lambda: t["now"], sleep=sleep)
        self.assertEqual(len(self.calls), 13)                         # 0, 2, 4 ... 24 minutes
        self.assertEqual(self.calls[1][0] - self.calls[0][0], dt.timedelta(minutes=2))
        self.assertLessEqual(t["now"], NOW + dt.timedelta(minutes=25))
        self.assertIn("nonstop: 13 scouts every 2 min", line)

    def test_news_checks_are_shared_by_the_whole_run(self):
        t = {"now": NOW}
        def sleep(sec):
            t["now"] += dt.timedelta(seconds=sec)
        bot.cycle(FakeClients(), clock=lambda: t["now"], sleep=sleep)
        self.assertEqual(self.calls[0][1]["news"], config.MAX_NEWS_CHECKS_PER_RUN)
        self.assertEqual(self.calls[1][1]["news"], config.MAX_NEWS_CHECKS_PER_RUN - 1)   # not reset per scout

    def test_scout_totals_cover_every_scout(self):
        t = {"now": NOW}
        def sleep(sec):
            t["now"] += dt.timedelta(seconds=sec)
        line = bot.cycle(FakeClients(), clock=lambda: t["now"], sleep=sleep)
        self.assertIn("| all scouts: scouted 65 coins, 0 with a buy signal", line)   # 13 scouts x 5

    def test_a_crashing_scout_does_not_end_the_run(self):
        t = {"now": NOW}
        def sleep(sec):
            t["now"] += dt.timedelta(seconds=sec)
        real = bot.run
        def flaky(clients, state, now=None, budget=None, **kw):
            if len(self.calls) == 3:
                self.calls.append((now, dict(budget)))
                raise AttributeError("'list' object has no attribute 'get'")
            return real(clients, state, now=now, budget=budget, **kw)
        from unittest import mock
        with mock.patch.object(bot, "run", flaky):
            line = bot.cycle(FakeClients(), clock=lambda: t["now"], sleep=sleep)
        self.assertEqual(len(self.calls), 13)
        self.assertIn("stopped: sub-run error AttributeError", line)

    def test_nonstop_is_off_unless_the_workflow_turns_it_on(self):
        import importlib
        os.environ.pop("CRYPTO_LOOP_MIN", None)
        fresh = importlib.reload(config)
        self.assertEqual(fresh.LOOP_MAX_MIN, 0)


class GeckoTests(unittest.TestCase):
    def test_reads_mints_from_trending_pools(self):
        from crypto.clients import gecko_mints
        data = {"data": [
            {"relationships": {"base_token": {"data": {"id": "solana_AAA111"}}}},
            {"relationships": {"base_token": {"data": {"id": "solana_AAA111"}}}},
            {"relationships": {"base_token": {"data": {"id": "eth_0xabc"}}}},
            {"relationships": {}},
        ]}
        self.assertEqual(gecko_mints(data), ["AAA111"])

    def test_bad_answers_give_nothing(self):
        from crypto.clients import gecko_mints
        for bad in (None, [], {}, {"data": None}, "oops"):
            self.assertEqual(gecko_mints(bad), [])

    def test_switched_on_for_both_bots(self):
        from crypto import config as cc
        from void import config as vc
        self.assertTrue(cc.USE_EXTRA_SOURCES)
        self.assertTrue(vc.USE_EXTRA_SOURCES)

    def test_reads_plain_token_lists(self):
        from crypto.clients import any_mints
        good = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"
        self.assertEqual(any_mints([{"mint": good}, {"mint": "bad!"}, {"id": good}, 5]), [good])
        self.assertEqual(any_mints({"data": [{"address": good}]}), [good])
        for bad in (None, {}, "oops", [None]):
            self.assertEqual(any_mints(bad), [])

    def test_scout_adds_extra_coins_when_on(self):
        from crypto import config as cc, scout
        class C:
            def trending_tokens(self): return ["DEX1"]
            def more_coins(self): return {"A": ["X1", "DEX1"], "B": ["X1", "X2"]}
            def pairs_for_tokens(self, mints):
                self.asked = mints
                return []
        c = C()
        old = cc.USE_EXTRA_SOURCES
        try:
            cc.USE_EXTRA_SOURCES = True
            scout.scout(c)
            self.assertTrue({"X1", "X2", "DEX1"} <= set(c.asked))
            self.assertEqual(scout.last_sources, {"A": 1, "B": 1})
            cc.USE_EXTRA_SOURCES = False
            scout.scout(c)
            self.assertNotIn("X1", c.asked)
        finally:
            cc.USE_EXTRA_SOURCES = old


class SecondOpinionTests(unittest.TestCase):
    """GoPlus free scam scan (crypto/news.py)."""

    class C:
        def __init__(self, item):
            self.item = item

        def security_check(self, mint):
            return self.item

        def news_check(self, symbol, mint):
            return None

    def test_clean_coin_passes(self):
        from crypto import news
        blocked, note = news.check(self.C({"mintable": {"status": "0"}, "freezable": {"status": "0"},
                                           "transfer_hook": [], "trusted_token": 0}), "A", "m")
        self.assertFalse(blocked)
        self.assertEqual(note, "GoPlus: no red flags")

    def test_trap_blocks(self):
        from crypto import news
        blocked, note = news.check(self.C({"balance_mutable_authority": {"status": "1"}, "transfer_hook": [{"x": 1}]}), "A", "m")
        self.assertTrue(blocked)
        self.assertIn("change wallet balances", note)
        self.assertIn("transfer hook", note)

    def test_fee_and_malicious_creator(self):
        from crypto import news
        self.assertTrue(news.goplus_verdict({"transfer_fee": {"current_fee_rate": {"fee_rate": "1000"}}})[0])
        self.assertFalse(news.goplus_verdict({"transfer_fee": {"current_fee_rate": {"fee_rate": "100"}}})[0])
        self.assertTrue(news.goplus_verdict({"metadata_mutable": {"status": "1", "authority": [{"malicious_address": "1"}]}})[0])

    def test_down_or_unknown_does_not_block(self):
        from crypto import news
        self.assertEqual(news.check(self.C(None), "A", "m"), (False, "GoPlus check unavailable"))
        self.assertEqual(news.check(self.C({}), "A", "m"), (False, "GoPlus has no data on it yet"))
