# Trading-bot (paper trading)

- **`rules/`: stock bot.** Rules-first ETF system (core QQQ/gold-style 200-day switch + up to 3 tested
  short-term sleeves), from the "ALPHA" course plan. Setup and safety: `rules/README.md`.
- **`crypto/`**: crypto paper bot: BTC/ETH/SOL wallets that decide once a day. (The VOID meme coin bot and the crypto bot's memecoin wallet were removed on Dec 8, 2026.)
- **`research/`**: Colab backtests. `backtest_v9_rules_first.py` picks what the rules bot trades.
- **`chartread/`**: the AI trading course's chart read (trend from swing highs/lows, support/resistance, MACD 3/10/16,
  daily vs weekly). Info only: both bots show it in Discord and on the Flow screen; no rule uses it.
- **`tradingview/`**: a TradingView indicator that draws the bots' own buy/sell points (info only).
- **`old-bot/`**: the retired Claude agent stock bot (Dec 2–7, 2026), kept for reference.
