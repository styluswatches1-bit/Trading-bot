# VOID backtests

## 2026-12-05: "buy the dip" entry rule (Wyatt, Google Colab)

- **Data:** 21 days of 5-minute GeckoTerminal prices, Nov 14 - Dec 5 2026, 61 Solana coins with $30k+ pools.
- **Costs:** 1% fee each way plus the app's price-impact charge.
- **Pass bar:** profit in both halves of the period AND beat random entries.

| Rule | Trades | Avg/trade after costs | Before costs | Win rate | Verdict |
|---|---|---|---|---|---|
| Old jump rule (5m rise +6% to +25%, the bot's rule until now) | 902 | **-2.31%** | -0.09% | 30% | FAIL: worse than random (p=0.983); $1,000 -> $217 |
| 1h trend | | | | | FAIL |
| 12h breakout | | | | | FAIL |
| Jump with a longer hold | | | | | FAIL |
| Dip 6% to 25% | | +0.01% | +2.27% | | Beat random (p=0.010), but costs eat it all |
| **Dip 10% to 25% (adopted)** | **226** | **+3.52%** | +5.93% | 47% | Positive after costs |

(Blank cells: not reported.) The weekly review compares live dip trades with the +3.52% (written there as +3.5%). The live bot keeps its exits: +40% take profit, -20% stop loss on value
after fees, sell after 120 minutes or if the coin turns unsafe.

**Warnings about the dip 10-25% result:**
- Concentrated: only 21 of 47 traded coins made money. Without the top 3 coins (OPCAT, SI, JOB) it
  lost **-0.73% per trade**. Note: these two numbers were measured on the **6-25% dip version**, not
  10-25%; no coin breakdown was reported for 10-25%, but expect the same reliance on a few big winners.
- The 10% threshold was picked AFTER seeing the results (6-25% only broke even after costs), so expect
  worse results live.

Limits to keep in mind:
- The backtest data has no RugCheck history, so it could not apply the safety score the bot uses; the
  live bot will skip some dips the backtest bought (and the safety score gives -10 when sellers
  outnumber buyers 1.5 to 1).
- The live bot started with the old rule's cash ($949.31 + one open coin), not a fresh $1,000 (Wyatt
  chose to skip the reset): dip trades are tagged `rule: dip-v1` in the log, so they are judged on their own.
- 21 days and 61 coins is a small sample, and the rule was picked after seeing this data. That is why
  learning is off and why it gets a recheck on prices it has never seen (see below).

**Decision:** switch the paper bot to the dip rule, rules fixed (learning off). Recheck around
2027-01-05 on fresh prices; keep the dip rule only if it is still positive after costs on data it never
saw. Paper only: this never counts toward real money.

## 2026-12-07: partial take profit (exit test, Wyatt, Google Colab)

`research/backtest_void_v2_partial_tp.py`. Same dip entries (-10% to -25%), 32 coins, Nov 17 - Dec 8 2026,
5-minute bars, $50 trades, fees and price impact included. Idea from a YouTube video (sell in stages).

| Exits | Trades | Avg/trade | Win rate | 1st half | 2nd half | Without top 3 coins | Verdict |
|---|---|---|---|---|---|---|---|
| **Live: +40% / -20% / 120 min** | 231 | **+3.93%** | 47% | +3.64% | +4.08% | +1.62% | baseline, kept |
| Sell half at +15% | 231 | +2.43% | 51% | +2.09% | +2.60% | +0.46% | FAIL |
| Sell half at +15%, rest to break-even | 239 | +1.91% | 55% | +2.57% | +1.58% | -0.11% | FAIL |
| Sell half at +10% | 231 | +2.12% | 53% | +1.90% | +2.24% | +0.36% | FAIL |
| Video: +50% / -25% / 120 min | 224 | +4.21% | 48% | +4.79% | +3.92% | +1.39% | FAIL (better overall, worse in 2nd half and without top 3) |

**Decision:** keep the live exits. Selling half early wins more often but cuts the big winners that make
the profit. The dip entry is still positive on these new dates (+3.93%, close to the first backtest's +3.52%).
Live trades so far are much worse (13 dip trades, 5 wins, -$54.82, no take profit reached, stops landing at
-23% to -36%), so the gap between backtest and live is the thing to watch at the ~2027-01-05 recheck.

## Pending: v3 live-like search

`research/backtest_void_v3_live_like.py` (one Google Colab cell, ~35 min). 1-minute prices, buys the first
minute the rule fires (like the live bot), includes the falling-knife check, checks prices twice a minute
so stops can slip like live, adds the coins the live bot traded, and replays the live trades as a check.
Tries 9 entry rules x 4 exits; picks the best 3 on the first two thirds of the 14 days and judges them only
on the last third (plus: profit without top 3 coins, beats the current bot, 25+ trades, beats random buys).
No rule changes until Wyatt sends the result and approves.
