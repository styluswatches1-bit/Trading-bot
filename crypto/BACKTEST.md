# Crypto bot backtest results (for the weekly review and the owner)

## c1, run 2026-12-04 (research/backtest_c1_crypto_bot.py)
Bot buy/sell rules on 15-minute GeckoTerminal prices, 2026-09-06 to 2026-12-05, costs 1.5% per side,
$20 wallet, $2 per coin. Coin flip = same trades on the same coins at random :00/:30 times (1,000 runs).

| Group | Exits | Trades | Avg/trade | Win | Worst | Coin flip | p | $20 wallet |
|---|---|---|---|---|---|---|---|---|
| BIG (23 coins, median buy-and-hold -43%) | 30-sec watch | 569 | -4.44% | 24% | -18% | -4.27% | 0.698 | $9.45 |
| BIG | 30-min checks | 555 | -4.01% | 24% | -28% | -4.13% | 0.395 | $9.91 |
| SMALL (20 coins with enough history, median buy-and-hold +96%) | 30-sec watch | 435 | -5.88% | 34% | -18% | -3.60% | 0.999 | $9.29 |
| SMALL | 30-min checks | 396 | -3.20% | 36% | -48% | -2.32% | 0.737 | $9.45 |

What it says:
- Every version FAILED. The buy rules did no better than random timing (BIG, and SMALL with 30-min
  checks), and with 30-second watching on SMALL coins they did clearly WORSE than random (p 0.999).
- Before costs the average trade is about -1.4% (BIG) to -0.2% (SMALL, 30-min): no edge. The ~3%
  round-trip cost on a $2 trade turns that into a steady loss; every wallet ended near the $10 kill switch.
- 30-second watching caps the worst loss (-18% vs -48%) but sells on short dips more often, so on SMALL
  coins it lost more per trade (-5.88% vs -3.20%). The wallet result was about the same (~$9.3-9.5).
- Even on SMALL coins that more than doubled (survivors only: coins that died are missing, so real
  results are probably worse), the bot lost about half the wallet.
- The BIG group includes stablecoins and wrapped/staked coins that never trigger; the period was a
  falling market for big coins (median -43%).
Verdict: no evidence of an edge. Do not consider real money on these rules. Tuning settings to fit
this one test would be curve-fitting; a different strategy would need its own test first.
