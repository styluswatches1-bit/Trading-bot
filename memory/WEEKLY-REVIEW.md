# Weekly Reviews
Each Friday: stats, grade A–F, lessons.

## Week 1 review — Fri 2026-12-04 (trial Days 1-2: Thu Dec 3, Fri Dec 4)

### Stats
- Equity $100,000.00 -> $100,000.00: **+0.00%**. SPY (benchmark) since the Day 0 close: 738.845 -> 728.16 = **-1.45%** (Dec 3 +0.03%, Dec 4 -1.47%). Bot ahead by +1.45 pts, entirely by holding cash.
- Green days: 0 of 2 (both flat). Days beating SPY: 1 of 2 (lost Dec 3 by 0.03 pts, won Dec 4 by 1.47 pts).
- Trades: 0 (0 fills, 0 orders sent). Closed trades: 0, so no win rate, avg win/loss, largest loss, slippage or dollar-risk average. Slippage cost: $0 (no fills).
- Max drawdown 0.00%. Most positions held: 0; max exposure 0%. Pre-trade BLOCKs: 0. Reconcile: OK every run (no mismatches).
- Regime days: Dec 3 CAUTION; Dec 4 CAUTION pre-market, RISK-OFF intraday and at the close. Market filter: ON both days, turned **OFF** at the Dec 4 close (SPY 728.16 < 200d 734.63). No positions, so no Monday sell-all.
- Emergency brake: OFF (equity $100,000 vs $90,000). No BRAKE-RESET needed.

### Decision scorecard (outcome = Dec 4 close vs reference, planned share count; from the Skeptic's audit using indicators.py / bars)
| Idea | Decision | Skeptic verdict / main objection | Outcome so far | Decision | Grade |
|---|---|---|---|---|---|
| G (analyst-upgrade) | Conditional buy, SKIPPED (10:06 triggers failed) | APPROVE WITH CHANGES; the triggers were its conditions | 44.80 -> 45.705; ~+$203 on 224 sh. Closed 45.235 Dec 3, above the 45.00 trigger, but no later run re-checked it | didn't (small miss) | B- |
| DG (earnings) | Midday no-trade (132.96 < 135.90) | not reviewed (condition unmet) | 138.20 on Dec 4, above trigger; nobody re-checked | didn't (small miss) | B |
| AXTA (analyst-upgrade) | REJECT, no trade | REJECT: merger-arb priced, R:R < 1:1 in trial | 38.465 -> 39.20 (new 52w high); ~+$276 on 375 sh | too early (wrong short-term) | B |
| IOT (earnings-beat) | Conditional buy, then CANCELLED | REJECT: failed gap, Q4 slowdown, filter whipsaw | Dec 4 low 39.34 broke the 39.50 stop; ~-$600 if bought at the open | worked | A |
| PD (earnings-beat / up-and-coming) | REJECT, no trade | REJECT: downtrend, cost-cut beat, gap into supply | Open 16.63 -> close 15.54; ~-$990 on 909 sh | worked | A |
| DOCU (earnings-beat) | REJECT, no trade | REJECT: R:R ~1:1, below 20d | 79.84 AH -> 88.255 (high 93.29); ~+$234 from the open | didn't (R:R call wrong) | C+ |
| OGS (guidance raise) | Watchlist to Dec 10 | APPROVE WITH CHANGES (wait for FOMC) | 85.66 -> 85.80, flat | too early | — |
| AMGN, DIS, TDS, TGT (Dec 2 prep) | REJECT | REJECT (chasing / below 200d / stale catalyst) | not tracked | too early | — |
Net of the skipped ideas: about **-$880**, so holding cash was right, and any Friday buy would have been force-sold Monday by the market filter.
- Trades over a Skeptic objection: 0. Trades the Skeptic approved: 0 placed. Skeptic REJECTs followed: 5 of 5 (IOT, PD right; DOCU, AXTA wrong short-term).
- Setup tags: earnings-beat ideas 1 of 3 would have gained (IOT, PD lost; DOCU gained); analyst-upgrade ideas 2 of 2 gained a little (G, AXTA). Up-and-coming: PD (lost) vs big names DOCU/IOT (mixed). Far too few to mean anything.
- Removed limits, would they have fired? None of them: no trades were placed. 3/week cap, 5 positions, 20% cap, 15% cash, -2% day and 5% drawdown breakers, earnings rule: would not have fired (0 trades; IOT/DOCU/PD were after earnings, not before). CAUTION/RISK-OFF limits would have cut any Dec 3-4 buy to half size or blocked it; with no buys, effect $0. 1% risk: every plan already used 1%. No evidence either way this week.

### Skeptic audit summary
All decisions logged with reasoning; Skeptic objections weighed honestly; none overruled. Gaps found: (1) the G plan (Dec 2-3) used a 41.00 stop (-9.79%) and a 10% trail, written under the v2 rules; v2.1 (7%) was adopted on Dec 3, and the plan was never restated against it. Had the trigger hit, `pretrade.py` (STOP_MAX_PCT 7.0) would most likely have BLOCKED it. No order was sent, so no hard rule was broken, but the plan was stale. (2) Conditional triggers were checked once at ~10:06 and then dropped ("needs a fresh plan"); G and DG both cleared their triggers later. (3) Evening prep fired three times on Dec 3 (one early with intraday prices, one duplicate). (4) Rejected ideas (AXTA, PD, DOCU) and the DG no-trade are in RESEARCH-LOG only, not as TRADE-LOG rows. (5) IOT/DOCU plans used news-reported after-hours prices as entry references; both opened far away.

### Grade: **B**
Decision quality was good: every idea was logged with an entry checklist, the Skeptic's calls were weighed, risk stayed at 0, and cash beat SPY by 1.45 pts on a falling day. Not higher because the G plan was not updated to the new 7% stop rule, triggers were checked only once, and the schedule wasted runs. P&L itself says nothing yet (0 trades).

### Lessons (added to LESSONS.md, status: testing)
1. Every buy plan states its stop as "% below entry vs the current 7% hard limit" and is re-checked when the rules change.
2. Conditional triggers that fail at 10:00 get one more look at midday (with the Skeptic's same conditions) instead of being dropped.
3. Plan earnings-gap buys from the 10:00 ET price, not after-hours news prices; if the 7% stop sits above the pre-earnings swing low, skip.

### Guideline change: none (no confirmed lesson yet).
### Brake status: OFF. Equity $100,000.
### Is the sample big enough? No. 2 sessions, 0 trades: nothing here separates skill from luck (memory/IDEAS-BACKLOG.md v8: even 2 good weeks lose ~48% of the time).
