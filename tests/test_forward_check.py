#!/usr/bin/env python3
"""Tests for research/forward_check_crypto.py, the live wallets' luck check (added 2026-12-12). No network, no pandas.

Run:  python3 -m unittest tests.test_forward_check -v
"""
import importlib.util
import math
import os
import random
import sys
import unittest
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from crypto import trend  # noqa: E402

spec = importlib.util.spec_from_file_location("fc", os.path.join(ROOT, "research", "forward_check_crypto.py"))
fc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fc)


def days(n, start=date(2026, 12, 1)):
    return [(start + timedelta(days=i)).isoformat() for i in range(n)]


def wallet(day_list, held, coins=("BTC",), log=()):
    """A wallet state whose history says which coins it held after each listed day's close."""
    s = trend.new_state({c: "pair" for c in coins})
    s["history"] = [{"day": d, "equity": 0.0, "held": list(held.get(d, []))} for d in day_list]
    s["log"] = list(log)
    return s


def market(coins, n, seed=1):
    """Seeded made-up daily closes for each coin, and each day's move to the next close."""
    rng, closes = random.Random(seed), {}
    for c in coins:
        px, series = 100.0, []
        for d in days(n):
            series.append((d, px))
            px *= math.exp(rng.gauss(0, 0.03))
        closes[c] = series
    return closes


class ForwardCheckTests(unittest.TestCase):
    def test_uses_what_was_held_after_the_close_before_each_move(self):
        d = days(5)
        s = wallet([d[0], d[1], d[3]], {d[1]: ["BTC"]})                 # no decision on d[2]: keeps holding
        closes = {"BTC": [(d[0], 100.0), (d[1], 110.0), (d[2], 121.0), (d[3], 121.0), (d[4], 130.0)]}
        held, moves = fc.paths(s, closes)["BTC"]
        self.assertEqual(held, [0, 1, 1])                               # d[4] is after the last decision: left out
        self.assertEqual([round(m, 6) for m in moves], [0.1, 0.1, 0.0])
        self.assertEqual(list(fc.paths(s, closes)), ["BTC"])            # coins without prices are left out

    def test_trade_costs_count(self):
        p = {"BTC": ([0, 1, 1, 0], [0.0, 0.0, 0.0, 0.0])}               # a buy and a sell on a flat market
        self.assertAlmostEqual(fc.growth(p, 0.005), 2 * math.log(1 - 0.005))

    def test_perfect_timing_beats_random(self):
        coins, n = ("BTC", "ETH", "SOL"), 150
        closes, d = market(coins, n), days(n)
        held = {}
        for c in coins:                                                 # held only before a rise: hindsight
            for i in range(n - 1):
                if closes[c][i + 1][1] > closes[c][i][1]:
                    held.setdefault(d[i], []).append(c)
        held.pop(d[0], None)                                            # the start record is always cash
        r = fc.check(wallet(d, held, coins), closes)
        self.assertLess(r["p"], 0.05)
        self.assertGreater(r["g"], r["med"])

    def test_backwards_timing_is_not_better_than_random(self):
        coins, n = ("BTC", "ETH", "SOL"), 150
        closes, d = market(coins, n, seed=2), days(n)
        held = {}
        for c in coins:                                                 # held only before a drop
            for i in range(1, n - 1):
                if closes[c][i + 1][1] < closes[c][i][1]:
                    held.setdefault(d[i], []).append(c)
        r = fc.check(wallet(d, held, coins), closes)
        self.assertGreater(r["p"], 0.9)

    def test_a_wallet_that_never_traded_has_nothing_to_test(self):
        closes, d = market(("BTC",), 30), days(30)
        r = fc.check(wallet(d, {}), closes)
        self.assertIsNone(r["p"])
        self.assertIn("no timing to test yet", fc.line("Breakout wallet", "breakout", r))
        self.assertIsNone(fc.check(wallet(d[:1], {}), closes))         # no decision yet
        self.assertIn("no decision yet", fc.line("Breakout wallet", "breakout", None))

    def test_counts_trades_since_the_start_and_flags_too_few(self):
        d = days(40)
        log = [{"day": d[5], "coin": "BTC", "side": "BUY"}, {"day": d[9], "coin": "BTC", "side": "SELL"},
               {"day": "2026-11-01", "coin": "BTC", "side": "SELL"}]   # before the start: not counted
        held = {x: ["BTC"] for x in d[5:9]}
        r = fc.check(wallet(d, held, log=log), market(("BTC",), 40))
        self.assertEqual((r["buys"], r["closed"]), (1, 1))
        self.assertIn("under 10 this says little", fc.line("Breakout wallet", "breakout", r))
        self.assertIn("under 30 this says little", fc.line("Breakout basket", "basket", r))
        r["closed"] = 30
        self.assertNotIn("says little", fc.line("Breakout basket", "basket", r))


if __name__ == "__main__":
    unittest.main()
