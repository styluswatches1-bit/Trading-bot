# v15 coin-flip test batch 2 (calendar fixes), run 2026-12-15 17:44 UTC

Research only. rules/ is NOT changed by this run. Real data to 2026-12-15.

```
============================================================
Backtest v15: coin-flip test, batch 2 (calendar fixes)
============================================================
self-checks: {'v10: v9 backtester': 'PASS', 'v10: loop matches v9 math': 'PASS', 'v10: vol control has no look-ahead': 'PASS', "scale_for = v10's vol_scale": 'PASS', "account() rebuilds v10's live bot (RB)": 'PASS', 'random core: same share of days in the engine': 'PASS', 'pre-holiday: 8-10 days a year': 'PASS', 'Halloween: about half the year in SPY': 'PASS', 'coin flip keeps exposure': 'PASS'}
live bot: core QQQ/GLD, sleeves ['AAPL-cross', 'IEF-cross', 'XLI-dip'] | 1000 coin-flip copies per account | pre-holiday days 148 (9.3 a year)
pass mark: beat >= 90% of coin-flip copies in 2012-22 and >= 75% in 2023-24 (Sharpe)

live bot:  coin-flip mark FAIL
  2012-22   Sharpe +1.03 vs coin-flip median +0.82 -> beats 92% | +11.0%/yr, worst drop -16.0%, r/d 0.69
  2023-24   Sharpe +1.84 vs coin-flip median +1.93 -> beats 37% | +23.9%/yr, worst drop -9.4%, r/d 2.54
  2025-now* Sharpe +0.82 vs coin-flip median +0.52 -> beats 82% | +10.1%/yr, worst drop -16.3%, r/d 0.62
D pre-holiday:  coin-flip mark FAIL
  2012-22   Sharpe +0.92 vs coin-flip median +0.73 -> beats 90% | +9.2%/yr, worst drop -16.1%, r/d 0.57
  2023-24   Sharpe +1.73 vs coin-flip median +1.84 -> beats 34% | +21.2%/yr, worst drop -9.6%, r/d 2.21
  2025-now* Sharpe +0.71 vs coin-flip median +0.44 -> beats 82% | +8.4%/yr, worst drop -16.3%, r/d 0.51
G Halloween:  coin-flip mark FAIL
  2012-22   Sharpe +0.94 vs coin-flip median +0.79 -> beats 89% | +11.1%/yr, worst drop -19.6%, r/d 0.56
  2023-24   Sharpe +1.87 vs coin-flip median +1.88 -> beats 49% | +27.2%/yr, worst drop -9.6%, r/d 2.83
  2025-now* Sharpe +0.53 vs coin-flip median +0.53 -> beats 50% | +7.0%/yr, worst drop -18.2%, r/d 0.38
  nudged D pre-holiday (day before too): 2012-22 beats 92% | 2023-24 beats 45%
  nudged D pre-holiday (day after too): 2012-22 beats 91% | 2023-24 beats 20%
  nudged G Halloween (from October): 2012-22 beats 94% | 2023-24 beats 38%
  nudged G Halloween (to June): 2012-22 beats 88% | 2023-24 beats 60%
  * 2025-now was already seen in v9/v10: shown for interest, not part of the pass mark
  (the live bot's coin flip uses fresh random draws, so its percentiles can differ a little from v14's)

fix D pre-holiday: (1) coin-flip mark FAIL | (2) ranks >= live bot FAIL | (3) r/d >= live bot FAIL | (4) nudged settings PASS
fix G Halloween: (1) coin-flip mark FAIL | (2) ranks >= live bot FAIL | (3) r/d >= live bot FAIL | (4) nudged settings FAIL
PROMISING: neither calendar fix -> see v14 for batch 1
LUCK: 5 fixes tried across v14 + v15; ~12% that at least one clears the coin-flip mark by luck alone.
NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.
```
