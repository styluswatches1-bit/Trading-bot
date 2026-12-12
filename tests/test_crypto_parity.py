#!/usr/bin/env python3
"""The live crypto rules vs the backtests behind them (added 2026-12-12 after the quant review, Wyatt OK).

The live wallets' rules (crypto/trend.step) and the research backtests are separate copies of the same rules. This
test runs every copy, day by day, on the same fake trending prices (c3's own self-test generator) and fails if any
copy makes a different hold/cash decision on any day. That way a later edit to one copy can't make the live wallets
and their backtest evidence drift apart without anyone noticing. On 2026-12-12 every copy matched on every day.

Covered: c3 positions (BRK 20/10, T200, T50; c3, c4, c9), c5 brk, c6 brk_pos (c6, c10, c11), c7 brk_pos, c8 brk,
c12 breakout. Needs pandas and numpy (the research scripts use them), so it is skipped where they aren't installed.
The crypto bot's GitHub job installs only requests and runs tests.test_crypto and tests.test_trend, not this file.

Run:  python3 -m unittest tests.test_crypto_parity -v
"""
import importlib.util
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from crypto import trend  # noqa: E402

try:
    import numpy  # noqa: F401
    import pandas as pd
except ImportError:                          # the crypto bot's own job: no pandas, nothing to compare with
    pd = None

COINS = 6          # fake coins checked (each has about 2,000-3,500 daily closes)
TAIL = 260         # trend.step needs at most the last 200 closes; its history check counts len(), so 260 is plenty


def research(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "research", file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)          # the research files only define things; their runs are behind __main__
    return module


@unittest.skipIf(pd is None, "needs pandas and numpy (research scripts)")
class LiveMatchesBacktestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c3 = research("c3", "backtest_c3_trend_many_coins.py")
        cls.c3.SYNTHETIC, cls.c3.PLANT = True, True      # c3's fake prices that trend, so every rule really trades
        px = cls.c3.load()
        cls.coins = {k: px[k].dropna() for k in list(px.columns)[:COINS]}
        cls.pos = cls.c3.positions(px[list(cls.coins)])
        cls.live = {}
        for rule in ("breakout", "sma200", "sma50"):
            cls.live[rule] = {k: cls.run_live(c, rule) for k, c in cls.coins.items()}

    @staticmethod
    def run_live(c, rule):
        """The live wallet's decision after each daily close: 1 = holds the coin, 0 = cash (crypto/trend.step)."""
        days = [(d.date().isoformat(), float(v)) for d, v in c.items()]
        s, held = trend.new_state({"X": "pair"}), []
        for t in range(len(days)):
            trend.step(s, {"X": days[max(0, t - TAIL + 1):t + 1]}, lambda m: None, rule, "parity", True)
            held.append(1 if s["slots"]["X"]["qty"] > 0 else 0)
        return pd.Series(held, index=c.index)

    def assert_same(self, rule, other, what):
        """other(coin series) -> that copy's hold/cash series (NaN while it has too little history)."""
        compared = trades = 0
        for k, c in self.coins.items():
            live, theirs = self.live[rule][k], other(k, c).reindex(c.index)
            known = theirs.notna()
            differ = live[known] != theirs[known].astype(int)
            if differ.any():
                self.fail(f"{what}, fake coin {k}: first different decision on {differ[differ].index[0].date()}")
            compared += int(known.sum())
            trades += int((live.diff().abs() > 0).sum())
        self.assertGreater(compared, 5000, f"{what}: too few days compared")
        self.assertGreater(trades, 50, f"{what}: the fake prices must make the live wallet trade")

    def test_c3_engine_matches_the_live_wallets(self):        # c3 (and c4, c9 through it)
        for rule, name in (("breakout", "BRK"), ("sma200", "T200"), ("sma50", "T50")):
            with self.subTest(rule=rule):
                self.assert_same(rule, lambda k, c, n=name: self.pos[(n, k)], f"c3 {name} vs live {rule}")

    def test_every_breakout_copy_matches_the_live_wallet(self):
        c5 = research("c5", "backtest_c5_breakout_robust.py")
        c6 = research("c6", "backtest_c6_breakout_new_coins.py")
        c7 = research("c7", "backtest_c7_breakout_other_markets.py")
        c8 = research("c8", "backtest_c8_breakout_6h.py")
        c12 = research("c12", "backtest_c12_limit_fills.py")
        copies = {"c5 brk": lambda k, c: c5.brk(c, 20, 10),
                  "c6 brk_pos": lambda k, c: c6.brk_pos(c),            # also c10 and c11
                  "c7 brk_pos": lambda k, c: c7.brk_pos(c),
                  "c8 brk": lambda k, c: c8.brk(c, 20, 10),
                  "c12 breakout": lambda k, c: c12.breakout(c)}
        for what, other in copies.items():
            with self.subTest(copy=what):
                self.assert_same("breakout", other, f"{what} vs live breakout")


if __name__ == "__main__":
    unittest.main()
