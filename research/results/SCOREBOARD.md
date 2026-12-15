# Research scoreboard

Wyatt's goal: keep testing until something is close to right, getting closer each test. To keep that honest,
only results on data a test had NEVER seen count as progress; stress tests on old data can only find weak spots.
Every pass bar was written in the script before it ran. Paper only; no bot rule changes without Wyatt.

| Date | Test | Never-seen data? | Result | Closer? |
|---|---|---|---|---|
| Dec 7 | v3: meme coin rules, 1-minute, live-like (today's busy coins) | partly | nothing passed; matched the live bot within 0.3 points | tool ready |
| Dec 8 | v4: meme coin rules on the coins the bot really watched (1+ day old) | yes | FAIL: all 60 combos lost money | no |
| Dec 8 | v5: same, young coins (1 hour-1 day old) | yes | FAIL: all 55 combos lost money | no |
| Dec 8 | c3: 200-day trend rule, 62 big coins, 2022-now | yes | FAIL: lost money (less than holding) | no |
| Dec 8 | c4: 20-day breakout, unseen years 2018-2021 | yes | **PASS**: made money in both, drops about half of holding | **yes, first pass** |
| Dec 8 | c5: breakout stress test (costs, delay, settings) | no | NOT robust at 1% cost or 10/5, 55/20 | found weak spots |
| Dec 8 | c6: breakout on 63 never-used coins | yes | **PASS**: same bar as the original coins | **yes, replicated** |
| Dec 8 | c6: Bitcoin-trend fix for down years | yes | FAIL: big help in 2022-now, hurt 2018-19 | no |
| Dec 8 | c7: breakout on 50 stock/bond/gold ETFs since 2007 | yes | FAIL: small profits, smaller drops, but timing no better than random in 4 of 5 periods; S&P-trend fix failed too | no: the edge is crypto-specific |
| Dec 8 | c9: breakout on a third set of 58 smaller coins | yes | FAIL: lost far less than holding (holding -93%/-42%/-85% in 3 periods) but made money only in the 2020-21 bull | no: works on bigger coins, not small fading ones |
| Dec 8 | c9: sizing trades by volatility | yes | FAIL (pre-set bar): cut losses in every period and drops by a third, but still made money in only 1 of 4 | partly: safer, not profitable on weak coins |
| Dec 8 | c8: check every 6 hours instead of daily (Coinbase 6-hour bars) | yes | NOT better (more profit in only 1 of 3 periods); daily is fine. Daily breakout on 58 Coinbase-listed coins made money in all 3 periods (+257% / +22% / +95% vs holding +260% / -28% / +23%) | yes: confirms the live wallet's daily design |
| Dec 8 | f1: homemade options flow (the "Flow Bot" TikTok idea): buy calls the morning after unusual call buying, 30 big stocks, Alpaca option data Mar 2024-Dec 2025 | yes (check window) | FAIL: lost money in tune (614 trades, 32% wins, -4.0% a trade, PF 0.85) and check (388 trades, 33% wins, -1.3%, PF 0.95); no better than random calls on the same stocks; 2026 locked test not run | no: unusual volume carried no edge in daily data |
| Dec 8 | v10: stock bot drop controls on the approved bot (volatility, account brake, both, 100-day switch) | partly (2023-24 check; 2025-now already seen) | **volatility control PASSED** all 3 pre-set rules: worst drop 22.5% -> 17.5% (2012-22) and 11.4% -> 8.9% (2023-24) for ~1.2-1.7 pts/yr less return; brake, both and 100-day FAILED. Nothing alone gets under 10%: real money should be at most ~55% in the bot | yes: first drop fix that passed |
| Dec 8 | v11 (idea #1): core spread over 7 assets (SPY, EFA, EEM, IEF, VNQ, DBC, GLD), each while above its 200-day | partly (2023-24 check) | FAIL: drops halved (2012-22 -8.0% vs -16.1%) but returns fell ~2/3 (+4.1%/yr vs +11.1%), so less return per unit of drop than the live bot; a per-asset volatility version was worse. Putting ~55% of the money into the current bot beats it | no: keep the QQQ/gold core |
| Dec 10 | c10: at the real 0.8% fee, slower breakouts (30/15, 55/20) or the 200-day trend vs the live 20/10, on the 63 c6 coins | yes (30/15, 55/20, T200 never run there) | FAIL: nothing passed. 30/15 came closest (beat 20/10 in 3 of 4 periods, but random-beating timing in only 2 of 4). Limit orders (0.4%) instead of market orders lifted the live 20/10 in every period (BTC/ETH/SOL 2024-now +19% vs +0%) | no new rule; the fee matters more than the rule |
| Dec 10 | c11: volatility sizing for the live breakout on the 63 c6 coins at 0.8% | yes (sizing never run there) | FAIL (pre-set bar): more return per unit of drop in only 2 of 4 periods. It did cut every drop (e.g. 2024-now -48% vs -68%) and lost less in both down periods (2022-23 +10% vs -8%; 2024-now -13% vs -37%), with random-beating timing in 4 of 4, but gave up most of the bull run (2020-21 +542% vs +1865%) | no: a safety dial (smaller drops, smaller gains), not more profit |
| Dec 11 | c12: limit orders vs market orders on the live 20/10 breakout, counting missed fills (Coinbase hourly prices; order style, not a rule) | yes (hourly fills never tested) | **PASS**: limit orders filled ~97% of the time within 6 hours; average cost per trade 0.46% (BTC/ETH/SOL) and 0.49% (basket) vs 0.80% for market orders; more money than market in every period; all 4 neighbor settings cheaper too. About 80% of c10's ideal saving is real | yes: cheaper orders are the clearest improvement found; no bot changed |
| Dec 11 | v12: two published challengers vs the live stock bot, judged on the years after publication: Dual Momentum (Antonacci 2014; judged 2015-now) and Vigilant Asset Allocation G4 (Keller & Keuning 2017; judged 2018-now). Plus two ideas borrowed from them on the plain core | yes (post-publication years; published settings, nothing tuned) | **FAIL both**: Dual Momentum +6.6%/yr, worst drop -32.0% (as deep as SPY's), r/d 0.21; VAA +4.5%/yr, -20.3%, r/d 0.22; live bot over the same years r/d 0.73 / 0.86 (+11.9% / +14.0%/yr, -16.3%), SPY 0.39 / 0.41. Borrowed: safe asset by momentum (GLD/IEF/SHY) did not help; monthly switch helped the plain core (2012-22 r/d 0.68 vs 0.54) | no: the bot beat both famous strategies by a wide margin (its rules were picked on 2012-22, a head start in part of those years, but not one this size) |
| Dec 11 | v12b: v12's monthly switch re-tested on the live bot (with its volatility control) | partly (2023-24) | FAIL: 2012-22 r/d 0.71 vs 0.69 (needed 0.76); 2023-24 2.57 vs 2.44; 2025-now (seen) +4.7%/yr vs +10.2% | no: the volatility control already does that job; keep the daily switch |
| Dec 12 | v13: "half size on volatile days" sized at the buy, as the live bot does it (v9/v10 resized every day of a trade), vs full size; plus a luck check (Deflated Sharpe) on the live bot | partly (2023-24 check) | FAIL (pre-set bar: beat full size in both periods): sized at the buy it barely matters (2012-22 r/d 0.69 vs 0.67; 2023-24 2.54 vs 2.60). Luck check: the bot's edge over its SPY exposure is positive in all 3 periods (Sharpe +0.66 / +0.49 / +0.57 a year) but scores 0.50-0.78 (2012-22 at N = 40 / 10 tries: 0.50 / 0.73), short of the 0.95 that would rule out luck | no: half size stays ON (Wyatt left it to Claude, Dec 12): turning it off isn't better either (worse in 2 of 3 periods), and half size keeps drops slightly smaller (-16.0% vs -16.8% in 2012-22). The bot's edge is not proven yet |
| Dec 15 | v14: does the live stock bot beat a coin flip? 1000 random-timing copies with the same exposure (core stretches shuffled, sleeve trades moved), Sharpe percentile; plus 3 fixes (A core only, B turn of month, C sector rotation) | partly (2023-24 check) | live bot beats 91% of copies in 2012-22 (where its rules were picked), 36% in 2023-24, 80% in 2025-now (seen): misses the pre-set mark (90% / 75%). All 3 fixes FAIL; none ranks as high as the live bot | no: keep the bot as is |
| Dec 15 | v15: 2 more fixes, pushed while v14 was still running: D pre-holiday days, G Halloween / sell in May | partly (2023-24 check) | FAIL both (D 90% / 34%, G 89% / 49%); neither beats the live bot | no |
| Dec 15 | v16: the live bot, unchanged, on 2006-2011, years no earlier stock test ever loaded (v9 started its prices in 2011) | **yes** | FAIL: beats 12% of copies over 2006-11; 91% in the 2008-09 crash (+13.1%/yr while SPY lost 10.3%/yr) but 0% in 2006-07 + 2010-11, worse than all 1000 copies (whipsaw: it sells after drops and buys back after rises). Self-checks: same switches as the usual run every day from 2012-07 | **yes: the bot is crash insurance, not an everyday edge** |
| Dec 15 | v17: every idea fixed before v16 (8: monthly switch, 100-day core, account brake, half size off, turn of month, sector rotation, pre-holiday, Halloween), once, on 2006-11; strict bar for 8 tries (97.5% / 90% without 2008-09 / nudges 90%) | **yes** | FAIL all 8 (luck rate of the bar measured at 10% for 8 tries). Closest: Halloween 97% / 98% (needed 97.5%), nudges passed; but it failed on 2012-24 (v15). Live bot reference 13% / 0% / crash 93% | no: the clean 2006-11 data is now used up |
| Dec 15 | v18: the core rule's logic (index above its 200-day else cash, live volatility control, 70%, 10% band) on the S&P 500 index 1928-2005: Great Depression, 1937-42, 1966-82, 2000-02 vs normal years (Wyatt: "data from depressions") | **yes** (never used) | **PASS all 3**: beats 97% of copies in the 4 down windows, 98% in normal years, 100% overall. 1929-32: -3.1%/yr, worst drop -24% vs S&P -27.7%/yr, -86%. 1966-82: +2.6%/yr, -11% vs +2.4%/yr, -48%. Weakest: 2000-02 (19% of copies, though -16% vs -49% drop). Price-only; old index data (stale prices) tends to flatter trend rules | yes: the core logic holds up through depressions |
| Dec 15 | v19: the same core rule on Japan, Germany, UK and Hong Kong indexes through 2011 (Japan's lost decade, dot-com, 2008) | **yes** (never used) | P1 long down markets PASS (3 of 4 beat 90%: Japan 97%, Germany 99%, Hong Kong 93%; UK 48%). P2 normal years FAIL (2 of 4 beat 75%: Japan 88%, Hong Kong 81%; Germany 70%, UK 17%). Japan 1990-2003: -0.4%/yr, worst drop -22% vs Nikkei -8.9%/yr, -80% | yes: crash insurance outside the US too |
| Dec 15 | v20: can the bot beat a coin flip in UP years? (Wyatt). Score = average index return per day held in up years vs 1000 coin flips, on 11 country indexes from 1995 no test ran these rules on. Fixes: 200-day buffer (exit 3% below; nudged 2%, 5%) and the live dip rule (imported from rules/signals.py) on the index | yes (rules never run there) | FAIL both. The plain 200-day rule picked worse days than random in up years in all 11 markets (0 of 11 at 75%+; 6.5 vs 8.1 bp a day held); the buffer changed nothing (0 of 11); the dip rule 2 of 11 (needed 7) | yes: the up-market lag is the built-in cost of the crash protection, in every market |
| Dec 15 | v21: size menu, no pass mark. The live bot with 70% / 85% / 100% of the money in the market (no borrowing, idle cash in T-bills) vs SPY and QQQ held, 2006-now | partly (2006-11 never seen) | 2006-now: TODAY +10.6%/yr, worst drop -16.7% = SPY +10.6%/yr, -55.4%. 100% in: +12.0%/yr, -23.2% (beats SPY by 1.4 points a year, loses 2012-22 by 0.7). T-bill cash adds ~1 point a year only when rates are high (2023-now), ~0 over 2006-now. For the 10% real-money limit: ~55% of the money in TODAY, 40% in the 100% version | yes: the bot already matches the S&P's return with a third of its worst drop; more size buys a little more return for a lot more drop |

## Where things stand
- **Stock bot vs a coin flip (v14-v19, Dec 15):** the core rule's timing beats random timing in long down markets, in every test that has one (US 1928-2005, 2008-09, Japan's lost decade, Germany and Hong Kong 2000-03), and keeps the worst drops far smaller. In normal years it does NOT reliably beat a coin flip: on the live bot's own assets it lost to all 1000 copies in 2006-07 + 2010-11 and beat 36% in 2023-24. None of the 9 pre-set fixes (13 tests across v14, v15, v17) did better, and neither up-market fix did on 11 more countries (v20). All the clean history within reach is now used; the next evidence is the paper trial (Mar 8, 2027 check). Since 2006 the live bot made the same as the S&P 500 (+10.6%/yr) with a third of its worst drop (v21); more money in the market adds a little return and a lot of drop. Judge the bot on how small its drops stay in bad markets, not on beating SPY in good ones.
- **Stock bot drops (v10, Dec 8):** the live bot's worst drops were 22.5% (2012-22) and 18.9% (2025-now) vs Wyatt's 10% real-money limit. Shrinking the core when its asset is unusually jumpy passed (smaller drops per unit of return, neighbors too). The re-test with realistic (banded) rebalancing also PASSED (Dec 8, `rules_v10_results.md`) and it was switched on that day with Wyatt's OK (`rules/CHANGELOG.md`): worst drop 2012-22 -16.1% (was -22.5%). Still above 10%: real money at most ~55% in the bot.
- **Options flow (Flow Bot idea):** FAILED f1 on Dec 8. Homemade unusual-call alerts lost money in both windows and did about the same as random calls on the same stocks; the grader's facts had almost no link to results (largest correlation 0.08). No options bot. The 2026 option data is still unseen, for a different future idea.
- **Meme coin bot:** DELETED Dec 8 at Wyatt's request: no rule tested had an edge on the coins it really watched
  (v4/v5: all 115 combos lost money). The forward test v6 was cancelled with it.
- **Crypto bot:** memecoin buying paused since Dec 8 (rules failed c1); the trend, breakout and hold wallets and the
  20-coin breakout basket keep running.
  The 20-day breakout passed on two never-seen crypto sets of mostly bigger coins (c4, c6), failed on
  small fading coins (c9) and on stock/bond ETFs (c7). So it is a crypto effect that needs coins with real, lasting
  trends; the paper wallet's BTC/ETH/SOL fits that. It runs as a $30 paper
  wallet on BTC/ETH/SOL since Dec 8 (judged after 6 months). Weak spots: it needs cheap trades, and on the newest
  period (2024-now) it lost money on smaller coins.

## Dec 10: fees, fill check, freeze
- Crypto paper fee raised from 0.3% to 0.8% (Kraken Pro starting-tier market order). The breakout rule was weak at 1%
  in c5, so expect smaller paper gains; this is the honest number for a small account.
- Stock bot now reports how its fills compare with the open the backtest assumes (allowance 0.05% a trade).
- Rule freeze for both bots until the first bot-vs-SPY check on 2027-03-08.
- c10 (research only): at the real 0.8% fee, no slower breakout or the 200-day trend beat the live 20/10 on the c6
  coins. Keep the live wallets. The biggest lever is the fee itself: limit orders (0.4%) instead of market orders.
- c11 (research only): volatility sizing failed its bar on bigger coins too. It trades profit for smaller drops; worth
  knowing for March 8 if drops matter more to Wyatt than bull-run gains, but not a pass.
- Stopping new crypto tests on these coin sets here: c6's coins have now been used three times (c6, c10, c11), and
  each extra test on the same prices raises the odds of a lucky pass. Next real evidence = the live paper wallets.

## Dec 11: limit orders (c12)
- c12 PASSED: limit orders posted at the close cost 0.46-0.49% a trade after counting missed fills, vs 0.80% for
  market orders, and left more money in every period. Crypto paper fee lowered from 0.8% to 0.5% for every wallet from
  the 2026-12-11 close (Wyatt: "whatever you think is best"). No wallet had traded at 0.8%. This assumes a real-money
  version places limit orders the way c12 tested (`crypto/README.md`); with market orders, count 0.8%. No rule changed.

## Dec 11: challengers (v12, v12b)
- Wyatt asked for better bots to compare with ("maybe we can apply stuff we learn from them"). Two famous published
  strategies with fixed rules lost clearly to the live stock bot in the years after they were published. Neither
  borrowed idea improves the live bot. Nothing changed in rules/. Results: rules_v12_results.md, rules_v12b_results.md.
- v12 run 1 was flagged NOT TRUSTED by v10's 'matches approved numbers' check (figures frozen on Dec 8 that newer
  prices moved: 2025-now +11.5%/yr vs +12.2%); run 2 lists v10's checks one by one, all others PASS, same numbers.
- Crypto challengers were not tested: the coin sets are used up (see Dec 10); the live wallets are the test now.

## Dec 12: stock quant review (plumbing fixes; no rule changed)
- Four gaps where the live stock bot didn't do what the backtests assume were fixed (`rules/CHANGELOG.md`): no re-buy
  on a stop night, stops measured from the price paid, missed crossover nights caught up, all-exchange (SIP) prices
  instead of IEX only. The 3/6/12-month checks now also compare the bot with SPY held at the bot's own worst drop.
- Sleeve luck check from v9's locked test: the 8 sleeve ideas that passed every 2012-24 check split 4 up / 4 down on
  2025-now (+0.8% total on average), what a coin flip gives. The 3 live sleeves were chosen from the 4 winners, so
  their locked numbers prove nothing yet: the paper trial is their real test.
- v13 (above): half size on volatile days is a wash once it's sized at the buy, so it stays ON (Wyatt left it to Claude:
  off isn't better either, and on keeps drops slightly smaller; approved.json unchanged). The bot's edge over its SPY
  exposure is positive in every period but not yet beyond luck.

## Dec 12: crypto quant review (read-only; no new test, no rule changed)
- Checked for look-ahead, backtest/live drift, costs, overfitting and survivor bias. No look-ahead found. The live
  wallets and every backtest copy of their rules make the same decision on every day (new `tests/test_crypto_parity.py`).
  The 0.5% fee holds up (c12, and Kraken Pro's starting tier: 0.40% limit / 0.80% market).
- Read the old results with care: the coin lists were picked in 2026 from coins that still exist, so backtest
  profits (most of all 2018-2021) are rosier than real life. The timing checks against random are less affected.
  Every test of 2024-now alone found timing no better than random (p 0.08-0.43): lately the breakout mostly saved
  money by sitting in cash.
- Changed with Wyatt's OK (reporting and safety only): a "not enough data" floor in the June 2027 bars (breakout
  wallet under 10 closed trades, basket under 30; `crypto/BACKTEST.md`); the basket is judged against holding its own
  20 coins, and every wallet against holding over its own days (dashboard, daily summary); a Kraken order-minimum
  note before real money (0.01 ETH is more than a $10 slot; `crypto/README.md`).
- Also added (Wyatt: "if you want"): the luck check for the live wallets (`research/forward_check_crypto.py`,
  Fridays, info only: did each wallet's timing beat random timing so far), basket coins without a price that day
  valued at their last close instead of their buy price, and a fill-timing note in `crypto/BACKTEST.md`. Not done, on
  purpose: replaying a missed daily close (rare, and it would fill paper trades at past prices a real account
  couldn't get) and the c3 engine details (they only matter if the retired coin tests are ever rerun).

## Dec 10: the AI trading course (Mind Math Money, "AI trading with Claude + TradingView")
No new backtest. Its one rule, holding while above the 50-day average, is T50 from c2/c3 (BTC alone did well; 62 coins
lost money in 2022-now; twice the trades of T200), and its other workflows (swing structure, support/resistance, MACD
3/10/16, daily/1h/5m entries) are chart reading or were already tested (v5, c8). Added instead (Wyatt: "add everything
you see fit"): a forward test, the crypto bot's 50-day wallet from the 2026-12-11 close, with its pass bar written in
`crypto/BACKTEST.md` before any result; and an info-only chart read in both bots' messages (`chartread/`), logged to
`*/state/chart_reads.csv` so a later review can check it. Forward data is the only clean test left for these coins.

## Guarding against the known risks (Dec 8)
- One hot week fooling the meme coin test: made stricter (profit in 2+ separate weeks), then cancelled the same day
  when Wyatt had the meme coin bot deleted.
- The breakout rule disappointing live: a 20-coin research basket runs the same rule, for a surer verdict sooner.
- Never finding a winner: a hold wallet (BTC/ETH/SOL bought once, never sold) is the yardstick. If nothing beats it,
  simply holding is the answer.
