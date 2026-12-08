# Trading Strategy (the agent reads this first, every run)

Version 2 — paper-trial "learning mode", from 2026-12-03 (owner decision). Day 0 baseline: Tue 2026-12-02
($100,000); trial Day 1 is Thu 2026-12-03. The weekly review may edit the GUIDELINES part of this file;
every edit gets a dated note at the bottom. It may never change the HARD RULES.

## Why this version
This is fake money. The goal of the trial is DATA and LEARNING: let the Leader trade how it judges
best, log the reasoning, and find out from the evidence which limits actually help. So there are only
six hard rules (enforced by scripts). Everything else is a guideline the Leader may follow or break,
as long as it writes down why. The weekly review grades those choices.

## HARD RULES (enforced by `scripts/pretrade.py` and `scripts/reconcile.py`; never break, never bypass)
1. **Paper only.** The ALLOW_LIVE lock in `scripts/alpaca.sh` stays exactly as is. Never set or change
   ALPACA_ENDPOINT or ALLOW_LIVE.
2. **Stop on every buy.** Every buy is an OTO order with a stop-loss attached, at most 7% below the entry
   price (tighter is allowed, but never within 3% of the price). After the fill, replace it with a
   7% trailing stop. Reconcile flags any position without a stop; fix it at once.
3. **Max loss per trade: 2% of current equity.** (entry price - stop price) x shares <= 2% of equity.
4. **Emergency brake at $90,000.** If equity falls below $90,000 (10% under the start), no new buys
   until a weekly review explains it and writes `BRAKE-RESET: YYYY-MM-DD` in WEEKLY-REVIEW.md. The brake
   stays on after a recovery (it latches), and a reset does not unlock it while equity is still under
   $90,000. Sells and stop changes are always allowed.
5. **Log every trade:** reasoning, the Skeptic's objections (and why the Leader went ahead anyway),
   size, stop, and dollar risk at the stop. A trade with no logged reasoning is a rule break.
6. **Market filter (backtested).** Buy only while SPY's last completed daily close is above its
   200-day average (`scripts/indicators.py --market-filter` = ON; `pretrade.py` blocks buys when OFF).
   When it is OFF, the next market-open run sells EVERY position (cancel each stop, then close), and the
   bot stays in cash until it is ON again. In a backtest of S&P 500 upgrade buys (2015-2020 and
   2021-2026) this, with the 7% stops, roughly doubled returns and cut the worst drop vs the old rules.

Scope rules from CLAUDE.md also still hold and are checked by `pretrade.py`: stocks and ETFs only,
the universe check (US-listed, not OTC, price >= $5, 20-day average dollar volume >= $20M), no
shorting, no leverage (cost <= cash), market must be open, PDT room under $25k equity.

## Leader's freedom
The Leader decides how many trades, which stocks, how big (within the 2% max loss), and when.
There is no weekly trade cap, no position-count limit, no position-size cap, no cash floor, no
regime or circuit-breaker block, and no earnings blackout. HOLD is still a valid decision.
The Skeptic reviews every idea and logs its objections; it ADVISES, it does not block. If the
Leader buys over a Skeptic REJECT, it writes in one or two sentences why it thinks the Skeptic is
wrong. The weekly review checks who turned out right.

## Universe
US-listed stocks and ETFs of ANY size and sector, as long as `scripts/indicators.py --universe SYM`
says PASS (US exchange, never OTC / pink sheets; price >= $5; 20-day average dollar volume >= $20M).
UNVERIFIED = only if a cited published average volume x the script's price clears $20M (`--adv-cited`).

## Context to weigh (guidelines, not blocks — log what you saw and what you did with it)
- **Market regime:** `scripts/indicators.py --regime` + today's VIX. RISK-ON / CAUTION / RISK-OFF is
  information. Trend-following tends to lose slowly in choppy or falling markets; size and pick accordingly.
- **Account drawdown and losing streaks:** note today's P&L, drawdown from peak, and the current
  losing streak in each decision. Deciding to keep buying after a bad stretch is allowed; explain why.
- **Earnings:** note the next earnings date. Holding through a report is allowed; say why it's worth it.
- **Concentration:** note how much of the account is in one stock and one sector.

## Entry checklist (write each down before buying; it is the data the review grades)
1. Catalyst — a specific, dated reason (earnings beat, upgrade, product news, sector rotation).
2. Sector momentum — the sector ETF vs its 20-day average.
3. Trend — the stock above its 20-, 50- AND 200-day averages (`scripts/indicators.py SYM`); this is the
   backtested entry. A stock with under 200 days of history may use 20/50 only: log that it's untested.
4. Stop level — at most 7% below entry (hard rule); the backtest used exactly 7%.
5. Target — the planned reward-to-risk (2:1 or better is the default; log it if lower).
6. Proof-it's-wrong level — a specific price or event that means the idea failed.
7. Earnings date — and whether we plan to hold through it.
8. Chasing — any CHASING / EXTENDED / VOLATILE flag from `scripts/indicators.py SYM`.
9. Similar past trades — same setup tag in TRADE-LOG and how they did.
10. Size and dollar risk — from `scripts/indicators.py --size EQUITY ENTRY STOP [RISK_PCT]`.
    RISK_PCT is the Leader's choice (hard max 2%); 1% is the backtested size, so use 1% unless you log
    why a different size fits this trade.

## BUY GATE
- [ ] Entry checklist written in today's RESEARCH-LOG entry
- [ ] Skeptic's verdict and objections logged (advisory)
- [ ] `indicators.py --universe SYM` = PASS
- [ ] Size from `indicators.py --size`; dollar risk <= 2% of equity
- [ ] `scripts/pretrade.py` = PASS. It runs automatically inside `scripts/alpaca.sh order` and checks
      the hard rules; if it says BLOCKED the order is not sent. Never retry with changed inputs just to
      get a PASS.

## Order sequence for a new position
1. OTO market buy with a fixed stop-loss ATTACHED, at the stop price the pre-trade check approves
   (the same number as `--stop`):
   `scripts/alpaca.sh order '{"symbol":"SYM","qty":"N","side":"buy","type":"market","time_in_force":"gtc","order_class":"oto","stop_loss":{"stop_price":"STOP"}}' --stop STOP`
   (`--adv-cited` only when the universe check was UNVERIFIED and the cited volume source is in the log.)
   GTC so the attached stop can't expire overnight. The pre-trade check blocks a buy without it.
2. Confirm the fill with `orders closed`. The attached stop is now live: find it with `orders open`
   (SYM, side sell, type stop) and note its id.
3. Replace it with the 7% trailing stop: `scripts/alpaca.sh cancel <stop id>`, confirm it shows
   canceled, then right away:
   `{"symbol":"SYM","qty":"N","side":"sell","type":"trailing_stop","trail_percent":"7","time_in_force":"gtc"}`
4. If the trailing stop is rejected (e.g. PDT), put the fixed stop back at once at the same price:
   `{"symbol":"SYM","qty":"N","side":"sell","type":"stop","stop_price":"STOP","time_in_force":"gtc"}`.
5. If that is also blocked, note "STOP PENDING" in TRADE-LOG, notify the owner, and place it at the next
   market-open run.

## Managing positions (guidelines; log the reason when you deviate)
- Losers: the 7% stop handles them; close sooner only if the thesis breaks (log why).
- Winners: keep the 7% trailing stop. Don't tighten it further (the backtest didn't); log why if you do.
- Market filter OFF: sell everything at the next market-open run (hard rule 6).
- Never move a stop down. Never place a stop within 3% of the current price (hard, script-checked).
- Earnings: decide before each report whether to hold, trim or sell; log why.
- Sector: after 2 losing trades in a row in one sector, write down whether to keep trading it and why.

## Numbers rule
Prices, averages, % moves and sizes come from `scripts/alpaca.sh` and `scripts/indicators.py`, never
from memory or an agent's estimate. If the script and an agent disagree, the script wins.

## Emergency brake reset
Only the Friday weekly review may add `BRAKE-RESET: YYYY-MM-DD` to WEEKLY-REVIEW.md, and only after
explaining what caused the drop and what changes. `pretrade.py` then ignores daily closes on or before
that date. Never add one outside a weekly review.

## Change log
- Day 0: initial rules from the "24/7 AI Trading Bot with Claude" setup guide.
- Day 0: added regime filter, circuit breakers, 1%-risk sizing, proof-it's-wrong level, earnings rule,
  similar-trade check, and numbers rule, from research on other Claude trading bots.
- 2026-12-03 (owner request): widened the universe to US-listed stocks/ETFs of any size and sector with
  price >= $5 and 20-day average dollar volume >= $20M (no OTC).
- 2026-12-03 (owner request): added `scripts/pretrade.py` (run by `alpaca.sh order`) and
  `scripts/reconcile.py` (every run). Buys are OTO orders with a stop attached, then a 10% trailing stop.
- 2026-12-03 (owner request): Version 2, paper-trial learning mode. REMOVED as hard limits: max 3 new
  trades/week, 1% (0.5%) risk per trade, max 5 positions, 20% position cap, 15% cash floor, CAUTION /
  RISK-OFF buying limits, -2% day and 5% drawdown circuit breakers, 3-loss half size, earnings blackout,
  7% minimum stop distance. The Skeptic now advises instead of blocking. NEW hard rules: stop <= 10%
  below entry, max loss 2% of equity per trade, emergency brake below $90,000 (BRAKE-RESET in a weekly
  review; replaces DRAWDOWN-RESET), and full trade logging including the Skeptic's objections.
- 2026-12-03 (owner request, backtest-proven): Version 2.1. Switched to "version D" from
  research/upgrade_strategy_backtest v2: stops at most 7% below entry, then a 7% trailing stop (was
  10%/10%); NEW hard rule 6 market filter (buy only while SPY's last close > 200-day average; sell all
  at the next market-open when it closes below); entry trend check now includes the 200-day average;
  removed the +15%/+20% trail-tightening guideline. Backtest (S&P 500 upgrades, 1% risk): +91.3%
  (2015-20) and +120.9% (2021-now), max drawdown -18.2% / -12.0%, vs old rules +36.7% / +60.9%
  (-19.9% / -29.2%) and SPY +104.6% / +116.0%. Passed the pre-set bar (beat old rules by 10+ pts in
  both periods, beat 5 random-day runs, smaller drawdowns). It did NOT meet the 10% drawdown limit.
