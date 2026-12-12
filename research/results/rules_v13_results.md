# v13 half size (live-style) + luck check, run 2026-12-12 18:18 UTC

Research only. rules/ is NOT changed by this run. Real data to 2026-12-11.

```
============================================================
Backtest v13: half size on volatile days, live-style + luck check
============================================================
self-checks: {'v10: v9 backtester': 'PASS', 'v10: loop matches v9 math': 'PASS', 'v10: vol control has no look-ahead': 'PASS', "daily version = v10's sleeves": 'PASS', 'DAILY = the live-bot rebuild (v10 RB)': 'PASS'}
live sleeves: ['AAPL-cross', 'IEF-cross', 'XLI-dip'] | half size on volatile days in approved.json: True | 416 sleeve trades since 2011, 158 of them half size at the buy
  DAILY  2012-22 +11.1%/yr drop -16.1% r/d 0.69 | 2023-24 +24.2%/yr drop -9.9% r/d 2.44 | 2025-now* +10.2%/yr drop -16.3% r/d 0.63
  ENTRY  2012-22 +11.0%/yr drop -16.0% r/d 0.69 | 2023-24 +23.9%/yr drop -9.4% r/d 2.54 | 2025-now* +10.4%/yr drop -16.3% r/d 0.64
  OFF    2012-22 +11.3%/yr drop -16.8% r/d 0.67 | 2023-24 +24.9%/yr drop -9.6% r/d 2.60 | 2025-now* +10.1%/yr drop -16.3% r/d 0.62
  ENTRY vs OFF: 2012-22 r/d 0.69 vs 0.67 PASS | 2023-24 2.54 vs 2.60 FAIL
  * 2025-now was already seen in v9/v10: shown for interest, not a clean test
HALF SIZE VERDICT: TURN OFF (Wyatt decides). Sized at the buy, as the live bot really does it, half size does not beat full size in both periods; v9's pick came from daily resizing the bot doesn't do.

LUCK CHECK on the live version (ENTRY). Edge = daily return minus beta x SPY (what SPY exposure explains).
  2012-22   beta 0.42 | bot's own Sharpe +1.03/yr | edge over SPY exposure: N=10: 0.73 (edge Sharpe +0.66/yr vs luck bar 0.48); N=20: 0.61 (edge Sharpe +0.66/yr vs luck bar 0.57); N=40: 0.50 (edge Sharpe +0.66/yr vs luck bar 0.66)
  2023-24   beta 0.82 | bot's own Sharpe +1.84/yr | edge over SPY exposure: N=1: 0.75 (edge Sharpe +0.49/yr vs luck bar 0.00)
  2025-now* beta 0.42 | bot's own Sharpe +0.85/yr | edge over SPY exposure: N=1: 0.78 (edge Sharpe +0.57/yr vs luck bar 0.00)
  Read: 0.95+ = edge likely real; 0.50-0.95 = can't tell from luck yet; under 0.50 = probably luck.
NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.
```
