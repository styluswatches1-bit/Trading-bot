# Routine: WEEKLY REVIEW  (4:00 PM Central, Fridays)  cron: 0 16 * * 5

You are the LEADER. This is where the team learns from its mistakes.
Read CLAUDE.md, memory/TRADING-STRATEGY.md, memory/LESSONS.md, memory/WEEKLY-REVIEW.md, and this
week's entries in memory/TRADE-LOG.md and memory/RESEARCH-LOG.md (RESEARCH-LOG is newest at the
TOP: this week's entries are the first ones).

1. Startup check. `scripts/alpaca.sh history 1W` and `scripts/alpaca.sh bars SPY 6`.
2. Compute: week return %, SPY return % (benchmark), green days out of 5, trades, win rate of closed
   trades, average win vs average loss, skipped ideas and how they did since, results by setup tag
   (which kinds of trades work for us; always compare `up-and-coming` trades and skipped up-and-coming
   names with big-name ones), how many days were spent in each regime, max drawdown,
   largest single-trade loss, average dollar risk per trade, and the most positions / exposure held.
   Also average slippage (fill vs planned price, from the TRADE-LOG Reason column) on entries, exits and
   stop hits, and what it cost in dollars this week: backtests ignore this cost, so it must be measured.
   Also read memory/IDEAS-BACKLOG.md: for any owner idea this week's trades or skipped ideas say something
   about, add one line of evidence under it. Never apply a backlog idea; at most turn one into a dashboard
   suggestion (labelled "after trial" during the trial) when the evidence supports it.
2b. DECISION SCORECARD (the point of the learning trial). For every trade and every skipped idea list:
   the decision, the Skeptic's verdict and objections, the outcome so far, and "Decision: worked /
   didn't / too early". Then summarize: trades made OVER a Skeptic objection (count, win rate, P&L)
   vs trades the Skeptic approved; and for each REMOVED limit (3 trades/week, 1% risk, 5 positions,
   20% cap, 15% cash, CAUTION/RISK-OFF limits, -2% day / 5% drawdown breakers, earnings rule) whether
   it WOULD HAVE fired this week, on which trades, and whether that would have helped or hurt (P&L).
3. Start the **skeptic** agent: "Audit this week's decisions. Files: memory/TRADE-LOG.md,
   memory/RESEARCH-LOG.md. Week: <dates>." Don't grade yourself without the Skeptic's audit:
   it hasn't seen your reasoning, so it catches what you'd excuse.
4. Grade the week A–F on decision quality, not just P&L: reasoning logged, Skeptic objections
   weighed honestly, losses kept within plan. Breaking any HARD rule (or missing a trade's reasoning,
   Skeptic objections, size, stop or dollar risk in the log) = D or lower, even if the week made money.
   Beating SPY with fewer red days = good. Also grade each decision in the scorecard A-F.
5. Update memory/LESSONS.md:
   - Add 1–3 new specific lessons from the audit (status: testing).
   - A lesson seen in 2 weeks → status: confirmed. A lesson that didn't help → dropped.
   - A mistake repeated (same kind, 2+ times) becomes a dashboard suggestion (step 9), with the trades as evidence.
6. Strategy changes: only GUIDELINES in TRADING-STRATEGY.md, only from a CONFIRMED lesson, at most one
   per week, with a dated line in its Change log. Never change the five HARD rules or bring back a
   removed hard limit yourself: that is a dashboard suggestion for the owner.
6b. Emergency brake: if equity fell below $90,000 since the last BRAKE-RESET, explain the cause (which
   trades, which decisions, what the Skeptic said) and what changes. Only after that, you may append
   the line `BRAKE-RESET: YYYY-MM-DD` (today's date) to memory/WEEKLY-REVIEW.md. If equity is still
   under $90,000 the brake stays on anyway; say so.
7. Append to memory/WEEKLY-REVIEW.md: stats, decision scorecard, Skeptic audit summary, grade,
   lessons, any guideline change, brake status (and BRAKE-RESET line if any).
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
   - "Limits to bring back before real money": for each removed limit (weekly trade cap, 1% risk,
     max positions, 20% position cap, 15% cash floor, CAUTION/RISK-OFF limits, -2% day and 5%
     drawdown breakers, earnings rule), recommend BRING BACK / BRING BACK CHANGED / NOT NEEDED, citing
     the trades and days that support it, and say where the evidence is too thin to tell. When in
     doubt for real money, recommend bringing it back.
   Do NOT recommend going live after only 2 weeks.
9. Write the dashboard report and the suggestions (CLAUDE.md, Dashboard reporting), then notify.
   Suggestions come first from repeated mistakes and from removed limits that would have helped.
   Include the reconcile line if it found a mismatch this week, and any dashboard-write failure. Notify: `scripts/notify.sh "Week 1: +1.2% vs SPY +0.8%, 4/5 green, grade B. New lesson: ..."`.
10. Commit and push.
