# Rules bot reviews — prompt for scheduled Claude sessions

Claude reviews the rules bot; Claude never trades for it and never changes a rule without Wyatt's
OK. Every proposal goes to Wyatt (notify + the report file); approved changes are made by hand.

## Weekly (Friday after the close)
1. Read `rules/state/runs.log`, `trades.csv`, `state.json`, `outbox.md` for the week.
2. Report: runs that didn't happen (computer/Actions problems), every ALERT, any HALTED or PAUSE,
   orders that were rejected or didn't fill.
3. Fills vs backtest: for each trade this week, compare the fill price with that day's open from
   Alpaca bars. List any gap over 0.3% (slippage) and the total cost.
4. Fix only plumbing bugs (crashes, wrong file paths) with a commit and a test. Never change
   `rules/signals.py`, `rules/approved.json` or any risk number.
   The chart read (`rules/state/chart_reads.csv`, added 2026-12-10) is info only: you may say what it showed, but
   never suggest a rule from it without a backtest.
5. Write `rules/state/review-<YYYY-MM-DD>.md` and notify: "Rules bot week: <equity>, <P&L>, <alerts>".
   End the file with a `## Suggestions` section (the Flow dashboard shows it under the review): one `- ` line per
   suggestion you add to the monitor app this week (its title and the one-sentence change), or
   `- None this week: <why>`. Keep the rest of the review short and readable for a beginner.

## Monthly (first Friday of the month)
For each live sleeve: live trades so far, win rate, profit factor, and its worst losing streak,
next to its backtest numbers from the last v9 run. A sleeve is ON WATCH if its live profit factor is
under 1.0 after 10+ trades, and OUT (propose retiring it) if its live loss is worse than its
backtest's worst drop. Report which sleeves are fine, on watch, or out.

## Quarterly (first Friday of Jan/Apr/Jul/Oct)
Re-run the v9 backtest on GitHub (`gh workflow run rules-backtest-v9.yml -R styluswatches1-bit/Trading-bot`,
wait for it, then read `research/results/rules_v9_results.md`). Then propose: keep the core; swap the worst live sleeve for the best new sleeve on the bench ONLY if it
improves the account's return per drawdown. Wyatt approves by asking Claude to update
`rules/approved.json` with the new APPROVED JSON.
