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
| 2026-12-03 | SKIP | G | analyst-upgrade | 0 | 44.80 | 41.00 (planned) | 54 | close < 43.00 | Conditional pre-market BUY (224 sh, 1% risk) NOT triggered. Check at 10:06 ET (indicators.py/bars, IEX feed): G 44.80 < 45.00 required; day low 44.42 < 44.59 required (opened 44.63, high 44.875, never reached 45.00). Peer filter passed (ACN 236.83 >= 230.75; CTSH 63.74 >= 62.61). Regime CAUTION (SPY 735.55: >20d 734.24, <50d 754.64, >200d 734.40). No retry. | Skeptic APPROVE WITH CHANGES; its conditions (>= 45.00 after 10:00, no trade < 44.59) are what failed, so Skeptic is followed. | $0 | Skipped; no order sent, no trader started |
| 2026-12-04 | NO TRADE | — | — | 0 | — | — | — | — | Market-open (~10:06 ET, Day 2): no orders approved by pre-market (IOT plan cancelled per Skeptic REJECT; G needs a fresh plan). Startup: equity $100,000, 0 positions, RECONCILE OK, no STOP PENDING. Market filter ON (SPY Dec 3 close 739.03 vs 200d 734.42, +0.63%). Regime re-check RISK-OFF intraday (SPY 731.27 < 20d 734.30 / 200d 734.65), worse than pre-market CAUTION: supports holding cash. | No Skeptic objection overruled (Skeptic REJECT on IOT followed). | $0 | No order sent, no trader started |
| 2026-12-07 | NO TRADE | — | — | 0 | — | — | — | — | Market-open (~10:06 ET, Day 3): MARKET FILTER OFF (hard rule 6; SPY Dec 4 close 728.16 vs 200d 734.63, -0.88%) — no buys allowed; no positions, so no sell-all needed. Pre-market approved no orders. Startup: equity $100,000, 0 positions, 0 open orders, RECONCILE OK, no STOP PENDING, brake OFF. Regime RISK-OFF intraday (SPY 723.60 < 20d 733.56 / 50d 752.97 / 200d 734.80). | No ideas reviewed; no Skeptic objection overruled. | $0 | No order sent, no trader started |

## End-of-day snapshots

### EOD 2026-12-02
Equity: $100,000.00 | Day: +$0.00 (+0.00%) | Total: +$0.00 (+0.00%) vs Day 0 | Green days: 0 of 0 (Day 0, flat, not counted)
SPY: -0.04% | Cash: $100,000.00 | Peak equity: $100,000.00 | Drawdown: 0.00% | Circuit breakers: none
Positions: none
Trades today: none (no orders placed; trial not yet started)
One-line lesson: Baseline recorded; no pre-market research yet, so no trades was the correct outcome.

### Midday 2026-12-03 (~13:08 ET, Day 1)
No action. Startup: keys set, market open, equity $100,000, cash $100,000, 0 positions, 0 open orders, RECONCILE OK. Brake OFF.
Positions to manage: none. Sector check: no losses yet.
Midday buy re-looks (from pre-market): DG 132.96 < 135.90 trigger (below 20d 135.47, 5d -4.52%) → no trade, no Skeptic review needed. G 44.79 (still < 45.00; needs a fresh Researcher/Skeptic plan per market-open) → no trade. Regime CAUTION. Holding cash.

### EOD 2026-12-03
Equity: $100,000.00 | Day: +$0.00 (+0.00%) | Total: +$0.00 (+0.00%) vs Day 0 | Green days: 0 of 1 (flat day, not positive) | Trial day: 1 of 10
SPY: +0.03% (738.85 -> 739.03, IEX) | Cash: $100,000.00 | Peak equity: $100,000.00 | Drawdown: 0.00% | Emergency brake: OFF
Green-day streak: 0 | Avg green-day gain: n/a | Avg red-day loss: n/a | Market filter: ON (SPY 739.03 > 200d 734.42) | Regime: CAUTION
Positions: none
Trades today: none. G conditional buy SKIPPED (trigger 45.00 never hit; Skeptic conditions followed); DG below trigger at midday. $ risk taken: $0 (0% of 2% max). No trades over a Skeptic objection.
Reconcile (post-log): RECONCILE OK (0 positions, 0 stop orders, 0 fills since Day 0)
One-line lesson: Conditional triggers did their job: no forced entry in a CAUTION regime; holding cash cost nothing on a flat SPY day.

### Midday 2026-12-04 (~13:08 ET, Day 2)
No action. Startup: keys set, market open, equity $100,000, cash $100,000, 0 positions, 0 open orders, RECONCILE OK. Brake OFF.
Positions to manage: none. Sector check: no losses yet. Midday buy re-looks: none approved by pre-market (IOT cancelled per Skeptic REJECT; G needs a fresh plan).
Market filter ON (Dec 3 close 739.03 vs 200d 734.42) but regime RISK-OFF intraday: SPY 727.73 < 20d 734.13 / 200d 734.63. A close near here turns the filter OFF for Monday. Holding cash.


### EOD 2026-12-04
Equity: $100,000.00 | Day: +$0.00 (+0.00%) | Total: +$0.00 (+0.00%) | Green days: 0 of 2 | Trial day: 2 of 10
Bot vs SPY since Day 0: bot +0.00% | SPY -1.45% (738.85 -> 728.16, IEX) ($100k in SPY = $98,553.16) | gap +1.45 pts
SPY today: -1.47% (739.03 -> 728.16) | Cash: $100,000.00 | Peak equity: $100,000.00 | Drawdown: 0.00% | Emergency brake: OFF
Green-day streak: 0 | Avg green-day gain: n/a | Avg red-day loss: n/a (2 flat days) | Market filter: **OFF** (SPY close 728.16 < 200d 734.63, -0.88%) — no new buys until ON again; no positions to sell Monday
Positions: none
Trades today: none (IOT plan cancelled per Skeptic REJECT; no plan for G). $ risk taken: $0 (0% of 2% max). No trades over a Skeptic objection.
Reconcile (post-log): RECONCILE OK (0 positions, 0 stop orders, 0 fills since Day 0)
One-line lesson: The Skeptic's filter-whipsaw warning on IOT came true the same day: SPY closed under its 200d, so any Friday buy would have been a forced sell-all on Monday.

### Midday 2026-12-07 (~13:08 ET, Day 3)
No action. Startup: keys set, market open, equity $100,000, cash $100,000, 0 positions, 0 open orders, RECONCILE OK. Brake OFF. No STOP PENDING.
Positions to manage: none. Sector check: no losses yet. Midday buy re-looks: none (pre-market approved no orders).
MARKET FILTER OFF (SPY Dec 4 close 728.16 vs 200d 734.63, -0.88%; hard rule 6) — no buys allowed today. Regime RISK-OFF intraday: SPY 720.12 < 20d 733.38 / 50d 752.90 / 200d 734.79, 7.86% under 52w high. SPY needs a close > ~734.8 (+2.0% from here) to turn the filter ON for Tuesday; unlikely. Holding cash.

### EOD 2026-12-07
Equity: $100,000.00 | Day: +$0.00 (+0.00%) | Total: +$0.00 (+0.00%) | Green days: 0 of 3 | Trial day: 3 of 10
Bot vs SPY since Day 0: bot +0.00% | SPY -2.40% (738.85 -> 721.09, IEX) ($100k in SPY = $97,596.26) | gap +2.40 pts
SPY today: -0.97% (728.16 -> 721.09) | Cash: $100,000.00 | Peak equity: $100,000.00 | Drawdown: 0.00% | Emergency brake: OFF
Green-day streak: 0 | Avg green-day gain: n/a | Avg red-day loss: n/a (3 flat days) | Market filter: **OFF** (SPY close 721.09 < 200d 734.79, -1.86%) — no new buys Tuesday; no positions to sell
Positions: none
Trades today: none (market filter OFF all day, hard rule 6). $ risk taken: $0 (0% of 2% max). No trades over a Skeptic objection.
Reconcile (post-log): RECONCILE OK (0 positions, 0 stop orders, 0 fills since Day 0)
One-line lesson: The 200d filter kept the bot in cash through a second straight red SPY day; the bot now leads SPY by 2.40 pts without taking a trade, but 0 green days means the owner's green-day goal isn't being met either.
