# v14 coin-flip test + 3 fixes, run 2026-12-15 17:43 UTC

Research only. rules/ is NOT changed by this run. Real data to 2026-12-15.

```
============================================================
Backtest v14: does the stock bot beat a coin flip?
============================================================
self-checks: {'v10: v9 backtester': 'PASS', 'v10: loop matches v9 math': 'PASS', 'v10: vol control has no look-ahead': 'PASS', "scale_for = v10's vol_scale": 'PASS', "account() rebuilds v10's live bot (RB)": 'PASS', 'random core: same share of days in the engine': 'PASS', 'sector rotation uses no future prices': 'PASS', 'turn of the month holds 4 days a month': 'PASS'}
live bot: core QQQ/GLD (QQQ 81% of days, 41 QQQ stretches), sleeves ['AAPL-cross', 'IEF-cross', 'XLI-dip'] (416 trades) | 1000 coin-flip copies per account
pass mark: beat >= 90% of coin-flip copies in 2012-22 and >= 75% in 2023-24 (Sharpe)

live bot:  coin-flip mark FAIL
  2012-22   Sharpe +1.03 vs coin-flip median +0.82 -> beats 91% | +11.0%/yr, worst drop -16.0%, r/d 0.69
  2023-24   Sharpe +1.84 vs coin-flip median +1.93 -> beats 36% | +23.9%/yr, worst drop -9.4%, r/d 2.54
  2025-now* Sharpe +0.82 vs coin-flip median +0.55 -> beats 80% | +10.1%/yr, worst drop -16.3%, r/d 0.62
A core only:  coin-flip mark FAIL
  2012-22   Sharpe +0.92 vs coin-flip median +0.76 -> beats 87% | +9.0%/yr, worst drop -15.4%, r/d 0.59
  2023-24   Sharpe +1.78 vs coin-flip median +1.90 -> beats 32% | +21.7%/yr, worst drop -9.6%, r/d 2.25
  2025-now* Sharpe +0.70 vs coin-flip median +0.47 -> beats 78% | +8.2%/yr, worst drop -16.3%, r/d 0.50
B turn of month:  coin-flip mark FAIL
  2012-22   Sharpe +0.90 vs coin-flip median +0.73 -> beats 88% | +9.6%/yr, worst drop -16.3%, r/d 0.59
  2023-24   Sharpe +1.65 vs coin-flip median +1.86 -> beats 24% | +22.0%/yr, worst drop -11.5%, r/d 1.90
  2025-now* Sharpe +0.74 vs coin-flip median +0.44 -> beats 81% | +9.3%/yr, worst drop -16.1%, r/d 0.57
C sector rotation:  coin-flip mark FAIL
  2012-22   Sharpe +0.93 vs coin-flip median +0.78 -> beats 89% | +12.1%/yr, worst drop -17.9%, r/d 0.67
  2023-24   Sharpe +1.63 vs coin-flip median +1.82 -> beats 23% | +26.2%/yr, worst drop -10.9%, r/d 2.40
  2025-now* Sharpe +0.61 vs coin-flip median +0.57 -> beats 55% | +8.4%/yr, worst drop -18.5%, r/d 0.45
  nudged B turn of month (3 days): 2012-22 beats 85% | 2023-24 beats 19%
  nudged B turn of month (5 days): 2012-22 beats 91% | 2023-24 beats 26%
  nudged C sector rotation (3-month gain): 2012-22 beats 86% | 2023-24 beats 36%
  nudged C sector rotation (12-month gain): 2012-22 beats 89% | 2023-24 beats 20%
  * 2025-now was already seen in v9/v10: shown for interest, not part of the pass mark

fix A core only: (1) coin-flip mark FAIL | (2) ranks >= live bot FAIL | (3) r/d >= live bot FAIL | (4) nudged settings PASS (none to nudge)
fix B turn of month: (1) coin-flip mark FAIL | (2) ranks >= live bot FAIL | (3) r/d >= live bot FAIL | (4) nudged settings FAIL
fix C sector rotation: (1) coin-flip mark FAIL | (2) ranks >= live bot FAIL | (3) r/d >= live bot FAIL | (4) nudged settings FAIL
LIVE BOT vs COIN FLIP: NOT PROVEN (pass mark missed)
PROMISING: none of the 3 fixes -> keep the bot as is
LUCK: a no-edge strategy clears the coin-flip mark ~2.5% of the time; with 3 fixes, ~7% that one clears it by luck.
NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.
```
