# Trading Strategy (the agent reads this first, every run)

Version 1 — start date: Day 0 (baseline, Tue 2026-12-02); trial Day 1 is Thu 2026-12-03. The weekly review may edit this file; every edit gets a dated note at the bottom.

## Scope
- US stocks and ETFs only. No options, crypto, leverage, or shorting.
- Universe: US-listed stocks and ETFs of ANY size and sector (small, mid and large caps all welcome),
  as long as every one of these holds:
  - Listed on a US exchange (NYSE, Nasdaq, NYSE Arca, NYSE American, Cboe). Never OTC / pink sheets.
  - Share price at least $5.
  - 20-day average daily dollar volume (price x shares) at least $20 million, so orders fill cleanly.
  Check with `scripts/indicators.py --universe SYM`. FAIL = no trade. UNVERIFIED = only if a cited
  published average volume x the script's price clears $20M; otherwise no trade.
- The universe rule only widens WHERE we look. Every other rule below (regime, circuit breakers,
  1% risk sizing, 20% cap, 10% trailing stop, earnings rule, Skeptic review) applies unchanged.

## Market regime (check FIRST, every pre-market and market-open run)
Run `scripts/indicators.py --regime` and look up today's VIX.
- RISK-ON (SPY above its 50- and 200-day averages, VIX <= 25): normal trading.
- CAUTION (SPY above 200-day but below 50-day, OR VIX > 25): half-size positions, max 1 new trade that day.
- RISK-OFF (SPY below its 200-day, or CAUTION plus VIX > 25): NO new buys. Manage what we hold.
Why: this is a trend-following strategy, and trend strategies lose slowly in choppy or falling markets.

## Circuit breakers (protect the green-day goal)
- Account down 2% or more today → no new buys for the rest of the day.
- Account down 5% from its highest equity → no new buys until the Friday review, which must explain why.
- 3 losing trades in a row → next trade is half size.

## Position limits
- Max 5 open positions (enforced by `scripts/pretrade.py`).
- Size every position with `scripts/indicators.py --size EQUITY ENTRY STOP`:
  risk at most 1% of equity per trade (loss if the stop is hit), and never more than 20% of equity.
  Sizing matters more than picking: a good stock with a too-big position can still sink the account.
- Target 75–85% of capital invested; keep at least 15% cash.
- Max 3 NEW trades per calendar week.

## Entry checklist (all must be written down before buying)
1. Catalyst — a specific, dated reason (earnings beat, upgrade, product news, sector rotation).
2. Sector momentum — the sector ETF is above its 20-day average.
3. Trend — the stock is above its 20-day and 50-day moving averages (use `scripts/alpaca.sh bars SYM 60`).
4. Stop level — 7–10% below entry.
5. Target — at least 2x the distance to the stop (2:1 reward-to-risk).
6. Proof-it's-wrong level — a specific price or event that means the idea failed (e.g. "closes below
   $142, the breakout level" or "guidance cut"). Vague answers like "if sentiment turns" = no trade.
7. Earnings — no buying within 7 trading days BEFORE the company's next earnings report.
8. Not chasing — `scripts/indicators.py SYM` shows no CHASING or EXTENDED flag.
9. Similar past trades — search TRADE-LOG for trades with the same setup tag; note how they did.

## BUY GATE (every check must pass; log failures)
- [ ] (*) Open positions <= 5 after this buy (pending buys count)
- [ ] (*) New trades this week < 3
- [ ] (*) Position cost <= 20% of equity
- [ ] (*) Enough cash after buying to keep >= 15% cash
- [ ] (*) daytrade_count leaves room (PDT rule) if equity < $25k
- [ ] Catalyst documented in today's RESEARCH-LOG entry
- [ ] (*) Instrument is a stock or ETF
- [ ] (*) `indicators.py --universe SYM` = PASS (US-listed, not OTC, price >= $5, avg dollar volume >= $20M)
- [ ] (*) Market is open
- [ ] (*) Regime is not RISK-OFF; no circuit breaker active
- [ ] Earnings not within 7 trading days
- [ ] (*) Size from `indicators.py --size` (1% risk, 20% cap)
- [ ] `scripts/pretrade.py` = PASS. It runs automatically inside `scripts/alpaca.sh order` and re-checks
      the (*) items by script; if it says BLOCKED the order is not sent. The agent's own checks
      above are still required: the script is a second, independent lock, not a replacement.

## Order sequence for a new position
1. OTO market buy with a fixed stop-loss ATTACHED, at the stop price the pre-trade check approves
   (the same number as `--stop`), plus today's VIX:
   `scripts/alpaca.sh order '{"symbol":"SYM","qty":"N","side":"buy","type":"market","time_in_force":"gtc","order_class":"oto","stop_loss":{"stop_price":"STOP"}}' --stop STOP --vix VIX`
   (`--adv-cited` only when the universe check was UNVERIFIED and the cited volume source is in the log.)
   GTC so the attached stop can't expire overnight. The pre-trade check blocks a buy without it.
2. Confirm the fill with `orders closed`. The attached stop is now live: find it with `orders open`
   (SYM, side sell, type stop) and note its id.
3. Replace it with the usual 10% trailing stop: `scripts/alpaca.sh cancel <stop id>`, confirm it shows
   canceled, then right away:
   `{"symbol":"SYM","qty":"N","side":"sell","type":"trailing_stop","trail_percent":"10","time_in_force":"gtc"}`
4. If the trailing stop is rejected (e.g. PDT), put the fixed stop back at once at the same price:
   `{"symbol":"SYM","qty":"N","side":"sell","type":"stop","stop_price":"STOP","time_in_force":"gtc"}`.
5. If that is also blocked, note "STOP PENDING" in TRADE-LOG, notify the owner, and place it at the next
   market-open run.

## Managing positions
- Losers: close at -7% from entry, or sooner if the thesis breaks (news invalidates the catalyst).
- Winners: at +15%, tighten trail to 7%. At +20%, tighten to 5%.
- Never move a stop down. Never place a stop within 3% of the current price.
- Earnings: if a position reports within 2 trading days and is up less than 5%, sell half before the
  report (one bad report can wipe out weeks of gains).
- Sector rule: after 2 losing trades in a row in one sector, exit that sector and avoid it for 2 weeks.

## Days with no good setup
HOLD. No trade is better than a forced trade.

## Numbers rule
Prices, averages, % moves and sizes come from `scripts/alpaca.sh` and `scripts/indicators.py`, never
from memory or an agent's estimate. If the script and an agent disagree, the script wins.

## Drawdown breaker reset
The "down 5% from peak" breaker stays on until a Friday review explains it. After explaining it, the
review may add a line `DRAWDOWN-RESET: YYYY-MM-DD` to WEEKLY-REVIEW.md; `pretrade.py` then measures
the peak from that date. Never add one outside a weekly review.

## Change log
- Day 0: initial rules from the "24/7 AI Trading Bot with Claude" setup guide.
- Day 0: added regime filter, circuit breakers, 1%-risk sizing, proof-it's-wrong level, earnings rule,
  similar-trade check, and numbers rule, from research on other Claude trading bots.
- 2026-12-03 (owner request): widened the universe from "liquid large caps, > 1M shares/day, > $10"
  to US-listed stocks/ETFs of any size and sector with price >= $5 and 20-day average dollar volume
  >= $20M (no OTC). Added the `--universe` check to the BUY GATE. All other protections unchanged.
- 2026-12-03 (owner request): added `scripts/pretrade.py`, run automatically by `alpaca.sh order`
  before every order (1% risk, stop attached, positions, regime, circuit breakers, no short sells,
  no stop within 3%). Max open positions lowered from 6 to 5. Added `scripts/reconcile.py` every run.
  No other rule changed.
- 2026-12-03 (owner request): buys are now Alpaca OTO orders with a fixed stop-loss attached at the
  approved stop (GTC), replaced by the 10% trailing stop after the fill. `pretrade.py` blocks any buy
  without that attached stop, or whose stop differs from `--stop`. No other rule changed.
