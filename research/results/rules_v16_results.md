# v16 live bot vs coin flip on never-seen years (2006-2011), run 2026-12-15 17:53 UTC

Research only. rules/ is NOT changed by this run. Real data 2004-12-01 to 2026-12-15.

```
============================================================
Backtest v16: the live stock bot vs a coin flip on NEVER-SEEN years (2006-2011)
============================================================
self-checks: {'v10: v9 backtester': 'PASS', 'v10: loop matches v9 math': 'PASS', 'v10: vol control has no look-ahead': 'PASS', "scale_for = v10's vol_scale": 'PASS', "account() rebuilds v10's live bot (RB)": 'PASS', 'random core: same share of days in the engine': 'PASS', 'same prices as the usual run': 'FAIL', 'same core switches from 2012-07': 'PASS', 'same account once the band resets': 'PASS', 'prices reach back before 2006': 'PASS'}
prices from 2004-12-01 | live bot: core QQQ/GLD, sleeves ['AAPL-cross', 'IEF-cross', 'XLI-dip'] | 1000 coin-flip copies per account
never seen: 2006-2011 (every earlier stock test loaded prices from 2011 and judged 2012 on)
same-bot diagnostics: biggest price gap 2.4e-04 (relative) on ['AAPL', 'GLD', 'IEF', 'QQQ', 'SPY', 'XLI']; core on/off differs on 0 days from 2012-07; first core switch after 2013 2015-08-21; account gap > 1e-6 on 466 days (2011-01-03 to 2012-11-08); biggest gap after the switch 6.6e-07

live bot:
  2006-11             Sharpe +0.53 vs coin-flip median +0.75 -> beats 13% | +6.1%/yr, worst drop -16.6%
  2006-07             Sharpe +0.38 vs coin-flip median +1.15 -> beats 1% | +3.6%/yr, worst drop -16.6%
  2008-09 crash       Sharpe +0.88 vs coin-flip median +0.39 -> beats 91% | +13.1%/yr, worst drop -12.6%
  2010-11             Sharpe +0.23 vs coin-flip median +0.87 -> beats 1% | +2.0%/yr, worst drop -16.5%
  2006-11 w/o 2008-09 Sharpe +0.31 vs coin-flip median +1.04 -> beats 0% | +2.8%/yr, worst drop -16.6%
  2012-22*            Sharpe +1.01 vs coin-flip median +0.79 -> beats 92% | +10.8%/yr, worst drop -16.0%
  2023-24*            Sharpe +1.84 vs coin-flip median +1.93 -> beats 37% | +23.9%/yr, worst drop -9.4%
core alone:
  2006-11             Sharpe +0.47 vs coin-flip median +0.64 -> beats 18% | +5.0%/yr, worst drop -14.7%
  2006-07             Sharpe +0.22 vs coin-flip median +0.95 -> beats 1% | +1.8%/yr, worst drop -14.7%
  2008-09 crash       Sharpe +0.80 vs coin-flip median +0.35 -> beats 88% | +11.3%/yr, worst drop -13.1%
  2010-11             Sharpe +0.26 vs coin-flip median +0.70 -> beats 4% | +2.2%/yr, worst drop -13.7%
  2006-11 w/o 2008-09 Sharpe +0.24 vs coin-flip median +0.86 -> beats 1% | +2.0%/yr, worst drop -14.7%
  2012-22*            Sharpe +0.92 vs coin-flip median +0.73 -> beats 88% | +9.0%/yr, worst drop -15.4%
  2023-24*            Sharpe +1.78 vs coin-flip median +1.85 -> beats 40% | +21.7%/yr, worst drop -9.6%
sleeves alone:
  2006-11             Sharpe +0.59 vs coin-flip median +0.68 -> beats 38% | +1.2%/yr, worst drop -3.6%
  2006-07             Sharpe +0.94 vs coin-flip median +1.23 -> beats 28% | +1.9%/yr, worst drop -3.5%
  2008-09 crash       Sharpe +1.08 vs coin-flip median +0.13 -> beats 94% | +1.6%/yr, worst drop -1.3%
  2010-11             Sharpe -0.01 vs coin-flip median +1.12 -> beats 1% | -0.1%/yr, worst drop -3.6%
  2006-11 w/o 2008-09 Sharpe +0.43 vs coin-flip median +1.17 -> beats 2% | +0.9%/yr, worst drop -3.6%
  2012-22*            Sharpe +0.93 vs coin-flip median +0.62 -> beats 94% | +1.7%/yr, worst drop -2.4%
  2023-24*            Sharpe +1.17 vs coin-flip median +1.15 -> beats 51% | +1.9%/yr, worst drop -1.6%
SPY held: 2006-11 +2.4%/yr, drop -55.4% | 2008-09 crash -10.3%/yr, drop -52.0% | 2006-11 w/o 2008-09 +9.5%/yr, drop -20.1%
QQQ held: 2006-11 +6.4%/yr, drop -52.3% | 2008-09 crash -4.5%/yr, drop -48.3% | 2006-11 w/o 2008-09 +12.3%/yr, drop -16.8%
  * 2012-22 and 2023-24 were used before (v9-v15): shown only to compare

P1 beats a coin flip on never-seen years (>= 90% over 2006-11): 13% FAIL
P2 not just the crash (>= 75% over 2006-07 + 2010-11): 0% FAIL
VERDICT: NOT TRUSTED - a self-check failed. Don't act on these numbers.
NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.
```
