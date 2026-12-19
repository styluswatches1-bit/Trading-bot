# Crypto bot (paper only)

A separate bot from the stock bot. Five small **paper** wallets trade BTC, ETH and SOL (plus a 20-coin research
basket) with fake money and real Kraken daily prices. Each decides once a day, on the first run after the
00:00 UTC daily close. GitHub runs the bot every hour (`.github/workflows/crypto-bot.yml`); most runs just find no
new close and log one line. There is no live-trading code: it refuses to run in any mode except `paper`.

| File | Job |
|---|---|
| `bot.py` | The hourly run: wallets, the Friday review report, the 8 PM daily summary, `state/runs.log` |
| `dashboard_export.py` | Writes `state/dashboard.json` after each run for Wyatt's Crypto Bot Dashboard: every wallet's value, history, holdings, trades (win rate, average win and loss, expectancy), result vs the hold wallet, how close each coin is to a buy or sell, and the last chart read |
| `trend.py` | The wallets' rules (tested in `tests/test_trend.py`) |
| `../chartread/` | The chart read (info only, added 2026-12-10): computed on each new daily close from the same Kraken download, saved to `state/chart_read.json` and `state/chart_reads.csv`. No wallet reads it |
| `clients.py` | Kraken downloads and Discord |
| `REVIEW.md` | What the Friday-evening review session does (reports only, changes nothing) |
| `BACKTEST.md` | The backtests (c1-c12) behind these rules, and each wallet's pass bar |
| `../research/forward_check_crypto.py` | The luck check (info only, added 2026-12-12): did each wallet's timing beat random timing on its live days? Runs Fridays on GitHub (`crypto-forward-check.yml`), writes `research/results/crypto_forward_check.md`. Parity with the backtests: `tests/test_crypto_parity.py` |

## The wallets
Each has $10 per coin, pays 0.5% on every buy and sell, and fills at the daily close it decided on.

**Fees (changed 2026-12-11, Wyatt: "whatever you think is best"):** 0.5% a trade, the real cost of LIMIT orders on
Kraken Pro's starting tier (under $2,500 traded a month: 0.40% for a resting limit order, 0.80% for a market order;
the Kraken app's instant buy costs 1%). Backtest c12 (`../research/results/crypto_c12_results.md`) checked limit
orders against hourly prices since 2019: one posted at the close price filled about 97% of the time within 6 hours,
and counting the misses (a market order after 6 hours, usually at a worse price) the average cost was 0.46-0.49% a
trade, vs 0.80% for market orders, with more money left in every period. History: 0.3% until Dec 10; 0.8% (market
orders) for the Dec 10 close only, when no wallet traded; 0.5% from the Dec 11 close. Buys keep the fee they paid
(the hold wallet's Dec 8 buys: 0.3%).
**Before any real money:** the 0.5% only holds if the real-money version places limit orders the way c12 tested:
post a limit order at the daily close price right after 00:00 UTC, and if it hasn't filled after 6 hours, cancel it
and send a market order. Never an app's instant-buy button (1%). With market orders, count 0.8%.

- **Trend wallet** ($30, since 2026-12-04): holds each of BTC, ETH and SOL while the coin closes above its 200-day
  average, and sits in cash otherwise (the same idea the stock bot uses). State `state/trend_state.json`.
- **Breakout wallet** ($30, since 2026-12-08, Wyatt approved): buys a coin when its close beats its highest close of
  the 20 days before, sells when it closes below its lowest close of the 10 days before. In backtests c3-c5 this made
  money in 3 of 4 periods since 2018 with far smaller drops than holding, but it was not robust to high trading
  costs (`BACKTEST.md`), so it runs on paper only, on cheap-to-trade coins. State `state/breakout_state.json`.
- **50-day wallet** ($30, added 2026-12-10, first decision at the 2026-12-11 00:00 UTC close; Wyatt: "add everything
  you see fit"): the rule from the Mind Math Money "AI trading with Claude + TradingView" course: hold each of BTC,
  ETH and SOL while it closes above its 50-day average, cash when it closes below. A live side-by-side test of the
  course's claim (its Bitcoin backtest beat holding about 1.8 times, with a worst drop near 50%). In backtests c2/c3
  (as "T50") it did well on Bitcoin alone but lost money across 62 coins in 2022-now, and it trades about twice as often
  as the 200-day rule, so the fee costs it more. Judged with the others; see `BACKTEST.md`. State
  `state/sma50_state.json`.
- **Hold wallet** ($30, since 2026-12-08): buys BTC, ETH and SOL once and never sells. It is the yardstick: every
  strategy is judged against it, and if nothing beats it, holding is the answer. State `state/hold_state.json`.
- **Breakout basket** ($200, research only; one short Discord message on a daily close when it trades): the breakout rule on 20 big coins (BTC, ETH, SOL,
  XRP, ADA, DOGE, LINK, AVAX, DOT, LTC, BCH, XLM, ATOM, UNI, AAVE, NEAR, TRX, ETC, FIL, ALGO). Three coins trade too
  rarely to tell within months whether the rule still works live; 20 coins give a surer answer sooner.
  State `state/basket_state.json`. Its yardstick is holding its own 20 coins equally from its first decision close
  (`hold_ref`, and `hold_equity` in its history, from the 2026-12-12 close; reporting only), not the 3-coin hold
  wallet.

Kraken is only asked for prices when a new daily close is ready, about one call per second; if BTC gets no answer,
nothing else is asked that run, and the download never holds up a run for more than 90 s. The basket waits for the
next run if more than 5 of its 20 coins have no price. A wallet never decides a day it already decided, even if Kraken
sends an older day again (since 2026-12-11).

## Discord
Trend, breakout, 50-day and hold wallet buys and sells as they happen · a daily summary of every wallet after 8 PM Central
(with each wallet vs just holding over the same days, the basket vs holding its own 20 coins (since 2026-12-12), the
coins closest to a buy, closed trades so far with wins and the average trade, and
the chart read for BTC/ETH/SOL: trend from swing highs and lows daily and weekly, support and resistance, MACD 3/10/16,
the 50-day average; info only; then, since 2026-12-17, "SEC filings (info only)": new 8-K, 10-Q and 10-K
filings of Coinbase, Robinhood and Strategy (whose 8-Ks report its bitcoin buys), each posted once, no wallet reads them) ·
the Friday review's report card · an alert, once a day, if some wallet still has no Kraken prices for yesterday's close
6 hours after 00:00 UTC (since 2026-12-11; `state/runs.log` says "waiting for Kraken prices" meanwhile). The wallets
catch up by themselves when prices come back. A manual "Run workflow" with "send a test summary" ticked sends a summary at once.

## Before any real money
Judge it on months of results compared with the hold wallet, and on at least 30 closed trades. Going live would need
a real exchange account, its keys stored as secrets, and live order code. That is a separate step only the owner decides on.

**Order minimums (checked 2026-12-12, quant review):** Kraken won't take an order under 0.0001 BTC or 0.01 ETH
(Kraken support, "Overview of deposit and trade minimums"; they can change). At the 2026-12-11 close, 0.01 ETH cost
about $14.49, more than a $10 slot, so the wallets' ETH positions could not be bought on Kraken Pro as they are (the
hold wallet holds 0.007 ETH). BTC was fine (0.0001 BTC was about $4.69); SOL and the basket's coins weren't checked.
A real-money version needs every coin's slot well above its exchange minimum (ETH: $30 or more at that price, more if
ETH rises), checked coin by coin from the exchange's own limits (CCXT's `market["limits"]`; see
`../.claude/skills/ccxt-python/`), and the paper slots resized to the same amount so the paper results stay
comparable. The Kraken app's instant buy takes smaller orders but costs 1% a trade, twice the 0.5% the wallets assume.

## Setup
Repo → Settings → Secrets and variables → Actions: `DISCORD_WEBHOOK_URL` (optional). Then Actions tab →
**crypto-bot** → Run workflow once. After that it runs by itself every hour.

## Where to look
`state/runs.log` (one line per run) · the four `state/*_state.json` files (`history` = value at each close,
`log` = buys and sells) · Discord.

## History: the memecoin wallet (removed 2026-12-08)
Until 2026-12-08 the bot's main wallet scouted trending Solana coins nonstop with a $20 paper wallet, rug checks
(RugCheck, GoPlus, honeypot test) and stop-losses. Its rules showed no edge in backtest c1 and lost money on paper
(Dec 3-8: 15 closed trades, 5 wins, -$1.44; the wallet was worth about $18.51 when removed, with 2 coins, CATE and
neet, still held and not sold). It was paused that morning and removed at Wyatt's request. Its code, state and tests
are in git history before that date.

## Trade log and drop warnings (added 2026-12-18, reporting only)
- `crypto/state/trades.csv`: every buy and sell from the BTC/ETH/SOL wallets and the basket, one row each, with the
  price, profit or loss on sells, and the reason. Wallet state files keep only their last 300 trades; this keeps them all.
- Discord warning when a wallet (not the hold yardstick) falls 10%, 20%, 30%... below its highest daily value. One
  warning per step, reset at a new high. It changes no trade and stops nothing.
