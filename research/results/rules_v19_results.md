# v19 core rule in other countries' long bear markets, run 2026-12-15 18:07 UTC

Research only. rules/ is NOT changed by this run. Real index data to 2011.

```
============================================================
Backtest v19: the core rule in other countries' long bear markets
============================================================
self-checks: {'Japan: loop = vector math': 'PASS', 'Japan: no look-ahead': 'PASS', 'Japan: enough history': 'PASS', 'Germany: loop = vector math': 'PASS', 'Germany: no look-ahead': 'PASS', 'Germany: enough history': 'PASS', 'UK: loop = vector math': 'PASS', 'UK: no look-ahead': 'PASS', 'UK: enough history': 'PASS', 'Hong Kong: loop = vector math': 'PASS', 'Hong Kong: no look-ahead': 'PASS', 'Hong Kong: enough history': 'PASS'}
price-only (no dividends, no interest) for the rule, its coin flips and buy-and-hold alike; data through 2011

market / window                      rule   flip  beats |            rule |      index held
Japan (from 1965-01-05, in the market 61% of days)
  DOWN                              +0.04  -0.28    97% |  +0.1%/yr  -22% |  -9.7%/yr  -86%
  NORMAL                            +0.76  +0.60    88% |  +5.4%/yr  -19% | +12.0%/yr  -38%
  1990-2003 lost decade             -0.02  -0.27    91% |  -0.4%/yr  -22% |  -8.9%/yr  -80%
  2008-09 world crash               +0.52  -0.43    89% |  +3.3%/yr  -10% | -15.3%/yr  -52%
Germany (from 1987-12-30, in the market 67% of days)
  DOWN                              +0.42  -0.29    99% |  +3.2%/yr  -12% | -12.3%/yr  -77%
  NORMAL                            +0.76  +0.69    70% |  +7.0%/yr  -22% | +14.3%/yr  -38%
  2000-03 dot-com bust              +0.45  -0.33    98% |  +3.5%/yr  -12% | -12.1%/yr  -73%
  2008-09 world crash               +0.37  -0.29    85% |  +2.7%/yr  -10% | -12.7%/yr  -54%
UK (from 1984-01-03, in the market 67% of days)
  DOWN                              -0.37  -0.36    48% |  -2.5%/yr  -26% |  -8.7%/yr  -64%
  NORMAL                            +0.46  +0.58    17% |  +3.1%/yr  -20% | +10.1%/yr  -36%
  2000-03 dot-com bust              -0.86  -0.55    10% |  -4.8%/yr  -23% |  -9.3%/yr  -52%
  2008-09 world crash               +0.37  -0.09    84% |  +2.4%/yr  -13% |  -7.4%/yr  -46%
Hong Kong (from 1986-12-31, in the market 66% of days)
  DOWN                              +0.18  -0.15    93% |  +1.3%/yr  -21% | -10.1%/yr  -83%
  NORMAL                            +0.99  +0.86    81% | +10.3%/yr  -19% | +19.9%/yr  -43%
  1997-98 Asian crisis              -0.03  -0.35    75% |  -0.7%/yr  -12% | -14.1%/yr  -60%
  2000-03 dot-com bust              +0.26  -0.25    91% |  +1.9%/yr  -15% |  -7.5%/yr  -54%
  2008-09 world crash               +0.25  +0.10    65% |  +2.2%/yr  -14% | -11.2%/yr  -60%
  (rule / flip: Sharpe; rule / index held: yearly return, then worst drop; the rule holds 70% at most)

P1 long down markets (>= 90% in 3+ of 4): 3 of 4 PASS
P2 normal years (>= 75% in 3+ of 4): 2 of 4 FAIL
VERDICT: outside the US, the core rule beat a coin flip in long bear markets but not in normal years: crash insurance.
NOTE: research only, and not the live bot (index not QQQ, cash not gold, no sleeves). rules/ is unchanged.
```
