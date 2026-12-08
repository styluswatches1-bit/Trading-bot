# Crypto backtest c5: is the 20-day breakout robust?

62 coins from Yahoo, 2017-06-01 to 2026-12-08. A coin joins a period if it has 60+ days of prices before it. Base: BRK 20/10, 0.3% per buy/sell, trade the next day.

**Base (20/10, 0.3%):** 2018-2019 too few coins | 2020-2021 +1118% vs hold +2313% (drop -32% vs -69%) p=0.000 | 2022-2023 -2% vs hold -61% (drop -44% vs -79%) p=0.040 | 2024-now +34% vs hold -17% (drop -43% vs -66%) p=0.084

**A. 1% cost:** 2018-2019 too few coins | 2020-2021 +890% vs hold +2313% (drop -34% vs -69%) p=0.000 | 2022-2023 -18% vs hold -61% (drop -51% vs -79%) p=0.045 | 2024-now -0% vs hold -17% (drop -52% vs -66%) p=0.067 -> FAIL

**B. 2-day delay:** 2018-2019 too few coins | 2020-2021 +1043% vs hold +2313% (drop -31% vs -69%) p=0.000 | 2022-2023 -6% vs hold -61% (drop -45% vs -79%) p=0.017 | 2024-now +39% vs hold -17% (drop -42% vs -66%) p=0.007 -> FAIL

**C. 10/5:** 2018-2019 too few coins | 2020-2021 +1001% vs hold +2313% (drop -25% vs -69%) p=0.000 | 2022-2023 -24% vs hold -61% (drop -55% vs -79%) p=0.181 | 2024-now -12% vs hold -17% (drop -55% vs -66%) p=0.055 -> FAIL

**C. 30/15:** 2018-2019 too few coins | 2020-2021 +1711% vs hold +2313% (drop -24% vs -69%) p=0.000 | 2022-2023 -3% vs hold -61% (drop -43% vs -79%) p=0.025 | 2024-now +75% vs hold -17% (drop -43% vs -66%) p=0.033 -> FAIL

**C. 55/20:** 2018-2019 too few coins | 2020-2021 +1255% vs hold +2313% (drop -31% vs -69%) p=0.000 | 2022-2023 +11% vs hold -61% (drop -34% vs -79%) p=0.003 | 2024-now +23% vs hold -17% (drop -43% vs -66%) p=0.139 -> FAIL



**RESULT: the 20-day breakout is NOT robust** (A fail, B fail, C fail).

**D. Solana coins** (SOL, BTC, ETH, JUP, BONK, WIF, RAY, JTO, PYTH, RENDER, HNT, ORCA, POPCAT, W, MEW, TRUMP, FARTCOIN; information only): 2024-now +63% vs hold -55% (drop -42% vs -82%) p=0.085 | 2025-now -32% vs hold -83% (drop -46% vs -86%) p=0.303
