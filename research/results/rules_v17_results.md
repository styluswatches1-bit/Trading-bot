# v17 every pre-set idea on never-seen years (2006-2011), run 2026-12-15 18:05 UTC

Research only. rules/ is NOT changed by this run. Real data 2004-12-01 to 2026-12-15.

```
============================================================
Backtest v17: every idea fixed in advance, once, on NEVER-SEEN years (2006-2011)
============================================================
self-checks: {'v10: v9 backtester': 'PASS', 'v10: loop matches v9 math': 'PASS', 'v10: vol control has no look-ahead': 'PASS', "scale_for = v10's vol_scale": 'PASS', "account() rebuilds v10's live bot (RB)": 'PASS', 'random core: same share of days in the engine': 'PASS', 'full-size sleeves have the live trades': 'PASS', 'sector rotation uses no future prices': 'PASS'}
prices from 2004-12-01 | never seen: 2006-2011 | 1000 coin-flip copies per idea (500 per nudge)
PROMISING bar: >= 97.5% over 2006-11, >= 90% without 2008-09, nudged >= 90% over 2006-11

live bot (reference)       2006-11 beats 13% | 2006-11 w/o 2008-09 beats 0% | 2008-09 crash beats 93% | 2006-11 +6.1%/yr, worst drop -16.7%
monthly switch             2006-11 beats 1% | 2006-11 w/o 2008-09 beats 0% | 2008-09 crash beats 41% | 2006-11 +3.3%/yr, worst drop -27.7%
    nudged every 15 days: 2006-11 beats 1%, without the crash 0%
    nudged every 30 days: 2006-11 beats 1%, without the crash 2%
    -> 2006-11 FAIL | without the crash FAIL | nudged FAIL
100-day core               2006-11 beats 47% | 2006-11 w/o 2008-09 beats 1% | 2008-09 crash beats 98% | 2006-11 +8.5%/yr, worst drop -14.9%
    nudged 150-day: 2006-11 beats 16%, without the crash 0%
    nudged 100-day exponential: 2006-11 beats 59%, without the crash 1%
    -> 2006-11 FAIL | without the crash FAIL | nudged FAIL
account brake              2006-11 beats 5% | 2006-11 w/o 2008-09 beats 0% | 2008-09 crash beats 80% | 2006-11 +2.5%/yr, worst drop -12.8%
    nudged brake at 4%: 2006-11 beats 6%, without the crash 0%
    nudged brake at 6%: 2006-11 beats 5%, without the crash 0%
    -> 2006-11 FAIL | without the crash FAIL | nudged FAIL
half size off              2006-11 beats 25% | 2006-11 w/o 2008-09 beats 0% | 2008-09 crash beats 94% | 2006-11 +7.7%/yr, worst drop -17.3%
    -> 2006-11 FAIL | without the crash FAIL | nudged PASS (none)
turn of month (sleeve)     2006-11 beats 42% | 2006-11 w/o 2008-09 beats 64% | 2008-09 crash beats 24% | 2006-11 -0.4%/yr, worst drop -8.2%
    nudged 3 days: 2006-11 beats 54%, without the crash 47%
    nudged 5 days: 2006-11 beats 48%, without the crash 66%
    -> 2006-11 FAIL | without the crash FAIL | nudged FAIL
sector rotation (sleeve)   2006-11 beats 48% | 2006-11 w/o 2008-09 beats 63% | 2008-09 crash beats 29% | 2006-11 +1.8%/yr, worst drop -8.1%
    nudged 3-month gain: 2006-11 beats 57%, without the crash 87%
    nudged 12-month gain: 2006-11 beats 14%, without the crash 7%
    -> 2006-11 FAIL | without the crash FAIL | nudged FAIL
pre-holiday (sleeve)       2006-11 beats 30% | 2006-11 w/o 2008-09 beats 32% | 2008-09 crash beats 30% | 2006-11 -0.6%/yr, worst drop -4.6%
    nudged day before too: 2006-11 beats 35%, without the crash 59%
    nudged day after too: 2006-11 beats 49%, without the crash 69%
    -> 2006-11 FAIL | without the crash FAIL | nudged FAIL
Halloween (sleeve)         2006-11 beats 97% | 2006-11 w/o 2008-09 beats 98% | 2008-09 crash beats 64% | 2006-11 +1.8%/yr, worst drop -11.7%
    nudged from October: 2006-11 beats 90%, without the crash 100%
    nudged to June: 2006-11 beats 94%, without the crash 79%
    -> 2006-11 FAIL | without the crash PASS | nudged PASS

LUCK: a no-edge copy passes the first two bars 1.3% of the time on average; chance that at least one of the 8 ideas passes by luck alone: 10%.
PROMISING ON NEVER-SEEN YEARS: none of the 8 ideas. The clean history is used up; the next evidence is the paper trial.
NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.
```
