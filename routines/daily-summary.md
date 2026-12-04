# Routine: DAILY SUMMARY  (3:00 PM Central, Mon–Fri)  cron: 0 15 * * 1-5

You are the trading agent. Read CLAUDE.md and memory/TRADE-LOG.md (especially the last snapshot).

1. Startup check.
2. `scripts/alpaca.sh account` (equity, last_equity) and `scripts/alpaca.sh positions`.
3. Compute:
   - Day P&L = equity - last_equity ($ and %)
   - Cumulative P&L vs the Day 0 baseline in TRADE-LOG
   - Trial day: Day N = Nth trading session counting Thu 2026-12-03 as Day 1 (Dec 2 baseline is not a day)
   - Green-day streak and win rate of days (count of positive days / total days, from Dec 3 on; Dec 2 is not counted) — the owner's main goal
   - Average green-day gain vs average red-day loss (many tiny green days + a few big red ones is a
     losing pattern, so watch both)
   - Drawdown from peak equity; flag the EMERGENCY BRAKE if equity is below $90,000 (or was since the
     last BRAKE-RESET) and put it in the alerts and the message
   - Today's trades: dollar risk taken vs the 2% max, and any trade made over a Skeptic objection
   - Bot vs SPY (reporting only; never a reason to trade): SPY's total % change from the Day 0 close
     (Tue 2026-12-02, $738.85) to today's close, from `scripts/indicators.py` (never estimated); what
     $100,000 in SPY would be worth now; and the gap = bot total % minus SPY total %, in points. This is
     the owner's benchmark: the bot is only worth running if it beats simply holding SPY.
4. Append an end-of-day snapshot to memory/TRADE-LOG.md:
   ### EOD YYYY-MM-DD
   Equity: $ | Day: +$ (+%) | Total: +$ (+%) | Green days: X of Y | Trial day: N of 10
   Bot vs SPY since Day 0: bot +% | SPY +% ($100k in SPY = $) | gap +/- pts
   Positions: SYM qty @ avg, P&L %, stop ...
   Trades today: ...
   One-line lesson: ...
5. Run `scripts/reconcile.py` again after logging today's trades; add its line to the message.
   Write the dashboard report (CLAUDE.md, Dashboard reporting), then ALWAYS notify (one short message; if the owner gets no message on a trading day, the bot is broken): `scripts/notify.sh "EOD: +0.4% today, +2.1% total (SPY +1.5%, bot ahead 0.6 pts), 7/10 green days"`.
   Put the same "Bot vs SPY" line in the dashboard report body.
6. Commit and push — mandatory, tomorrow's math depends on it.
