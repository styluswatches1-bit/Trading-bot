# Your bots on a TradingView chart (info only)

`bot_rules.pine` is a TradingView indicator that draws where the paper bots buy and sell, using the same rules as
the bots (added 2026-12-10, from the AI trading course Wyatt sent). It changes nothing in the bots; it only lets you
see and check their rules on a chart.

## Add it (about 2 minutes)
1. Open the file on GitHub:
   https://github.com/styluswatches1-bit/Trading-bot/blob/main/tradingview/bot_rules.pine
   and tap the copy button ("Copy raw file").
2. Open tradingview.com, open a chart, and open the **Pine Editor** (the tab at the bottom of the chart).
3. Delete what's in the editor, paste, then press **Save** and **Add to chart**.
4. Pick a **daily (1D)** chart of one of the bots' symbols:

| Symbol | What you'll see |
|---|---|
| QQQ or GLD | The stock bot's core: green background = it holds QQQ, orange = it holds gold. "QQQ"/"GLD" tags where it switches |
| AAPL or IEF | The 20/50 crossover sleeve: BUY, SELL and STOP tags, plus the 20- and 50-day averages |
| XLI | The dip-buy sleeve: BUY, SELL and STOP tags, plus the 200- and 5-day averages |
| BTCUSD, ETHUSD, SOLUSD (Kraken) | All three crypto wallets: T = trend (200-day), B = breakout (20/10), 50 = the 50-day wallet |

Green tag below a candle = buy; red or orange tag above = sell. The box in the top right says what the bot holds now
and what would make it trade next. On other symbols, choose a rule under the indicator's settings ("Show").

## Good to know
- Signals are decided at the **daily close**. The stock bot then buys or sells at the next morning's open; the crypto
  wallets fill at that close.
- TradingView's prices come from other feeds than the bots' (Alpaca IEX for stocks, Kraken for crypto), so once in a
  while a tag can land a day away from the bot's real trade. The bots' own logs (Discord, Flow screen) are the record.
- Tags before a bot started (stock bot Dec 7, 2026; crypto trend wallet Dec 4, breakout Dec 8, 50-day Dec 11) show
  what the rule would have done, not real trades.
- Sizes aren't drawn: the stock bot also shrinks its core when the market is jumpy and halves sleeve buys on volatile
  days.
- If a bot rule ever changes (not before the March 8, 2027 check), this file must be updated too;
  `tests/test_tradingview.py` fails until it is.
