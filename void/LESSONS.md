# VOID bot lessons

Written by the weekly review (`void/REVIEW.md`). Newest first in each section.

## Active lessons
- **Too early to judge** (seen 1 week in a row): the bot has only run since 2026-12-04 17:52 UTC (~6.7 hours,
  17 runs, no gaps over 1 hour). 1 trade so far. Nothing here is a pattern yet.
- **Max hold cuts trades** (watching, 1 example; seen 1 week in a row): CBUCKS (score 85, $190K pool,
  59 days old, bought at +6.8% 5m rise) drifted -5.8% in price and sold at the 120-minute limit for -$3.85
  (-7.7% after fees and price impact). One example is not a pattern.
- **Safety rules working** (seen 1 week in a row): of 64,947 coin checks that did not lead to a buy,
  29,035 (45%) were "do not buy" (mint/freeze enabled or safety score under 35) and 2,323 more had a
  safety score under 78. Keep these rules as they are.
- **5m rise is the main gate for safe coins** (watching; seen 1 week in a row): "5m rise too small"
  blocked 29,566 checks (46%), "5m rise too big" 987, "old price" 3,036. Counts are repeat checks of the
  same coins every 2 minutes, not unique coins. The bot still bought at a pace of about 3-4 a day, so
  this is not a "too few buys" problem yet.

## Suggestions for Wyatt
- 2026-12-04: none. One trade in under a day is not enough evidence for any change.

## Rule changes
- 2026-12-05: Wyatt switched the entry rule to "buy the dip" (5m change -10% to -25%; dropped "more
  buyers than sellers"); same safety checks and exits; self-learning OFF until the ~2027-01-05 recheck.
  Why: `void/BACKTEST.md`. Trades before this are the old "momentum" rule (`rule` field in the log).
- 2026-12-04: no learning changes yet (`learn.hist` empty; learning needs 20 closed trades, 1 so far).
  No approved change applied (`ruleChangeApplied` not set).
- 2026-12-04: rules started fresh at the app's defaults (see `void/config.py` RULES).
- 2026-12-05: Wyatt turned self-learning back ON (`LEARNING = True`); first review after 20 closed bot trades.

## Weekly grades
- 2026-12-04: Grade C (incomplete week: ~7 hours of running) | equity $996.15 | week -$3.85 | 1 trade | 0 wins
