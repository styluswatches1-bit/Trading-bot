# Ideas backlog

Ideas the owner (Wyatt) picks up from videos, articles or his own thinking. They are NOT rules and the
bot never acts on them. During the paper trial (through Fri 2026-12-18) nothing here changes the
strategy, so the trial data stays clean. After the trial, each idea gets backtested in Colab first and
is added only if it holds up.

The weekly review adds dated evidence lines under an idea when the week's trades say something about it.

Format:
## <short idea name> (added YYYY-MM-DD, source)
- Idea: what to change and why
- Evidence: (filled in by weekly reviews)

---

## Shorter exits for upgrade buys (added 2026-12-03, Wyatt's Colab backtest)
- Idea: replace the 10% trailing stop with either a 7% trailing stop or "sell after 20 trading days"
  (keeping the 9% starting stop).
- Evidence (research/upgrade_strategy_backtest.ipynb, S&P 500 upgrades, $100k, 1% risk, upgrade + above
  20/50/200-day average):
  - Current (9% stop -> 10% trail): +36.7% (2015-20), +61.1% (2021-now); max drawdown -19.9% / -29.2%.
  - 7% trailing: +62.6% / +97.2%; drawdown -17.9% / -16.9%.
  - 20-day hold: +75.1% / +134.4%; drawdown -22.7% / -21.7%.
  - SPY: +104.6% / +116.0%. Buying the same stocks on RANDOM days (best of 5) did +124.6% / +91.3%
    for the current rules, +106.8% / +82.4% for 7% trailing, +103.7% / +107.7% for the 20-day hold.
  - Did NOT pass the pre-set "proven better" bar (failed the random-days check in 2015-20; 20-day hold
    also had a deeper 2015-20 drawdown). Main lesson: analyst upgrades alone showed no clear edge over
    random days, nothing beat SPY in both periods, and every version's drawdown was far past 10%.
- Next: after the trial, re-test with a market filter (no buys when SPY is below its 200-day average)
  to see if it cuts drawdowns toward the 10% limit.
