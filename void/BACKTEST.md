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

## Pending: partial take profit (exit test)

`research/backtest_void_v2_partial_tp.py` (paste into one Google Colab cell). Same dip entries, compares the
live exits (+40% / -20% / 120 min) with selling half at +15% or +10% (optionally moving the rest's stop to
break-even) and the YouTube video's +50% / -25%. Pass: profit per trade above 0 and above the live exits,
in both halves and without the top 3 coins. No rule changes until Wyatt sends the result and approves.
