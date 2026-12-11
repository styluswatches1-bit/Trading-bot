# v12b monthly core switch on the live bot, run 2026-12-11 19:27 UTC

Research only. rules/ is NOT changed by this run. Real data to 2026-12-11.

```
============================================================
Backtest v12b: monthly core switch on the live bot
============================================================
self-checks: {'v10: v9 backtester': 'PASS', 'v10: loop matches v9 math': 'PASS', 'v10: vol control has no look-ahead': 'PASS', 'live bot rebuilt exactly': 'PASS'}
  LIVE     2012-22 +11.1%/yr drop -16.1% r/d 0.69 | 2023-24 +24.2%/yr drop -9.9% r/d 2.44 | 2025-now* +10.2%/yr drop -16.3% r/d 0.63 | 12.3 core trades/yr
  MONTHLY  2012-22 +12.6%/yr drop -17.9% r/d 0.71 | 2023-24 +25.5%/yr drop -9.9% r/d 2.57 | 2025-now* +4.7%/yr drop -11.0% r/d 0.43 | 9.2 core trades/yr
  2012-22 r/d 0.71 vs 0.69 x1.1 FAIL | 2023-24 2.57 vs 2.44 PASS | every 15/30 days 0.80/0.75 PASS
  * 2025-now was already seen in v9/v10: shown for interest, not a clean test
VERDICT: does not help on the live bot. Keep the daily switch.
```
