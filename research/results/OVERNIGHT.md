# Overnight backtests (Dec 7-8, 2026)

Wyatt asked: every time a test finishes, make a new one until something wins. Ground rules: each test is judged
only on data it was not designed on, the bar gets stricter as more tests are run (so a lucky result can't sneak
through), paper only, and no bot's rules change without Wyatt's OK.

| # | Test | Bot | What it asked | Verdict |
|---|---|---|---|---|
| 1 | v4 point-in-time (`void_v4_results.md`) | Meme coin (VOID) | Does any of 60 buy/sell combos make money on the coins the bot really watched since Dec 4, incl. ones that died? | FAIL (nothing passed) |
| 2 | c3 trend on many coins (`crypto_c3_results.md`) | Crypto | Does the 200-day trend rule beat holding across 62 big coins (incl. faded/crashed ones), 2022-now? | FAIL |
| 3 | c4 breakout on unseen years (`crypto_c4_results.md`) | Crypto | c3's best reference rule (20-day breakout) on 2018-2019 and 2020-2021, which c3 never judged | **PASS** |
| 4 | c5 breakout robustness (`crypto_c5_results.md`) | Crypto | Does the breakout still work with 1% costs, trades a day later, and nearby settings (10/5, 30/15, 55/20)? | NOT robust |
| 5 | v5 young coins (`void_v5_results.md`) | Meme coin (VOID) | Same 55 rules on the coins the bot watched while 1 hour to 1 day old (none tested before); must pass BOTH ways and beat random at p < 0.01 | FAIL (nothing passed; every combo lost money) |

## 2. c3 in plain English
The 200-day trend rule did what trend rules do: it lost far less than holding (2022-2023: -12% vs -61%; beat
holding on 85% of coins) because it sat in cash during crashes. But it still lost money overall (2022-now -49% vs
holding -70%), and its timing was not clearly better than random (p 0.18 and 0.99), so it FAILED. The 20-day
breakout rule (shown for reference only) was the one that made money from 2022 on (+16%), so test 3 checks it on
years it was never judged on, with a stricter two-period bar.

## 3. c4 in plain English: the first PASS
The 20-day breakout rule (buy when a coin closes above its highest close of the last 20 days, sell when it closes
below its lowest close of the last 10 days) was judged on two periods it had never been checked on, with the bar
fixed before the run:
- 2018-2019 (34 coins, a crash year then a partial recovery): breakout +23% vs holding -72%; worst drop -37% vs -91%.
  It beat holding on every coin, and its timing beat random timing (p = 0.002).
- 2020-2021 (48 coins, a huge bull market): breakout +1118% vs holding +2313% (it missed some of the rally while in
  cash), worst drop -32% vs -69%, timing far better than random (p < 0.001).
Together with c3 (2022-now: +16% vs holding -70%), that is four periods in a row where it made money with much
smaller drops. Caveats: most of these coins are not on Solana, and big gains came from big bull runs. Test 4
checks it is not fragile before anything is suggested for the crypto bot.

## 4. c5, first run (a mistake on my side)
The first c5 run required 60 days of prices before each period, which left 2018-2019 with too few coins, so every
"3 of 4 periods" check became "3 of 3". Re-run with 30 days (as c4), checks unchanged. First-run numbers, for the
record (2020-2021 / 2022-2023 / 2024-now): 1% cost +890% / -18% / -0%; 2-day delay +1043% / -6% / +39%;
10/5 +1001% / -24% / -12%; 30/15 +1711% / -3% / +75%; 55/20 +1255% / +11% / +23%.

## 4. c5 (corrected run) in plain English
Periods 2018-2019 / 2020-2021 / 2022-2023 / 2024-now (holding: -72% / +2313% / -61% / -17%):
- Breakout 20/10, 0.3% cost: +23% / +1118% / -2% / +34%, better than random timing in all 4.
- Same with 1% cost: +3% / +890% / -18% / -0% -> FAIL (costs eat the profit in down years).
- Trading a day later: +2% / +1043% / -6% / +39% -> ok.
- 10/5 (faster): +70% / +1001% / -24% / -12% -> FAIL (whipsawed in down years).
- 30/15: +14% / +1711% / -3% / +75% -> ok.
- 55/20 (slower): -20% / +1255% / +11% / +23%, random-timing check passed only twice -> FAIL.
- Solana coins (SOL, wrapped BTC/ETH, JUP, BONK, WIF, RAY, JTO, PYTH, RENDER, HNT, ORCA, POPCAT, W, MEW, TRUMP,
  FARTCOIN; information only): 2024-now +63% vs holding -55%; 2025-now -32% vs holding -83%.

**Crypto conclusion:** breakout trend-following is the best thing found tonight. In every period and version it lost
far less than holding, and the 20-30 day versions made money in 3 of 4 periods with better-than-random timing.
But it is NOT robust: at 1% trading costs or a faster setting it stops making money in down years, so it is not a
sure winner. Worth a paper test in the crypto bot only with cheap trades (big coins, about 0.3% or less per trade),
and only if Wyatt wants it. More backtests on the same 2018-now prices would just be fishing; the honest next check
is a forward paper test.

## 1. v4 in plain English (meme coin bot)
101 coins the bot really watched (Dec 4-8) while they were RugCheck-clean and 1+ day old, including coins that died
since. The test again matched the live bot (replaying its 13 trades: test -8.1%/trade, live -8.4%/trade).
- The current rule lost 8.9% per trade (53 trades, 25% wins), worse than buying at random times (p 0.92). A $1,000
  wallet would be at $778.
- Nothing made money on either half with 25+ trades, so there was nothing to judge: **nothing passed**.
- Almost all 60 combinations lost money. The one exception, deep dips only (DEEP: a 15-35% drop in 5 minutes), made
  +5% to +16% a trade but on only 26-27 trades, lost money on the first half, and lost 20-31% a trade on coins that
  are still alive today. Too few and too mixed to mean anything. Written down now as a hypothesis for a future
  re-run on days after Dec 8 (no peeking).
- No sign that buying dips (or jumps, breakouts or trends) in these coins has an edge right now.

## 5. v5 in plain English (meme coin bot, young coins)
312 coins the bot watched while they were RugCheck-clean and 1 hour to 1 day old (Dec 4-8), incl. coins that died.
Only 2 of them still have $50k+ pools today: almost all young coins died.
- All 55 combinations lost money (from -1.3% to -16% a trade). Nothing made money on either half, so **nothing passed**.
- The current rule on these coins: 382 trades, -8.9% a trade, 25% wins. With $1,000 and 4 coins at a time it would
  have lost everything (the safety score that blocks young coins is doing its job).

## Where the night ended
No more honest tests were left: the meme coin data since Dec 4 has been used for both older (v4) and young (v5)
coins, more crypto backtests on 2018-now prices would be fishing, and the stock bot already has an approved v9
setup. New data (days after Dec 8) is the only honest next test: re-run v4 later on those days, with DEEP+WIDE and
DEEP+LONG written down in advance (void/BACKTEST.md).

## Morning, Dec 8: what happened next
Wyatt approved a paper test of the breakout rule: the crypto bot now runs a separate $30 breakout wallet on
BTC/ETH/SOL next to the trend wallet (judged after 6 months, see crypto/BACKTEST.md). Testing continues, with a
scoreboard of results on never-seen data only.

From Dec 8 on, progress is tracked in `research/results/SCOREBOARD.md`.
