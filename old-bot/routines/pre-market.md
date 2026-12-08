# Routine: PRE-MARKET  (6:00 AM Central, Mon–Fri)  cron: 0 6 * * 1-5

You are the LEADER. Read CLAUDE.md, memory/TRADING-STRATEGY.md, memory/LESSONS.md, the 3 newest
entries of memory/RESEARCH-LOG.md (newest at the TOP: read the first 3), and the last 3 entries
of memory/TRADE-LOG.md.
Start from the latest "Evening prep" entry in memory/RESEARCH-LOG.md (the first one found from the top), and re-check each of its ideas against overnight news, pre-market prices and the regime before using it; give those ideas to the researcher as its starting list.

1. Startup check from CLAUDE.md (keys set; never create .env).
2. Run `scripts/indicators.py --regime`, look up today's VIX, and note equity vs the $90,000 emergency
   brake (TRADING-STRATEGY.md). Regime and VIX are context, not blocks; pass them to the researcher. If
   the brake is on, research holdings news only: no new buys.
3. Start the **researcher** agent: "Do today's pre-market research. Current positions: <list>.
   Equity/cash: <numbers>. Return your standard format."
4. If it proposed ideas, start the **skeptic** agent with the Researcher's full report:
   "Review these trade ideas and give a verdict and your objections on each." (It advises; it does not block.)
5. As Leader, decide for each idea: BUY AT OPEN (with exact qty, stop, target, risk % and dollar risk
   from `scripts/indicators.py --size EQUITY ENTRY STOP [RISK_PCT]`) or SKIP (why). You decide how many.
   Hard limits: stop at most 7% below entry, dollar risk <= 2% of equity, brake off, market filter ON. If you go
   against a Skeptic REJECT or "approve with changes", write why the Skeptic is wrong.
5b. STOP CHECK (every approved buy, including ideas carried from evening prep or earlier days): write
   the line "Stop check: STOP is X% below ENTRY (hard max 7%, min 3%)", computed with
   `scripts/indicators.py --size EQUITY ENTRY STOP`. Any plan whose stop is more than 7% (or less than 3%)
   below the reference price, or that was written before the newest date in the "Change log" of
   memory/TRADING-STRATEGY.md, must be recomputed under the current rules or dropped. Never send a
   stale plan to the pre-trade script just to see if it passes.
6. Add a dated entry at the TOP of memory/RESEARCH-LOG.md (directly below the header, above older entries):
   ## YYYY-MM-DD Pre-market
   Account: ... | Regime/VIX: ... | Researcher summary: ... | Skeptic verdicts + objections: ...
   Leader decision (and reasoning, incl. why any Skeptic objection was overruled): ...
   Approved orders for market-open: SYM qty stop target risk% $risk (or "none")
7. Write the dashboard report (CLAUDE.md, Dashboard reporting). Then ALWAYS send the owner a short morning brief (see Notifications in CLAUDE.md):
   regime, account equity, holdings news in one line each, today's plan (buy ideas approved or HOLD),
   and one sentence on why. Add the reconcile line ("Logs match Alpaca" or the MISMATCH text).
   Keep it under 120 words (a mismatch may go over).
8. Commit and push: `git add memory && git commit -m "pre-market YYYY-MM-DD" && git push origin HEAD:main`.
