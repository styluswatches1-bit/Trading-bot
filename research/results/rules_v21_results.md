# v21 size menu vs the S&P 500 (2006-now), run 2026-12-15 18:45 UTC

Research only. rules/ is NOT changed by this run. Real data 2004-12-01 to 2026-12-15.

```
============================================================
Backtest v21: the size menu - how much money in the market, vs the S&P 500 (2006-now)
============================================================
self-checks: {'v10: v9 backtester': 'PASS', 'v10: loop matches v9 math': 'PASS', 'v10: vol control has no look-ahead': 'PASS', "scale_for = v10's vol_scale": 'PASS', "account() rebuilds v10's live bot (RB)": 'PASS', 'random core: same share of days in the engine': 'PASS', 'menu loop = the live bot (TODAY)': 'PASS', 'never more than 100% of the money': 'PASS'}
prices from 2004-12-01 to 2026-12-15 | BIL (T-bill fund) from 2007-05-30

row        2006-11 (never seen) |              2012-22 |              2023-24 |             2025-now |             2006-now | up months | money in for 10% limit
TODAY           +6.1%/yr -16.7% |     +10.8%/yr -16.0% |     +23.9%/yr  -9.4% |     +10.1%/yr -16.3% |     +10.6%/yr -16.7% |       64% | 55%
TODAY+T         +6.1%/yr -16.9% |     +10.7%/yr -15.9% |     +25.0%/yr  -9.4% |     +10.9%/yr -16.1% |     +10.7%/yr -16.9% |       65% | 55%
85%+T           +6.4%/yr -18.4% |     +11.5%/yr -19.2% |     +28.5%/yr -11.1% |     +11.1%/yr -19.5% |     +11.5%/yr -19.5% |       63% | 50%
100%+T          +6.7%/yr -21.1% |     +12.0%/yr -23.2% |     +31.8%/yr -12.4% |     +10.7%/yr -22.7% |     +12.0%/yr -23.2% |       63% | 40%
SPY held        +2.4%/yr -55.4% |     +12.7%/yr -32.0% |     +25.7%/yr  -9.6% |     +10.4%/yr -19.8% |     +10.6%/yr -55.4% |       69% | -
QQQ held        +6.4%/yr -52.3% |     +16.3%/yr -36.7% |     +39.4%/yr -15.6% |     +12.2%/yr -24.2% |     +14.9%/yr -52.3% |       64% | -
  (yearly return, then worst drop, in each period; '2006-11' was never used to pick any rule)
  money in for 10% limit: the share of the money that keeps the row's worst drop in ANY period within 10%
NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.
```
