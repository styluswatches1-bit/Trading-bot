# Overnight backtests (Dec 7-8, 2026)

Wyatt asked: every time a test finishes, make a new one until something wins. Ground rules: each test is judged
only on data it was not designed on, the bar gets stricter as more tests are run (so a lucky result can't sneak
through), paper only, and no bot's rules change without Wyatt's OK.

| # | Test | Bot | What it asked | Verdict |
|---|---|---|---|---|
| 1 | v4 point-in-time (`void_v4_results.md`) | Meme coin (VOID) | Does any of 60 buy/sell combos make money on the coins the bot really watched since Dec 4, incl. ones that died? | running |
| 2 | c3 trend on many coins (`crypto_c3_results.md`) | Crypto | Does the 200-day trend rule beat holding across 62 big coins (incl. faded/crashed ones), 2022-now? | FAIL |
| 3 | c4 breakout on unseen years (`crypto_c4_results.md`) | Crypto | c3's best reference rule (20-day breakout) on 2018-2019 and 2020-2021, which c3 never judged | **PASS** |
| 4 | c5 breakout robustness (`crypto_c5_results.md`) | Crypto | Does the breakout still work with 1% costs, trades a day later, and nearby settings (10/5, 30/15, 55/20)? | running |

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
