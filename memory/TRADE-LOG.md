# Trade Log

## Day 0 baseline
Date: 2026-12-02 | Starting equity: $100,000.00 | Positions: none
(Seeded by the first daily-summary run from Alpaca account equity. Dec 2 is the starting baseline only, not a
trading day: it is not counted as a trial day or a green/red day. Trial Day 1 is Thu 2026-12-03; Day 10 is
Wed 2026-12-16; the trial verdict comes in the Fri 2026-12-18 weekly review.)

## Trades
Action values: BUY, SELL, CLOSE, TRIM, STOP-HIT (a stop fired), STOP (new/changed stop; put it in the
Stop column, e.g. "10% trail" or "$92.50"), SKIP. `scripts/reconcile.py` adds/subtracts shares from these
(keep the first seven columns in this order). Every BUY fills all columns (hard rule 5): "$ Risk" =
(entry - stop) x qty and its % of equity; "Skeptic objections" = its verdict + objections, and why the
Leader went ahead if it objected.
| Date | Action | Symbol | Setup tag | Qty | Price | Stop | Target | Proof-it's-wrong | Reason / Catalyst | Skeptic objections | $ Risk | Result |
|------|--------|--------|-----------|-----|-------|------|--------|------------------|-------------------|--------------------|--------|--------|

## End-of-day snapshots

### EOD 2026-12-02
Equity: $100,000.00 | Day: +$0.00 (+0.00%) | Total: +$0.00 (+0.00%) vs Day 0 | Green days: 0 of 0 (Day 0, flat, not counted)
SPY: -0.04% | Cash: $100,000.00 | Peak equity: $100,000.00 | Drawdown: 0.00% | Circuit breakers: none
Positions: none
Trades today: none (no orders placed; trial not yet started)
One-line lesson: Baseline recorded; no pre-market research yet, so no trades was the correct outcome.
