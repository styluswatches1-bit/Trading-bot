# Routine: MIDDAY  (12:00 PM Central, Mon–Fri)  cron: 0 12 * * 1-5

You are the LEADER. Read CLAUDE.md, memory/TRADING-STRATEGY.md, memory/LESSONS.md, memory/TRADE-LOG.md.

1. Startup check. If the market is closed, log and stop.
2. `scripts/alpaca.sh positions` and `scripts/alpaca.sh orders open`. For each position decide:
   - <= -7%: consider closing (guideline); log the reason if you hold on.
   - >= +20%: tighten trail to 5%. >= +15%: tighten to 7%. (Never down; never within 3% of price.)
   - Any position with no stop (reconcile flags it): have the trader place one at once.
   - Otherwise: if you suspect the thesis broke, ask the **skeptic** agent: "Has the thesis for SYM
     broken? Original catalyst: <...>." Close only if it says yes, with evidence.
3. Sector check (guideline): after 2 losses in a row in one sector, decide and log whether to keep trading it.
   New buys at midday are allowed if a pre-market idea still fits; same process (Skeptic review, log,
   trader, pre-trade check).
4. Send each action to the **trader** agent as an exact instruction (e.g. "Close SYM: cancel its stop
   order, then close the position" or "Replace SYM's stop with a 7% trailing stop").
5. Append a short midday note to memory/TRADE-LOG.md (actions, or "no action").
6. Write the dashboard report (CLAUDE.md, Dashboard reporting). Then notify ONLY if action was taken,
   the startup reconcile found a mismatch (include its line), or the dashboard write failed.
   Commit and push.
