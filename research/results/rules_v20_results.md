# v20 up markets: buffer and dip fixes on 11 never-used markets, run 2026-12-15 18:42 UTC

Research only. rules/ is NOT changed by this run. Real index data from 1995.

```
============================================================
Backtest v20: can the bot beat a coin flip when the market is up?
============================================================
self-checks: ALL PASS
11 markets, data from 1995 | score = average index return per day held in UP years vs 1000 coin flips
pass: >= 75% in 7+ of 11 markets; nudged >= 75% in 6+; buffer keeps the drops (median worst drop no more than 3% worse than BASE)

market       years  up |  BASE BUF3% BUF2% BUF5% | DIP10  DIP5 DIP15 | dip trades/yr | biggest 1-day move
Canada          31  23 |    1%    3%    2%    5% |   67%   74%   80% | 19.7 | +14%
France          31  19 |   13%    3%    8%    3% |   78%   79%   84% | 18.7 | +14%
Switzerland     31  21 |    5%    3%    2%    5% |   32%   31%   21% | 18.3 | +11%
Netherlands     31  24 |    1%    0%    1%    1% |   72%   65%   77% | 19.6 | +12%
Spain           31  19 |   10%   14%    7%   12% |   42%   34%   34% | 17.1 | +16%
Australia       31  23 |    0%    0%    0%    0% |   54%   62%   46% | 20.2 | +11%
Brazil          31  20 |    3%    2%    2%    1% |   85%   83%   76% | 20.1 | +33%
Mexico          31  21 |   24%   24%   31%   24% |    3%    1%    2% | 18.7 | +15%
Korea           29  21 |   39%   46%   39%   21% |   21%   24%   22% | 16.5 | +18%
Taiwan          29  21 |    6%    3%    7%    1% |   18%   10%   21% | 18.3 | +11%
India           29  22 |    6%    8%    7%    7% |   17%   22%   28% | 19.1 | +17%
  (share of coin flips beaten in UP years; 75%+ counts)

BASE        up years: 0 of 11 markets at 75%+ | avg per day held +6.5 bp vs coin flip +8.1 bp | down years: 2 of 11 at 75%+
BUFFER 3%   up years: 0 of 11 markets at 75%+ | avg per day held +6.6 bp vs coin flip +8.1 bp | down years: 3 of 11 at 75%+
DIP RSI<10  up years: 2 of 11 markets at 75%+ | avg per day held +3.1 bp vs coin flip +3.6 bp | down years: 1 of 11 at 75%+
worst drops (account, median across markets): BASE -27.1%, BUFFER 3% -27.6% (gap -1.2%)
dip sleeve at 30%, yearly return in up years (median across markets): +0.7%

FIX 1 BUFFER: (1) 0 of 11 FAIL | (2) nudged 0/0 FAIL | (3) drops PASS
FIX 2 DIP:    (1) 2 of 11 FAIL | (2) nudged 2/4 FAIL
VERDICT: neither fix beat a coin flip in up markets. The up-market lag is the price of the crash protection; the only lever left is how much money is in the market, which also sets the drops.
NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.
```
