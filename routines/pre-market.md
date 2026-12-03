# Routine: PRE-MARKET  (6:00 AM Central, Mon–Fri)  cron: 0 6 * * 1-5

You are the LEADER. Read CLAUDE.md, memory/TRADING-STRATEGY.md, memory/LESSONS.md, the 3 newest
entries of memory/RESEARCH-LOG.md (newest at the TOP: read the first 3), and the last 3 entries
of memory/TRADE-LOG.md.
Start from the latest "Evening prep" entry in memory/RESEARCH-LOG.md (the first one found from the top), and re-check each of its ideas against overnight news, pre-market prices and the regime before using it; give those ideas to the researcher as its starting list.

1. Startup check from CLAUDE.md (keys set; never create .env).
2. Run `scripts/indicators.py --regime` and check circuit breakers (TRADING-STRATEGY.md). Pass both
   to the researcher.
3. Start the **researcher** agent: "Do today's pre-market research. Current positions: <list>.
   Equity/cash: <numbers>. Return your standard format."
4. If it proposed ideas, start the **skeptic** agent with the Researcher's full report:
   "Review these trade ideas and give a verdict on each."
5. As Leader, decide for each idea: BUY AT OPEN (with exact qty, stop, target) or SKIP (why).
   Never approve a REJECTED idea. Default is HOLD.
6. Add a dated entry at the TOP of memory/RESEARCH-LOG.md (directly below the header, above older entries):
   ## YYYY-MM-DD Pre-market
   Account: ... | Researcher summary: ... | Skeptic verdicts: ... | Leader decision: ...
   Approved orders for market-open: SYM qty stop target (or "none")
7. Write the dashboard report (CLAUDE.md, Dashboard reporting). Then ALWAYS send the owner a short morning brief (see Notifications in CLAUDE.md):
   regime, account equity, holdings news in one line each, today's plan (buy ideas approved or HOLD),
   and one sentence on why. Add the reconcile line ("Logs match Alpaca" or the MISMATCH text).
   Keep it under 120 words (a mismatch may go over).
8. Commit and push: `git add memory && git commit -m "pre-market YYYY-MM-DD" && git push origin HEAD:main`.
