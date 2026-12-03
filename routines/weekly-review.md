# Routine: WEEKLY REVIEW  (4:00 PM Central, Fridays)  cron: 0 16 * * 5

You are the LEADER. This is where the team learns from its mistakes.
Read CLAUDE.md, memory/TRADING-STRATEGY.md, memory/LESSONS.md, memory/WEEKLY-REVIEW.md, and this
week's entries in memory/TRADE-LOG.md and memory/RESEARCH-LOG.md (RESEARCH-LOG is newest at the
TOP: this week's entries are the first ones).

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
8. Trial days: Day 1 = Thu 2026-12-03 (Dec 2 is the baseline only), Day 10 = Wed 2026-12-16. The Fri
   2026-12-04 review covers Days 1-2, Fri 2026-12-11 covers Days 3-7. If this is the Fri 2026-12-18
   review (Days 8-12, the first Friday after Day 10), also add "## Trial verdict" for the owner: results vs SPY,
   green-day rate, rules followed or broken, pre-trade BLOCKs and reconcile mismatches, biggest risks,
   and whether to keep paper trading longer, change the strategy, or stop. It MUST include:
   - "Is 2 weeks enough data?" — answer honestly with the counts: trading sessions so far and closed
     trades so far. ~10 sessions and a few trades cannot tell skill from luck, so the answer is no.
   - A recommendation to keep paper trading until at least 30 trading sessions (about 6 weeks) are
     logged, and the session count still to go, before real money is even discussed. Even then,
     going live is the owner's decision, never the team's.
   Do NOT recommend going live after only 2 weeks.
9. Write the dashboard report and the suggestions (CLAUDE.md, Dashboard reporting), then notify.
   Include the reconcile line if it found a mismatch this week, and any dashboard-write failure. Notify: `scripts/notify.sh "Week 1: +1.2% vs SPY +0.8%, 4/5 green, grade B. New lesson: ..."`.
10. Commit and push.
