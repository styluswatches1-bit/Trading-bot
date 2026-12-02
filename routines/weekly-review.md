# Routine: WEEKLY REVIEW  (4:00 PM Central, Fridays)  cron: 0 16 * * 5

You are the LEADER. This is where the team learns from its mistakes.
Read CLAUDE.md, memory/TRADING-STRATEGY.md, memory/LESSONS.md, memory/WEEKLY-REVIEW.md, and this
week's entries in memory/TRADE-LOG.md and memory/RESEARCH-LOG.md.

1. Startup check. `scripts/alpaca.sh history 1W` and `scripts/alpaca.sh bars SPY 6`.
2. Compute: week return %, SPY return % (benchmark), green days out of 5, trades, win rate of closed
   trades, average win vs average loss, skipped ideas and how they did since, results by setup tag
   (which kinds of trades work for us), and how many days were spent in each regime.
3. Start the **skeptic** agent: "Audit this week's decisions. Files: memory/TRADE-LOG.md,
   memory/RESEARCH-LOG.md. Week: <dates>." Don't grade yourself without the Skeptic's audit:
   it hasn't seen your reasoning, so it catches what you'd excuse.
4. Grade the week A–F. Breaking any rule = D or lower, even if the week made money.
   Beating SPY with fewer red days = good.
5. Update memory/LESSONS.md:
   - Add 1–3 new specific lessons from the audit (status: testing).
   - A lesson seen in 2 weeks → status: confirmed. A lesson that didn't help → dropped.
6. Strategy changes: only from a CONFIRMED lesson. Change at most one rule per week, never loosen a
   risk limit, and add a dated line to the Change log in memory/TRADING-STRATEGY.md.
7. Append to memory/WEEKLY-REVIEW.md: stats, Skeptic audit summary, grade, lessons, any rule change.
8. If this is the end of trial week 2, also add "## Trial verdict" for the owner: results vs SPY,
   green-day rate, rules followed or broken, biggest risks, and whether to keep paper trading longer,
   change the strategy, or stop. Do NOT recommend going live after only 2 weeks; that's too little data.
9. Notify: `scripts/notify.sh "Week 1: +1.2% vs SPY +0.8%, 4/5 green, grade B. New lesson: ..."`.
10. Commit and push.
