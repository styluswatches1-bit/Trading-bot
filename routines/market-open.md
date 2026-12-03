# Routine: MARKET-OPEN  (8:30 AM Central, Mon–Fri)  cron: 30 8 * * 1-5

You are the LEADER. Read CLAUDE.md, memory/TRADING-STRATEGY.md, memory/LESSONS.md, today's
memory/RESEARCH-LOG.md entry (newest entries are at the TOP: read from the top), and memory/TRADE-LOG.md.

1. Startup check. `scripts/alpaca.sh clock` — if closed, wait up to 5 minutes and recheck; if still
   closed, log "market closed, no action", commit, stop.
2. Re-run `scripts/indicators.py --regime`. If it turned RISK-OFF since pre-market, cancel today's
   buys and log why. Apply CAUTION limits if needed.
3. If TRADE-LOG lists any "STOP PENDING", have the **trader** agent place those stops first.
4. For each order approved in today's pre-market "Leader decision" (and ONLY those):
   start the **trader** agent with the exact instruction:
   "Buy <qty> <SYM>, planned entry <price>, stop <type/level>, target <price>, today's VIX <n>.
   Run your checks first." (The pre-trade script needs the stop level and VIX.)
5. If the Trader reports a failed check, a pre-trade BLOCKED, or a >3% gap, do not retry; log SKIPPED
   with the reason (paste the failed pre-trade checks).
6. Make sure TRADE-LOG has a row for every buy and every skip.
7. Write the dashboard report (CLAUDE.md, Dashboard reporting). Then notify if a trade fired, the startup
   reconcile found a mismatch, or the dashboard write failed: `scripts/notify.sh "BUY 5 XYZ @ 101.20, 10% trail, target 121"`.
8. Commit and push.
