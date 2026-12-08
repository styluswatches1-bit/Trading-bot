# v10 drawdown test (stock bot), run 2026-12-08 13:59 Central

Research only. rules/approved.json is NOT changed by this run.

```
RESULTS TO PASTE (copy from here to the end)
============================================================
v10 drawdown test | real data to 2026-12-08 | approved 54a1f544f7
self-checks: {'v9 backtester': 'PASS', 'loop matches v9 math': 'PASS', 'matches approved numbers': 'PASS', 'vol control has no look-ahead': 'PASS'}
  bot as is  TUNE +12.0%/yr drop -22.5% r/d 0.54 | CHECK +25.9%/yr drop -11.4% r/d 2.27 | 2025-now* +12.2%/yr drop -18.9%
  vol        TUNE +10.8%/yr drop -17.5% r/d 0.62 | CHECK +24.2%/yr drop -8.9% r/d 2.73 | 2025-now* +10.5%/yr drop -16.0%
  brake      TUNE +7.2%/yr drop -15.8% r/d 0.46 | CHECK +14.5%/yr drop -8.7% r/d 1.66 | 2025-now* +8.4%/yr drop -12.5%
  both       TUNE +6.9%/yr drop -14.9% r/d 0.46 | CHECK +15.7%/yr drop -7.7% r/d 2.04 | 2025-now* +8.8%/yr drop -10.3%
  core100    TUNE +9.0%/yr drop -27.0% r/d 0.33 | CHECK +19.0%/yr drop -11.7% r/d 1.62 | 2025-now* +10.6%/yr drop -17.4%
  SPY hold   TUNE +12.7%/yr drop -32.0% r/d 0.39 | CHECK +25.7%/yr drop -9.6% r/d 2.68 | 2025-now* +12.3%/yr drop -19.8%
helps (all 3 rules): ['vol']
pick: vol | worst drop 2012-2024 -17.5% | TUNE +10.8%/yr, CHECK +24.2%/yr
REAL-MONEY SIZE: put at most 55% of the money you'd trade into the bot (the rest in cash) to keep the worst 2012-2024 drop within 10%.
NOTE: research only. rules/ is unchanged; any change to the bot needs Wyatt's OK and its own paper trial.
```

<details><summary>Full log</summary>

```
============================================================
Backtest v10: keeping drops under 10%
============================================================
running v9 for its prices and machinery (quietly)...
prices 2011-01-03 .. 2026-12-08; v9 backtester self-checks: PASS
live bot: core 70% QQQ above its 200-day else GLD; sleeves ['AAPL-cross', 'IEF-cross', 'XLI-dip'] | half size on volatile days: True
self-check: day-by-day loop vs v9's math, biggest daily gap 0.00e+00 -> PASS
self-check: rebuilt bot 2025-now +12.2%/yr, drop -18.9% vs approved +12.2%/yr, -18.9% -> PASS
self-check: volatility control uses no future prices -> PASS

=== RESULTS (r/d = yearly return per 1% of worst drop; higher = better) ===
  bot as is  TUNE +12.0%/yr drop -22.5% r/d 0.54 | CHECK +25.9%/yr drop -11.4% r/d 2.27 | 2025-now* +12.2%/yr drop -18.9%
  vol        TUNE +10.8%/yr drop -17.5% r/d 0.62 | CHECK +24.2%/yr drop -8.9% r/d 2.73 | 2025-now* +10.5%/yr drop -16.0%
  brake      TUNE +7.2%/yr drop -15.8% r/d 0.46 | CHECK +14.5%/yr drop -8.7% r/d 1.66 | 2025-now* +8.4%/yr drop -12.5%
  both       TUNE +6.9%/yr drop -14.9% r/d 0.46 | CHECK +15.7%/yr drop -7.7% r/d 2.04 | 2025-now* +8.8%/yr drop -10.3%
  core100    TUNE +9.0%/yr drop -27.0% r/d 0.33 | CHECK +19.0%/yr drop -11.7% r/d 1.62 | 2025-now* +10.6%/yr drop -17.4%
  SPY hold   TUNE +12.7%/yr drop -32.0% r/d 0.39 | CHECK +25.7%/yr drop -9.6% r/d 2.68 | 2025-now* +12.3%/yr drop -19.8%
  * 2025-now was already seen in v9: shown for interest, not a clean test

=== DOES ANY CONTROL HELP? (rules fixed before the run) ===
  vol      tune r/d 0.62 vs 0.54 x1.1 PASS | check 2.73 vs 2.27 PASS | neighbors 0.64, 0.64 PASS
  brake    tune r/d 0.46 vs 0.54 x1.1 FAIL | check 1.66 vs 2.27 FAIL | neighbors 0.55, 0.45 FAIL
  both     tune r/d 0.46 vs 0.54 x1.1 FAIL | check 2.04 vs 2.27 FAIL | neighbors 0.67, 0.46 FAIL
  core100  tune r/d 0.33 vs 0.54 x1.1 FAIL | check 1.62 vs 2.27 FAIL | neighbors 0.61, 0.48 FAIL

============================================================
RESULTS TO PASTE (copy from here to the end)
============================================================
v10 drawdown test | real data to 2026-12-08 | approved 54a1f544f7
self-checks: {'v9 backtester': 'PASS', 'loop matches v9 math': 'PASS', 'matches approved numbers': 'PASS', 'vol control has no look-ahead': 'PASS'}
  bot as is  TUNE +12.0%/yr drop -22.5% r/d 0.54 | CHECK +25.9%/yr drop -11.4% r/d 2.27 | 2025-now* +12.2%/yr drop -18.9%
  vol        TUNE +10.8%/yr drop -17.5% r/d 0.62 | CHECK +24.2%/yr drop -8.9% r/d 2.73 | 2025-now* +10.5%/yr drop -16.0%
  brake      TUNE +7.2%/yr drop -15.8% r/d 0.46 | CHECK +14.5%/yr drop -8.7% r/d 1.66 | 2025-now* +8.4%/yr drop -12.5%
  both       TUNE +6.9%/yr drop -14.9% r/d 0.46 | CHECK +15.7%/yr drop -7.7% r/d 2.04 | 2025-now* +8.8%/yr drop -10.3%
  core100    TUNE +9.0%/yr drop -27.0% r/d 0.33 | CHECK +19.0%/yr drop -11.7% r/d 1.62 | 2025-now* +10.6%/yr drop -17.4%
  SPY hold   TUNE +12.7%/yr drop -32.0% r/d 0.39 | CHECK +25.7%/yr drop -9.6% r/d 2.68 | 2025-now* +12.3%/yr drop -19.8%
helps (all 3 rules): ['vol']
pick: vol | worst drop 2012-2024 -17.5% | TUNE +10.8%/yr, CHECK +24.2%/yr
REAL-MONEY SIZE: put at most 55% of the money you'd trade into the bot (the rest in cash) to keep the worst 2012-2024 drop within 10%.
NOTE: research only. rules/ is unchanged; any change to the bot needs Wyatt's OK and its own paper trial.
```
</details>
