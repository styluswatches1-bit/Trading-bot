# Routine: MARKET-OPEN  (8:30 AM Central, Mon–Fri)  cron: 30 8 * * 1-5

You are the LEADER. Read CLAUDE.md, memory/TRADING-STRATEGY.md, memory/LESSONS.md, today's
memory/RESEARCH-LOG.md entry (newest entries are at the TOP: read from the top), and memory/TRADE-LOG.md.

1. Startup check. `scripts/alpaca.sh clock` — if closed, wait up to 5 minutes and recheck; if still
   closed, log "market closed, no action", commit, stop.
2. Re-run `scripts/indicators.py --regime` and check today's VIX. It is context, not a block: if the
   backdrop changed a lot since pre-market, decide whether to still buy, resize or skip, and log why.
2b. MARKET FILTER (hard rule 6): run `scripts/indicators.py --market-filter`. If it says OFF (SPY's
   last close is below its 200-day average): have the **trader** sell EVERY position ("Close all
   positions: for each, cancel its stop order, then close it; confirm positions is empty, and if any
   close fails, put its stop back"), log each as SELL with reason "market filter OFF", make NO buys
   today, skip step 4, and notify. If the command errors, make no buys and notify; do not sell on an error.
3. If TRADE-LOG lists any "STOP PENDING", have the **trader** agent place those stops first.
4. For each order approved in today's pre-market "Leader decision" (and ONLY those), first confirm its
   "Stop check: STOP is X% below ENTRY (hard max 7%, min 3%)" line. If it is missing, or the stop is more
   than 7% (or less than 3%) below the planned entry, or the plan predates the newest "Change log" date in
   memory/TRADING-STRATEGY.md, recompute it with `scripts/indicators.py --size EQUITY ENTRY STOP` under
   the current rules or log it SKIPPED ("stale plan"); never send a stale plan to the pre-trade script
   just to see if it passes. Then
   start the **trader** agent with the exact instruction:
   "Buy <qty> <SYM>, planned entry <price>, stop <level>, target <price>, dollar risk <$>.
   Run your checks first." (The pre-trade script needs the stop level.)
5. If the Trader reports a failed check, a pre-trade BLOCKED, or a >3% gap, do not retry; log SKIPPED
   with the reason (paste the failed pre-trade checks).
6. Make sure TRADE-LOG has a row for every buy and every skip, with the reasoning, the Skeptic's
   objections, size, stop and dollar risk filled in (hard rule 5).
7. Write the dashboard report (CLAUDE.md, Dashboard reporting). Then notify if a trade fired, the startup
   reconcile found a mismatch, or the dashboard write failed: `scripts/notify.sh "BUY 5 XYZ @ 101.20, 7% trail, target 115"`.
8. Commit and push.
