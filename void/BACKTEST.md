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

## 2026-12-07: v3 live-like search (Wyatt, Google Colab)

`research/backtest_void_v3_live_like.py`. 40 coins (4 of them added because the live bot traded them),
Nov 24 - Dec 8 2026, 1-minute prices, buys the first minute the rule fires, prices checked twice a minute,
1% fee each way plus price impact. Train: Nov 24 - Dec 3 11:53 UTC. Test: after that (includes the live bot's days).

**The test matches live:** the 13 live dip trades replayed at the same minutes with the live exits gave
-8.13%/trade (live: -8.44%). Stop losses averaged -23.0% (live: -25.8%). The rule fired within 3 minutes
on 9 of the 13 live buys.

| Combination | Train trades | Train avg | Test trades | Test avg | Test without top 3 coins | vs random buys | Verdict |
|---|---|---|---|---|---|---|---|
| Current bot (dip-v2, +40% / -20% / 2 h) | 40 | +10.58% | 100 | **-0.89%** | -4.22% | | reference |
| Best on train: dip-v2 + trailing stop | 41 | +12.78% | 98 | -4.70% | -6.91% | p=0.94 | FAIL |
| 5-minute-bar timing (old tests) + current exits | 67 | +12.00% | 146 | -0.72% | -3.70% | p=0.33 | FAIL |
| 5-minute-bar timing + hold 4 h | 60 | +11.47% | 134 | +0.16% | -3.08% | p=0.20 | FAIL |

**Result: nothing passed (36 combinations).** Every dip rule looked strong on the train days (+5% to +18% a
trade) and about break-even or worse on the test days, where the dip buys were no better than random buys.
Most likely reason: the test can only see coins that are still busy today, so their older dips look like they
always bounced (survivorship). The newest days are closest to live. This is probably also why the earlier
+3.52% and +3.93% results were too good.

Ideas only (not judged: under 30 train trades, or noticed after seeing all results): waiting for a +4% bounce
(+18.37% train / +2.90% test, 21 / 54 trades); holding up to 4 hours beat 2 hours on the test days for 8 of 9
entry rules but lost to it on the train days for all 9.

**Decision:** no rule change (nothing passed). Use this v3 script for the ~2027-01-05 recheck, on days it has
never seen. Paper only: nothing here supports real money.

## 2026-12-08: v4 point-in-time (GitHub Actions; `research/results/void_v4_results.md`)
Coins the live bot actually watched Dec 4-8 (from every saved state), only at minutes it watched them while
RugCheck-clean and 1+ day old: 101 coins incl. coins that died since. Live check: replaying the 13 live trades gave
-8.13%/trade vs live -8.44%.
- Current rule (dip-v2, +40/-20/2h): 53 trades, -8.89%/trade, win 25%, random-buy p 0.92; $1,000 wallet -> $778.
- Nothing made money on either half with 25+ trades: **nothing passed**. Almost all 60 combinations lost money.
- Only DEEP (5m drop 15-35% + knife check) was positive overall (+5% to +16%/trade, 26-27 trades), but negative on
  the first half and -20% to -31% on coins still alive today.
- **Pre-registered for the next re-run on days after 2026-12-08 05:00 UTC (not looked at yet):** DEEP+WIDE and
  DEEP+LONG. Pass there = profit per trade, 25+ trades, beats random buys (p < 0.05).
No rule change.

## 2026-12-08: bot paused (no new buys)
Wyatt OK'd pausing new buys (`void/PAUSE`): the dip rule lost money in v3-v5 and on paper (17 dip trades, 5 wins,
-$102). The bot keeps watching and saving states for the Friday forward test; it resumes only if a rule passes there.

## Forward test (v6), ready 2026-12-08
`research/backtest_void_v6_forward.py` (GitHub: Actions -> void-forward-v6 -> Run workflow) runs v4's live-like test on
NEW days only (after 2026-12-08 06:00 UTC) and judges the two rules written down on Dec 8 (DEEP+WIDE, DEEP+LONG:
25+ trades, profit per trade, better than random buys p < 0.05; "waiting" until 25 trades). Made stricter on
Dec 8, before the first run: it must also make money in at least 2 separate weeks with 8+ trades each, so one hot
week can't create a false winner; each run logs the week's market mood (median watched coin: hot/flat/cold). One line per run in
`research/results/void_forward_log.md`. Runs every Friday 4:17 PM Central (Wyatt asked on Dec 8); first run Dec 11.

## 2026-12-08: v5 young coins (GitHub Actions; `research/results/void_v5_results.md`)
Same simulator and rules as v4 (minus OLDCOIN) on coins the bot watched while RugCheck-clean and 1 hour to 1 day old:
312 coins with prices (only 2 still have $50k+ pools today). Stricter bar: pass both ways, random-buy p < 0.01.
- Every one of the 55 combinations lost money over Dec 4-8 (-1.3% to -16%/trade); nothing made money on either half.
- Current rule on these coins: 382 trades, -8.86%/trade, win 25%; a $1,000 wallet would have been wiped out.
**Nothing passed.** The safety score's 1-day age rule is protecting the bot; no reason to loosen it.

## v4 design notes

`research/backtest_void_v4_point_in_time.py`, run by `.github/workflows/void-backtest-v4.yml` (no Colab needed).
Uses the coins the live bot actually watched (every saved `void/state/state.json` since 2026-12-04), including
coins that died, only at minutes when the bot watched them and they were RugCheck-clean and 1+ day old. Same
trading math as v3. 12 entries x 5 exits; picks the best 3 on one half and judges them on the other, both ways.
Results: `research/results/void_v4_results.md` and the VOID Discord channel. No rule changes without Wyatt.
