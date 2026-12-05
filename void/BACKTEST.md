# VOID backtests

## 2026-12-05: "buy the dip" entry rule (Wyatt, Google Colab)

- **Data:** 21 days of 5-minute GeckoTerminal prices, Nov 14 - Dec 5 2026, 61 Solana coins with $30k+ pools.
- **Costs:** 1% fee each way plus the app's price-impact charge.
- **Rule tested:** buy when the 5-minute price change is between -10% and -25%. (The live bot keeps its
  exits: +40% take profit, -20% stop loss on value after fees, sell after 120 minutes or if unsafe.)
- **Result:** about **+3.5% per trade** after costs. This is the number the weekly review compares the
  live paper results against.
- **Full results table:** not included in the change request; add the other numbers (trade count, win
  rate, the old momentum rule's result on the same data, etc.) here from the Colab notebook.

Limits to keep in mind:
- The backtest data has no RugCheck history, so it could not apply the safety score the bot uses; the
  live bot will skip some dips the backtest bought (and the safety score gives -10 when sellers
  outnumber buyers 1.5 to 1).
- 21 days and 61 coins is a small sample, and the rule was picked after seeing this data. That is why
  learning is off and why it gets a recheck on prices it has never seen (see below).

**Decision:** switch the paper bot to the dip rule, rules fixed (learning off). Recheck around
2027-01-05 on fresh prices; keep the dip rule only if it is still positive after costs on data it never
saw. Paper only: this never counts toward real money.
