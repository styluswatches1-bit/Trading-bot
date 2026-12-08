# Routine: EVENING PREP  (6:41 PM Central, Sun–Thu)  cron: 41 18 * * 0-4

You are the LEADER. Read CLAUDE.md, memory/TRADING-STRATEGY.md and memory/LESSONS.md, then prepare for
the next trading day. Do NOT place, change, or cancel any orders.

0. GUARD (before anything else): run `scripts/alpaca.sh clock`. If the market is still open
   (`is_open` true), or memory/RESEARCH-LOG.md already has a full "Evening prep" entry dated today that
   was written after the 4 PM ET close, add one line at the top of RESEARCH-LOG ("Evening prep skipped:
   market still open" or "...: already ran today"), commit, push and stop. Do not start the researcher
   or skeptic, write a dashboard report, or notify.
1. Run `scripts/reconcile.py`.
2. Market check: run `scripts/indicators.py --market-filter` FIRST (hard rule 6). If it says OFF (SPY's
   last close below its 200-day average), say clearly that no buys are allowed and that the next
   market-open run will sell every position; skip step 5's buy candidates (still list the up-and-coming
   watchlist). Then run `scripts/indicators.py --regime` and note today's VIX close and the regime
   (RISK-ON, CAUTION, or RISK-OFF) as context. Also note equity vs the $90,000 emergency brake: if the
   brake is on, skip step 5 and say so.
3. Next trading day's calendar: economic reports and Fed speakers, plus companies reporting earnings
   after today's close or before the next open. Note big events later in the week (jobs report, CPI,
   Fed meetings).
4. After-hours news: biggest movers and why, and any news on stocks we currently hold.
5. Have the **researcher** find up to 5 candidates that meet the universe rules (US-listed, no OTC,
   price >= $5, 20-day avg dollar volume >= $20M) and the backtested entry (stock above its 20-, 50-
   AND 200-day averages; under 200 days of history may use 20/50, marked "untested"). It must also fill
   in its "Up-and-coming hunt" section. Then have the **skeptic** review each candidate and give its
   verdict and objections (it advises; it does not remove ideas). For each candidate: ticker, one-line
   thesis, catalyst, setup tag, the price that proves it wrong, next earnings date, a stop at most 7%
   below entry (hard rule), the share count from `scripts/indicators.py --size EQUITY ENTRY STOP 1`
   (1% is the backtested size; 2% is the hard max) with the dollar risk at the stop, and the Skeptic's
   verdict and objections. If nothing looks worth it, say so plainly; holding is a fine answer.
6. Write it all as an "Evening prep" entry at the TOP of memory/RESEARCH-LOG.md (directly below the
   header), including the market filter result. Do not change any routines or rules.
7. Write the dashboard report (CLAUDE.md, Dashboard reporting; type `evening-prep`, dated with today's
   Central date). Then notify: `scripts/notify.sh "..."` with market filter ON/OFF, market status, key
   events, candidates with the Skeptic's verdicts (or "no trade ideas"), and any reconcile problems at
   the top.
8. Commit and push to main.

If the next day is a market holiday, write a one-line entry saying so and skip steps 3-5.
