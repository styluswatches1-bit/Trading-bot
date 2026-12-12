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

## c2, run 2026-12-04 (research/backtest_c2_crypto_trend.py)
Slow trend-following on BTC/ETH/SOL, daily closes 2017-2026, costs 0.3% per side. Pass bar (set in
advance): in 2022-2023 AND 2024-now, profit, coin flip p < 0.05, smaller worst drop than holding.
Coin flip = the same in/out pattern slid to random start dates (1,000 runs).

Result: NOTHING passed the bar. Every strategy failed on the coin-flip check in at least one period
(p mostly 0.05-0.2: about 2 years and 20-40 trades per period is too little to rule out luck).
But the pattern is much better than the memecoin rules:
- Holding lost in both periods (BTC -11% / +0%, ETH -39% / -41%, SOL -43% / -48%), while most trend
  strategies made money with far smaller drops. All four BTC versions made money in both periods:
  T50 +13% / +83%, T100 +39% / +60%, T200 +93% / +46%, BRK +15% / +71%.
- T200 (the 200-day rule the stock bot already uses): BTC +93% / +46% (drops -19% / -33% vs holding
  -67% / -64%), ETH +23% / +27%, SOL +148% / -18%.
- Weak spots: T100 SOL and BRK ETH lost in both periods; ROT made +289% then lost 32%.
Verdict: promising, not proven. Better than the current rules on every count, but not shown to be
more than luck. Choosing the best-looking version after seeing results would be curve-fitting, so
any paper test should use a rule picked for an outside reason (e.g. T200, already backtested on stocks).

## c3, run 2026-12-08 on GitHub (research/backtest_c3_trend_many_coins.py)
200-day trend rule (T200, fixed in advance) on 62 Yahoo coins that were big at some point since 2018, incl. faded
and crashed ones (EOS, NEO, LUNC, FTT, CEL, SRM...). Equal money per coin, cash when out, 0.3% per side.

| Rule | 2022-2023 rule vs hold | 2024-now rule vs hold | 2022-now combined | Coin flip p (22-23 / 24-now) |
|---|---|---|---|---|
| **T200 (the test)** | -12% vs -61% | -41% vs -18% | -49% vs -70% | 0.181 / 0.986 |
| T100 (ref) | -13% vs -61% | -25% vs -18% | -41% vs -70% | 0.032 / 0.675 |
| T50 (ref) | -2% vs -61% | -8% vs -18% | -28% vs -70% | 0.000 / 0.349 |
| BRK 20/10 (ref) | -2% vs -61% | +34% vs -18% | +16% vs -70% | 0.045 / 0.083 |

Verdict: T200 FAILED (lost money 2022-now; timing not better than random). Trend rules cut losses on most coins
(beat holding on 77-89% of coins) but did not make money on this alt-heavy list. BRK was the only one with a
profit; it was reference-only, so c4 checks it on unseen years (2018-2019, 2020-2021).

## c4, run 2026-12-08 on GitHub (research/backtest_c4_breakout_holdout.py)
BRK 20/10 (picked from c3's reference rules) judged on years c3 never judged, bar fixed in advance: made money,
smaller worst drop than holding, coin flip p < 0.05, in BOTH periods.

| Period | Coins | BRK | Holding | BRK worst drop | Holding worst drop | Coin flip p |
|---|---|---|---|---|---|---|
| 2018-2019 | 34 | +23% | -72% | -37% | -91% | 0.002 |
| 2020-2021 | 48 | +1118% | +2313% | -32% | -69% | 0.000 |

Verdict: **PASS** in both unseen periods. With c3 (2022-2023 -2% vs -61%; 2024-now +34% vs -18%), BRK made money
or nearly broke even with far smaller drops in all four periods since 2018. c5 checks robustness (costs, delay,
nearby settings) and Solana-tradable coins. No change to the crypto bot without Wyatt's OK.

## c5, run 2026-12-08 on GitHub (research/backtest_c5_breakout_robust.py)
Robustness of BRK 20/10 (checks fixed in advance; each needs money made in 3+ of 4 periods and coin flip p < 0.10 in
3+ of 4). First run accidentally dropped 2018-2019 (60-day history rule); corrected run uses 30 days as c4.

| Version | 2018-2019 | 2020-2021 | 2022-2023 | 2024-now | Check |
|---|---|---|---|---|---|
| Holding | -72% | +2313% | -61% | -17% | |
| Base 20/10, 0.3% | +23% | +1118% | -2% | +34% | (c4 PASS) |
| A. 20/10, 1% cost | +3% | +890% | -18% | -0% | FAIL |
| B. 20/10, 2-day delay | +2% | +1043% | -6% | +39% | ok |
| C. 10/5 | +70% | +1001% | -24% | -12% | FAIL |
| C. 30/15 | +14% | +1711% | -3% | +75% | ok |
| C. 55/20 | -20% | +1255% | +11% | +23% | FAIL (timing p 0.38 / 0.17) |

Verdict: NOT robust (A and C fail). Solana coins, information only: 2024-now +63% vs holding -55%; 2025-now -32% vs
holding -83%. Candidate for a paper test only with cheap trades and only with Wyatt's OK.

## Paper test started 2026-12-08 (Wyatt approved): breakout wallet
BRK 20/10 on BTC, ETH and SOL, $10 per coin, 0.3% per buy/sell (the live paper wallets charge 0.5% since the 2026-12-11 close, limit orders per c12; see README), decided and filled at the 00:00 UTC daily close
(`crypto/trend.py`, next to the 200-day trend wallet). Written down in advance, before any live result:
- Judge after 6 months (about 2027-06-08), not before: these rules trade a few times a year per coin, so weeks
  of results mean little.
- It counts as working if, by then, it made money OR lost clearly less than holding BTC/ETH/SOL equally, with a
  smaller worst drop than holding.
- Added 2026-12-12 (quant review, Wyatt OK), before this wallet's first trade: with fewer than 10 closed trades by
  then, the verdict is "not enough data", not a pass. A wallet that sits in cash through a falling market loses less
  than holding without showing anything about the rule. (BTC/ETH/SOL averaged about 11 closed trades per 6 months
  in c10, so 10 is reachable.) Information only, next to the bar: the weekly forward check
  (`research/forward_check_crypto.py` -> `research/results/crypto_forward_check.md`) shows whether the wallet's
  timing beat random timing on its live days (the backtests' coin flip). It doesn't change the bar.
- Real money is a separate decision for Wyatt, and only after that.

Fill timing (noted 2026-12-12, quant review): c2-c11 decide at the close and trade at the NEXT day's close; the live
wallets fill at the close they decide on (c12 tested that timing with hourly fills). So live results won't line up
one-to-one with c2-c11, which are the cautious side (c5: one more day of delay lowered results in 3 of 4 periods).
Compare live results with c12 where possible.

## c6, run 2026-12-08 on GitHub (research/backtest_c6_breakout_new_coins.py)
63 coins never used by any earlier test (bar fixed in advance: smaller drop than holding in every period, money
made in 3+ of 4, coin flip p < 0.05 in 3+ of 4; the original coins met this bar in c4/c5).

| Period | Coins | BRK | Holding | BRK drop | Hold drop | p | BRK+BTC fix | fix p |
|---|---|---|---|---|---|---|---|---|
| 2018-2019 | 9 | +63% | -91% | -57% | -97% | 0.020 | -3% | 0.389 |
| 2020-2021 | 30 | +2164% | +2988% | -27% | -67% | 0.000 | +1481% | 0.001 |
| 2022-2023 | 54 | +6% | -42% | -45% | -79% | 0.041 | +49% | 0.000 |
| 2024-now | 63 | -24% | -60% | -63% | -85% | 0.418 | -4% | 0.014 |

Verdict: **BRK PASSED on never-used coins** (second independent pass after c4). The Bitcoin-trend fix (new buys only
while BTC is above its 200-day average) did NOT pass its pre-set test (worse than BRK in 2018-2019; made money in
only 2 of 4), although it helped a lot from 2022 on (also on the original coins, reference only: +28% and +56%).

## c7, run 2026-12-08 (research/backtest_c7_breakout_other_markets.py)
BRK 20/10 on 50 stock, bond, gold, oil and currency ETFs, 2007-now, 0.1% per buy/sell (bar fixed in advance).
Periods 2007-09 / 2010-14 / 2015-19 / 2020-22 / 2023-now: BRK +4% / +3% / +4% / +11% / +11% vs holding -2% / +49% /
+35% / +11% / +65%; drops always far smaller; coin flip p 0.091 / 1.000 / 0.931 / 0.028 / 0.998.
Verdict: **FAIL** (timing beat random in only 1 of 5). The S&P-trend fix also failed. So the breakout's edge is
specific to crypto, which trends much harder than stocks; don't use it for the stock bot.

## c9, run 2026-12-08 (research/backtest_c9_breakout_third_set.py)
A third never-used set: 58 smaller coins (DCR, KMD, HIVE, NEXO, HNT, JASMY, CFX, ...). Bar fixed in advance (as c6).
| Period | Coins | BRK | Holding | BRK drop | Hold drop | p | BRK-VOL | VOL drop | VOL p |
|---|---|---|---|---|---|---|---|---|---|
| 2018-2019 | 18 | -27% | -93% | -49% | -96% | 0.074 | -10% | -32% | 0.028 |
| 2020-2021 | 36 | +919% | +1425% | -32% | -64% | 0.000 | +368% | -15% | 0.000 |
| 2022-2023 | 56 | -5% | -42% | -51% | -80% | 0.778 | -2% | -39% | 0.086 |
| 2024-now | 58 | -13% | -85% | -55% | -92% | 0.165 | -1% | -38% | 0.002 |

Verdict: **BRK FAILED** on these coins (made money only in the 2020-21 bull) although it lost far less than holding.
Volatility sizing (trade size = 60% / the coin's 30-day volatility, at most a full position) cut losses and drops in
every period and beat random timing in 3 of 4, but still made money in only 1 of 4, so it did not pass. Takeaway:
the breakout needs coins with real, lasting trends (bigger coins); on small fading coins it only loses less.

## c8, run 2026-12-08 (research/backtest_c8_breakout_6h.py)
Daily vs every-6-hours breakout (same 20/10-day spans) on 58 Coinbase-listed coins, Coinbase 6-hour bars, 0.3% cost.
| Period | Coins | DAILY | 6H | Holding | DAILY drop | 6H drop | DAILY p | 6H p |
|---|---|---|---|---|---|---|---|---|
| 2019-2020 | 6 | +257% | +233% | +260% | -31% | -26% | 0.013 | 0.019 |
| 2021-2022 | 24 | +22% | +65% | -28% | -52% | -41% | 0.404 | 0.065 |
| 2023-now | 56 | +95% | +74% | +23% | -48% | -48% | 0.000 | 0.000 |
Verdict: 6-hour checks are **NOT better** (more profit in 1 of 3), so the paper wallet's once-a-day design stays.
Side note: on Coinbase-listed (bigger, vetted) coins the daily breakout made money in all 3 periods.

## Added 2026-12-08 (Wyatt: fix the risks): hold wallet and breakout basket
- Hold wallet: BTC/ETH/SOL bought once, never sold ($10 each): the live yardstick for the trend and breakout wallets.
- Breakout basket: the same BRK 20/10 on 20 big Kraken coins ($10 each, quiet). Written down in advance: after 6
  months (about 2027-06-08) the rule counts as still working live if the basket made money OR lost clearly less than
  holding its 20 coins equally, with a smaller worst drop. It trades ~7x more often than the 3-coin wallet, so this
  verdict is much surer than the 3-coin wallet's alone.
  Added 2026-12-12 (quant review, Wyatt OK), before the basket's first trade: with fewer than 30 closed trades by
  then, the verdict is "not enough data", not a pass. Its yardstick, holding its own 20 coins equally from its first
  decision close (2026-12-08, one 0.3% buy, as the hold wallet paid), is tracked from the 2026-12-12 close on
  (`hold_ref` and `hold_equity` in its state file); before, the dashboard compared it with the 3-coin hold wallet.

## Paper test added 2026-12-10 (Wyatt: "add everything you see fit"): 50-day wallet
The rule from the Mind Math Money "AI trading with Claude + TradingView" course: hold a coin while its daily close is
above its 50-day average, cash when it closes below (always long or flat; the course decides on candle closes). The
course's TradingView backtest ran it on Bitcoin from May 2015 and reported about 1.8x the buy-and-hold result after
fees, with a worst drop near 50% (holding: about 83%) and about 70% losing trades. Our own tests already ran it as
T50: c2 (BTC/ETH/SOL, 0.3%) BTC +13% in 2022-2023 and +83% in 2024-now vs holding -11% and +0%, but no version
passed the coin-flip check; c3 (62 coins, reference only) -2% and -8% vs holding -61% and -18%, about twice the
trades of T200. No new backtest was run for it: these coins' prices have been used many times (see SCOREBOARD), so
the honest test is forward. $10 per coin on BTC/ETH/SOL, 0.8% per buy and sell, first decision at the 2026-12-11
00:00 UTC close (`crypto/trend.py`, wallet "sma50"). [Dec 11 note: the fee for every wallet became 0.5% from the
next close, after backtest c12 (limit orders); at that point this wallet had made one decision, stay in cash, and no
trade. The bar below is unchanged.] Written down before any live result:
- Judge it on 2027-06-08 with the breakout wallet, over the same days as the trend, breakout and hold wallets.
- It counts as working if it made money OR lost clearly less than the hold wallet, with a smaller worst drop than
  the hold wallet (the breakout wallet's bar). It backs up the course's claim only if it also beat the hold wallet's
  return.
- With fewer than about 10 closed trades by then, the verdict is "not enough data", not a pass.
- It is not a real-money candidate by itself: c3 found the same rule lost money across many coins.
