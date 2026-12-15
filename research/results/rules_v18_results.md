# v18 core rule through depressions (S&P 500, 1928-2005), run 2026-12-15 18:02 UTC

Research only. rules/ is NOT changed by this run. Real data 1927-12-30 to 2005-12-30.

```
============================================================
Backtest v18: the core rule through depressions (S&P 500, 1928-2005)
============================================================
self-checks: {'loop matches vector math (no band, no vol control)': 'PASS', 'no look-ahead (cutting the prices at a day changes nothing that day)': 'PASS', 'data has the Depression (index fell > 80% 1929-32)': 'PASS', 'data reaches 2005': 'PASS', 'coin flip keeps the days in the market': 'PASS'}
S&P 500 index 1927-12-30 to 2005-12-30 (19586 days) | in the market 65% of days, 227 in-market stretches | Depression drop in the data -86% | 1000 coin-flip copies
price-only (no dividends, no interest) for the rule, its coin flips and buy-and-hold alike

window                     rule Sharpe  coin flip  beats |             rule |         S&P held
DOWN (4 windows)                 +0.05      -0.19    97% |  +0.1%/yr   -37% |  -6.1%/yr   -92%
NORMAL (other years)             +0.81      +0.64    98% |  +6.4%/yr   -21% | +13.3%/yr   -34%
WHOLE 1928-2005                  +0.54      +0.27   100% |  +3.9%/yr   -35% |  +5.3%/yr   -86%
1929-32 Great Depression         -0.23      -0.56    82% |  -3.1%/yr   -24% | -27.7%/yr   -86%
1937-42 slump + war              -0.17      -0.20    56% |  -1.7%/yr   -24% |  -8.6%/yr   -60%
1966-82 flat, 1970s              +0.52      +0.18    97% |  +2.6%/yr   -11% |  +2.4%/yr   -48%
2000-02 dot-com bust             -0.92      -0.75    19% |  -5.6%/yr   -16% | -14.6%/yr   -49%
  (rule / S&P held: yearly return, then worst drop; the rule holds 70% at most, the rest in cash)

P1 depressions and long down markets (>= 90%): 97% PASS
P2 normal years (>= 75%): 98% PASS
P3 whole 1928-2005 (>= 90%): 100% PASS
VERDICT: the core rule beat a coin flip in depressions AND in normal years.
NOTE: research only, and not the live bot (index not QQQ, cash not gold, no sleeves). rules/ is unchanged.
```
