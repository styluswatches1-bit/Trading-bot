# Rules bot change log

- 2026-12-07: rules bot built and made the stock bot; Claude agent stock bot retired to old-bot/.
- 2026-12-07: approved.json from Wyatt's first real v9 run (fingerprint eb7072e9ab, data to 2026-12-07).
  Core QQQ above 200-day else GLD (70%); one sleeve XLI-dip (10%, half size on volatile days).
  Locked 2025-now: account +11.2%/yr, max drop -18.9% | core alone +14.2%/yr, -26.0% | SPY +12.5%/yr, -19.8%.
  Bench (passed locked, not picked): QQQ-dip. Settings NOT tuned after seeing the locked test.
- 2026-12-08: added a third rule type, "cross" (Ray Fu video: 20-day average crosses above the 50-day = buy,
  20 below 50 = sell, plus the usual 8% stop). v9 backtest now tests it on "keeps going" ETFs and on AAPL
  (the video's stock, crossover only) through the same funnel, and prints a "video setup" line.
  approved.json NOT changed: the live bot trades it only if Wyatt's next real v9 run picks it.
- 2026-12-08: approved.json from the first GitHub v9 run (fingerprint 54a1f544f7, data to 2026-12-08); Wyatt approved
  ("whatever is best"). Core unchanged (QQQ above 200-day else GLD, 70%). Sleeves: AAPL-cross, IEF-cross (20/50
  crossover, from the Ray Fu video) + XLI-dip, 10% each, half size on volatile days.
  Locked 2025-now: account +12.2%/yr, max drop -18.9% | core alone +14.5%/yr, -26.0% | SPY +12.3%/yr, -19.8%.
  AAPL-cross locked +13.5% vs holding AAPL +46%. Caveat: AAPL was picked by the video after a strong run.
  Bench (passed locked, not picked): QQQ-dip. Settings NOT tuned after seeing the locked test.
- 2026-12-08: CORE VOLATILITY CONTROL switched on (Wyatt: "do what you want" after seeing the results). Backtest v10
  (research/backtest_v10_drawdown.py, results research/results/rules_v10_results.md) rebuilt the live bot from
  approved.json and tested 4 drop controls against rules fixed before running; only the volatility control passed.
  The core holds 70% x (asset's 1-year median 20-day volatility / its current 20-day volatility, max 1) and is only
  resized when the target moves 10%+ of the account. Banded result: 2012-22 +11.1%/yr, worst drop -16.1% (was +12.0%,
  -22.5%); 2023-24 +24.2%/yr, -9.9% (was +25.9%, -11.4%); 2025-now (already seen) +10.7%/yr, -16.3% (was +12.2%, -18.9%).
  About 12 core trades a year (was ~5). Lives in signals.py (CORE_VOL; None = off); approved.json unchanged.
  Still above the 10% real-money limit: put at most ~55% of real money in the bot.
- 2026-12-10: SPY yardstick (reporting only, Wyatt said go). Each night the bot saves SPY's close and its Discord
  message says what the starting $100k would be worth in plain SPY since Dec 7. Flow screen stock tab: dashed SPY
  line, worst drop bot vs SPY, and the goal (smaller drops than the market, not more profit). No trade or rule changed.
- 2026-12-10: bot-vs-SPY checkpoints (reporting only, Wyatt said go) at 3, 6 and 12 months after Dec 7 (first one
  Mar 8, 2027). Each says once on Discord: return and worst drop, bot vs SPY, and whether the goal (smaller drops than
  SPY) was met. Flow screen progress bar now counts days to the next check. No trade or rule changed.
- 2026-12-10: FILL CHECK (reporting only, Wyatt said "do all"). Each order saves the close the bot decided on; when it
  fills, the nightly message says how far the fill landed from that day's opening price (what the v9 backtest assumes,
  plus 0.05% a trade) and from the decision close (the overnight gap), and keeps running totals in state["fill_check"].
  If fills keep landing more than 0.05% worse than the open, the backtest is too optimistic. Note: the bot's bars are
  IEX prices, so the "open" can differ slightly from the official one. No trade or rule changed.
- 2026-12-10: RULE FREEZE until the first bot-vs-SPY check on 2027-03-08 (Wyatt said "do all"). See README.
