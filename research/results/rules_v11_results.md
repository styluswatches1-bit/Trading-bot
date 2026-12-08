# v11 multi-asset core test (stock bot), run 2026-12-08 14:14 Central

Research only. rules/approved.json is NOT changed by this run.

```
RESULTS TO PASTE (copy from here to the end)
============================================================
v11 multi-asset core | real data to 2026-12-08
self-checks: {'v9/v10 self-checks': 'PASS', 'all 7 assets have prices from 2011': 'PASS', 'runner matches v10': 'PASS', 'no look-ahead': 'PASS'}
  live bot   2012-22 +11.1%/yr drop -16.1% r/d 0.69 | 2023-24 +24.2%/yr drop -9.9% r/d 2.44 | 2025-now* +10.7%/yr drop -16.3%
  MULTI      2012-22 +4.1%/yr drop -8.0% r/d 0.52 | 2023-24 +5.5%/yr drop -4.9% r/d 1.12 | 2025-now* +9.5%/yr drop -4.6% | 59 core trades/yr
  MULTI-VOL  2012-22 +4.0%/yr drop -8.2% r/d 0.49 | 2023-24 +4.9%/yr drop -4.9% r/d 1.00 | 2025-now* +6.9%/yr drop -4.0% | 488 core trades/yr
  SPY hold   2012-22 +12.7%/yr drop -32.0% r/d 0.39 | 2023-24 +25.7%/yr drop -9.6% r/d 2.68 | 2025-now* +12.3%/yr drop -19.8%
helps (all 3 rules): none
VERDICT: FAIL. Spreading the core did not beat the live bot on return per unit of drop. Keep the current core.
```

<details><summary>Full log</summary>

```
============================================================
Backtest v11: multi-asset trend core
============================================================
running v10 (and v9 inside it) for prices, the live bot and its machinery (quietly)...
prices 2011-01-03 .. 2026-12-08; added ['VNQ', 'DBC']; first prices: {'SPY': '2011-01-03', 'EFA': '2011-01-03', 'EEM': '2011-01-03', 'IEF': '2011-01-03', 'VNQ': '2011-01-03', 'DBC': '2011-01-03', 'GLD': '2011-01-03'}
self-check: runner vs v10's bot-before numbers, biggest daily gap 0.0e+00 -> PASS
self-check: trend switches and volatility multipliers use no future prices -> PASS

=== RESULTS (r/d = yearly return per 1% of worst drop; higher = better) ===
  live bot   2012-22 +11.1%/yr drop -16.1% r/d 0.69 | 2023-24 +24.2%/yr drop -9.9% r/d 2.44 | 2025-now* +10.7%/yr drop -16.3%
  MULTI      2012-22 +4.1%/yr drop -8.0% r/d 0.52 | 2023-24 +5.5%/yr drop -4.9% r/d 1.12 | 2025-now* +9.5%/yr drop -4.6% | 59 core trades/yr
  MULTI-VOL  2012-22 +4.0%/yr drop -8.2% r/d 0.49 | 2023-24 +4.9%/yr drop -4.9% r/d 1.00 | 2025-now* +6.9%/yr drop -4.0% | 488 core trades/yr
  SPY hold   2012-22 +12.7%/yr drop -32.0% r/d 0.39 | 2023-24 +25.7%/yr drop -9.6% r/d 2.68 | 2025-now* +12.3%/yr drop -19.8%
  * 2025-now was already seen: shown for interest, not a clean test

=== DOES IT HELP? (rules fixed before the run) ===
  MULTI     2012-22 r/d 0.52 vs 0.69 x1.1 FAIL | 2023-24 1.12 vs 2.44 FAIL | 150/250-day 0.64/0.55 FAIL
  MULTI-VOL 2012-22 r/d 0.49 vs 0.69 x1.1 FAIL | 2023-24 1.00 vs 2.44 FAIL | 150/250-day 0.68/0.51 FAIL

============================================================
RESULTS TO PASTE (copy from here to the end)
============================================================
v11 multi-asset core | real data to 2026-12-08
self-checks: {'v9/v10 self-checks': 'PASS', 'all 7 assets have prices from 2011': 'PASS', 'runner matches v10': 'PASS', 'no look-ahead': 'PASS'}
  live bot   2012-22 +11.1%/yr drop -16.1% r/d 0.69 | 2023-24 +24.2%/yr drop -9.9% r/d 2.44 | 2025-now* +10.7%/yr drop -16.3%
  MULTI      2012-22 +4.1%/yr drop -8.0% r/d 0.52 | 2023-24 +5.5%/yr drop -4.9% r/d 1.12 | 2025-now* +9.5%/yr drop -4.6% | 59 core trades/yr
  MULTI-VOL  2012-22 +4.0%/yr drop -8.2% r/d 0.49 | 2023-24 +4.9%/yr drop -4.9% r/d 1.00 | 2025-now* +6.9%/yr drop -4.0% | 488 core trades/yr
  SPY hold   2012-22 +12.7%/yr drop -32.0% r/d 0.39 | 2023-24 +25.7%/yr drop -9.6% r/d 2.68 | 2025-now* +12.3%/yr drop -19.8%
helps (all 3 rules): none
VERDICT: FAIL. Spreading the core did not beat the live bot on return per unit of drop. Keep the current core.
```
</details>
