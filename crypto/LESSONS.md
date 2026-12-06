# Crypto bot lessons

Written by the Friday review (crypto/REVIEW.md). Newest week at the top of each section.
A lesson becomes a settings change only after it shows up 2 weeks in a row.

## Active lessons
Week of 2026-12-04 (first review; the bot started 2026-12-03, so this is ~1 day of trading):
- **Rejections are working** (seen 1 week in a row). 31 coins rejected for "pool too small":
  13 died/rugged, 9 more fell 50%+, only 1 rose 50%+, median -25% after rejection. The 2 coins hit by
  "insider wallet network" (OPCAT -72%, JUP -5%) did not do well either. Points to: no change; keep the
  rug checks as they are.
- **Pool-size rule blocks almost every buy signal** (seen 1 week in a row). Funnel: 3,169 coin checks ->
  51 with a buy signal -> 49 blocked by the Rug Checker -> 2 bought. Of 48 reject rows, 43 were
  "pool too small" (16 had a $0 / missing pool, 11 were $15k-$25k, the rest $7k-$15k) and 36 were also
  "too new". The signal filter itself skipped coins mostly for "not rising" (2,081), "low volume"
  (2,072) and "sellers winning" (1,794). Points to: nothing I may change (MIN_LIQUIDITY_USD is already at
  its $25k floor and is a rug rule); the evidence above says the rule is saving money, not costing it.
- **Stop-loss can fill far past -15%** (watching: 1 example). BRUH was bought 15:00 UTC and sold the next
  run at -48.6% (stop is -15%), costing $0.98, almost 5% of the wallet. The 30-second watcher was added
  after this; check next week whether any stop fills below about -20%. Points to: not a setting
  (STOP_LOSS_PCT would not have helped a gap); watch the watcher.
- **Take profit at +60%** (watching: 1 example). VIDA hit +61.2% and was sold at +60.2% ($+1.22). Not yet
  known what it did after; check in next week's data whether coins kept running past the take profit.

## Settings changes (change log)
| Date | Setting | Before -> After | Lesson and evidence | Check again on |
|------|---------|-----------------|---------------------|----------------|
| 2026-12-04 | none | - | First review: no lesson has 2 weeks of evidence yet | - |
| 2026-12-04 | Code (bot.py), by Wyatt's request, not a tuning change | Small-pool / too-new coins were buy signals that filled the Rug Checker's 10 checks per run -> now skipped before ranking (same $25k / 2h limits; Rug Checker unchanged) | "Pool-size rule blocks almost every buy signal": 43 of 49 rug rejects were pool too small, and those coins mostly collapsed, so the rule stays and the waste goes | 2026-12-18 |
| 2026-12-05 | Code (learning.py, REVIEW.md), Wyatt-approved suggestion 2026-12-04-crypto-2, not a tuning change | weekly_data.md built only by the bot Friday afternoon -> the review rebuilds it first with `python3 -m crypto.learning weekly` (read-only for state; no trading, rug-check, money-limit or mode change) | weekly_data.md still showed VIDA open after it had sold before the review | 2026-12-11 |
| 2026-12-06 | MAX_OPEN_POSITIONS (config.py), by Wyatt's request, not a tuning change | 3 -> 5 coins at once ($2 per coin, $5 daily loss limit and $10 kill switch unchanged; paper mode) | Bot sat at the 3-coin max from 06:58 UTC Dec 6 with $15 of $21 idle in cash, skipping every buy | 2026-12-11 (Friday review: keep 5, or go higher?) |

## Suggestions for Wyatt (things the review is not allowed to change)
- 2026-12-04: Keep the $25k pool-size rule. It blocked 43 of 49 rug-checker rejects this week, but those
  coins mostly collapsed (median -25%, 22 of 31 died or fell 50%+, 1 rose 50%+). Fewer trades is the
  price of that, and it looks worth paying.
- 2026-12-04: JUP (on the watchlist as a "bigger coin") was rejected twice for insider wallet network /
  one wallet 24.8% / top 10 hold 64.6%. Its scouted pool had ~$458k liquidity, under the $1M needed for the
  big-coin exemption, so the exemption never applied. If you want watchlist coins like JUP to be buyable,
  the exemption could look at the coin's total liquidity instead of one pool's. That is a rug-rule code
  change only you can approve; I did not change anything.
- 2026-12-04: weekly_data.md was built before VIDA was sold (it still shows VIDA open). Building it a bit
  later on Friday, or rebuilding it right before the review, would give the review the full week.

## Weekly grades
- 2026-12-04: Grade C. Wallet $20.23 (start $20.00, +1.2%). Week $+0.23. 2 closed trades, 1 win.
  Only ~1 day of data; one stop filled at -48.6%.
