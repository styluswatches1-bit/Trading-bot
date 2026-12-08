# Overnight backtests (Dec 7-8, 2026)

Wyatt asked: every time a test finishes, make a new one until something wins. Ground rules: each test is judged
only on data it was not designed on, the bar gets stricter as more tests are run (so a lucky result can't sneak
through), paper only, and no bot's rules change without Wyatt's OK.

| # | Test | Bot | What it asked | Verdict |
|---|---|---|---|---|
| 1 | v4 point-in-time (`void_v4_results.md`) | Meme coin (VOID) | Does any of 60 buy/sell combos make money on the coins the bot really watched since Dec 4, incl. ones that died? | running |
| 2 | c3 trend on many coins (`crypto_c3_results.md`) | Crypto | Does the 200-day trend rule beat holding across 62 big coins (incl. faded/crashed ones), 2022-now? | FAIL |
| 3 | c4 breakout on unseen years (`crypto_c4_results.md`) | Crypto | c3's best reference rule (20-day breakout) on 2018-2019 and 2020-2021, which c3 never judged | running |

## 2. c3 in plain English
The 200-day trend rule did what trend rules do: it lost far less than holding (2022-2023: -12% vs -61%; beat
holding on 85% of coins) because it sat in cash during crashes. But it still lost money overall (2022-now -49% vs
holding -70%), and its timing was not clearly better than random (p 0.18 and 0.99), so it FAILED. The 20-day
breakout rule (shown for reference only) was the one that made money from 2022 on (+16%), so test 3 checks it on
years it was never judged on, with a stricter two-period bar.
