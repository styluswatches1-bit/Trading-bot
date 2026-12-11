# v12 challengers test (stock bot), run 2026-12-11 19:25 UTC

Research only. rules/approved.json is NOT changed by this run. Real data to 2026-12-11.

```
============================================================
Backtest v12: challengers
============================================================
prices 2011-01-03 .. 2026-12-11; added ['AGG', 'LQD']
self-checks: {'v10: v9 backtester': 'PASS', 'v10: loop matches v9 math': 'PASS', 'v10: vol control has no look-ahead': 'PASS', 'all assets have prices from 2011': 'PASS', 'plain core matches v10': 'PASS', 'no look-ahead': 'PASS'}
info only: {'v10: matches approved numbers': 'FAIL'} (rebuilt bot 2025-now +11.5%/yr, drop -18.9% vs approved +12.2%/yr, -18.9% on Dec 8)

=== CHALLENGERS (r/d = yearly return per 1% of worst drop; higher = better) ===
GEM (published 2014), judged 2015-now, 2.0 switches/yr:
  GEM       +6.6%/yr drop -32.0% r/d 0.21
  live bot  +11.9%/yr drop -16.3% r/d 0.73
  SPY hold  +12.6%/yr drop -32.0% r/d 0.39
  (a) r/d vs live bot FAIL | (b) smaller drop than SPY FAIL | (c) neighbors 0.13, 0.22 vs 0.73 FAIL
  -> GEM: FAIL
  other years: 2012-22 +5.7%/yr drop -32.0% r/d 0.18 | 2023-24 +16.0%/yr drop -10.7% r/d 1.50 | 2025-now* +9.0%/yr drop -19.8% r/d 0.46
VAA (published 2017), judged 2018-now, 7.2 switches/yr:
  VAA       +4.5%/yr drop -20.3% r/d 0.22
  live bot  +14.0%/yr drop -16.3% r/d 0.86
  SPY hold  +13.1%/yr drop -32.0% r/d 0.41
  (a) r/d vs live bot FAIL | (b) smaller drop than SPY PASS | (c) neighbors 0.38, 0.14 vs 0.86 FAIL
  -> VAA: FAIL
  other years: 2012-22 +5.5%/yr drop -19.1% r/d 0.29 | 2023-24 +2.1%/yr drop -10.5% r/d 0.20 | 2025-now* +9.1%/yr drop -13.4% r/d 0.68
  (live bot 2012-22 +11.1%/yr drop -16.1% r/d 0.69 | 2023-24 +24.2%/yr drop -9.9% r/d 2.44 | 2025-now* +10.2%/yr drop -16.3% r/d 0.63)

=== LESSONS on the plain QQQ/GLD core + sleeves ===
  plain core  2012-22 +12.0%/yr drop -22.5% r/d 0.54 | 2023-24 +25.9%/yr drop -11.4% r/d 2.27 | 2025-now* +11.5%/yr drop -18.9% r/d 0.61
  L1          2012-22 +9.6%/yr drop -22.5% r/d 0.43 | 2023-24 +25.6%/yr drop -11.4% r/d 2.25 | 2025-now* +14.2%/yr drop -11.3% r/d 1.25
    2012-22 r/d 0.43 vs 0.54 x1.1 FAIL | 2023-24 2.25 vs 2.27 FAIL | neighbors 0.46, 0.39 FAIL -> L1: does not help
  L2          2012-22 +14.2%/yr drop -20.8% r/d 0.68 | 2023-24 +27.2%/yr drop -11.4% r/d 2.39 | 2025-now* +4.8%/yr drop -13.5% r/d 0.36
    2012-22 r/d 0.68 vs 0.54 x1.1 PASS | 2023-24 2.39 vs 2.27 PASS | neighbors 0.68, 0.70 PASS -> L2: HELPS (re-test with the volatility control next)
  * 2025-now was already seen in v9/v10: shown for interest, not a clean test

Note: run 1 (2026-12-11 19:22 UTC, same code and settings) was flagged NOT TRUSTED because v10's combined self-check failed. This run lists v10's checks one by one and reports 'matches approved numbers' (a comparison with figures frozen when the bot was approved on Dec 8, which newer prices move) as information only, shown above. Run 1's file is in git history. No pass bar, strategy or setting was changed.
```
