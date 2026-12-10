# Crypto backtest c10: which rule keeps the most at real fees (0.8%)?

Judging set: 63 coins first used in c6, daily closes 2017-11-09 to 2026-12-10. 0.8% per buy and per sell, trade at the next day's close, 1000 coin flips. PASS = beat the live 20/10 in 3+ of 4 periods, made money in 3+ of 4, smaller drop than holding in all, coin flip p < 0.05 in 3+ of 4 (all fixed before running).



**BRK 20/10 at 0.8%:** 2018-2019 +44% vs hold -91% (drop -59% vs -97%), 9 coins, 234 trades, p=0.032 | 2020-2021 +1865% vs hold +2988% (drop -29% vs -67%), 30 coins, 930 trades, p=0.000 | 2022-2023 -8% vs hold -42% (drop -48% vs -79%), 54 coins, 1551 trades, p=0.045 | 2024-now -37% vs hold -60% (drop -68% vs -85%), 63 coins, 2544 trades, p=0.428

**BRK 30/15 at 0.8%:** 2018-2019 +4% vs hold -91% (drop -69% vs -97%), 9 coins, 142 trades, p=0.057 | 2020-2021 +1932% vs hold +2988% (drop -30% vs -67%), 30 coins, 605 trades, p=0.001 | 2022-2023 +7% vs hold -42% (drop -40% vs -79%), 54 coins, 962 trades, p=0.009 | 2024-now -25% vs hold -66% (drop -62% vs -85%), 63 coins, 1594 trades, p=0.308

**BRK 55/20 at 0.8%:** 2018-2019 -30% vs hold -93% (drop -65% vs -97%), 9 coins, 76 trades, p=0.321 | 2020-2021 +1191% vs hold +2988% (drop -32% vs -67%), 30 coins, 426 trades, p=0.003 | 2022-2023 +39% vs hold -42% (drop -31% vs -79%), 54 coins, 565 trades, p=0.005 | 2024-now -32% vs hold -66% (drop -59% vs -85%), 63 coins, 1024 trades, p=0.547

**T200 at 0.8%:** 2018-2019 -24% vs hold -79% (drop -44% vs -87%), 9 coins, 107 trades, p=0.351 | 2020-2021 +586% vs hold +2987% (drop -54% vs -60%), 30 coins, 766 trades, p=0.990 | 2022-2023 +25% vs hold -34% (drop -32% vs -75%), 54 coins, 1111 trades, p=0.179 | 2024-now -60% vs hold -66% (drop -78% vs -85%), 63 coins, 2055 trades, p=0.989



**BRK 30/15: FAIL** (beat the live 20/10 in 3 of 4, made money in 3 of 4, smaller drops than holding in all, better-than-random timing in 2 of 4)

**BRK 55/20: FAIL** (beat the live 20/10 in 2 of 4, made money in 2 of 4, smaller drops than holding in all, better-than-random timing in 2 of 4)

**T200: FAIL** (beat the live 20/10 in 1 of 4, made money in 2 of 4, smaller drops than holding in all, better-than-random timing in 0 of 4)



**Live 20/10 with limit orders (0.4%), information only:** 2018-2019 +59% vs hold -91% (drop -57% vs -97%), 9 coins, 234 trades | 2020-2021 +2101% vs hold +2988% (drop -27% vs -67%), 30 coins, 930 trades | 2022-2023 +3% vs hold -42% (drop -46% vs -79%), 54 coins, 1551 trades | 2024-now -27% vs hold -60% (drop -64% vs -85%), 63 coins, 2544 trades



**Reference only (prices already looked at): BTC/ETH/SOL, the live wallets' coins**

- BRK 20/10 at 0.8%: 2018-2019 +26% vs hold -66% (drop -45% vs -88%), 2 coins, 49 trades | 2020-2021 +736% vs hold +1643% (drop -25% vs -57%), 2 coins, 62 trades | 2022-2023 +56% vs hold -29% (drop -53% vs -77%), 3 coins, 88 trades | 2024-now +0% vs hold -22% (drop -36% vs -70%), 3 coins, 130 trades

- BRK 30/15 at 0.8%: 2018-2019 +35% vs hold -66% (drop -43% vs -88%), 2 coins, 29 trades | 2020-2021 +669% vs hold +1643% (drop -33% vs -57%), 2 coins, 36 trades | 2022-2023 +5% vs hold -29% (drop -52% vs -77%), 3 coins, 57 trades | 2024-now -15% vs hold -22% (drop -45% vs -70%), 3 coins, 97 trades

- BRK 55/20 at 0.8%: 2018-2019 +52% vs hold -68% (drop -44% vs -87%), 2 coins, 15 trades | 2020-2021 +470% vs hold +1643% (drop -32% vs -57%), 2 coins, 28 trades | 2022-2023 +59% vs hold -29% (drop -31% vs -77%), 3 coins, 37 trades | 2024-now -6% vs hold -22% (drop -38% vs -70%), 3 coins, 69 trades

- T200 at 0.8%: 2018-2019 -19% vs hold -62% (drop -46% vs -77%), 2 coins, 17 trades | 2020-2021 +542% vs hold +1643% (drop -52% vs -57%), 2 coins, 35 trades | 2022-2023 +51% vs hold -29% (drop -27% vs -77%), 3 coins, 29 trades | 2024-now -7% vs hold -22% (drop -47% vs -70%), 3 coins, 77 trades

- BRK 20/10 at 0.4% (limit orders): 2018-2019 +39% vs hold -66% (drop -43% vs -88%), 2 coins, 49 trades | 2020-2021 +834% vs hold +1643% (drop -24% vs -57%), 2 coins, 62 trades | 2022-2023 +75% vs hold -29% (drop -51% vs -77%), 3 coins, 88 trades | 2024-now +19% vs hold -22% (drop -34% vs -70%), 3 coins, 130 trades



**Reference only: the original 62 coins at 0.8%**

- BRK 20/10: 2018-2019 +9% vs hold -72% (drop -40% vs -91%), 34 coins, 849 trades | 2020-2021 +951% vs hold +2313% (drop -33% vs -69%), 48 coins, 1487 trades | 2022-2023 -14% vs hold -61% (drop -49% vs -79%), 62 coins, 1677 trades | 2024-now +8% vs hold -18% (drop -49% vs -66%), 62 coins, 2580 trades

- BRK 30/15: 2018-2019 +5% vs hold -72% (drop -49% vs -91%), 34 coins, 535 trades | 2020-2021 +1552% vs hold +2313% (drop -24% vs -69%), 48 coins, 977 trades | 2022-2023 -11% vs hold -61% (drop -47% vs -79%), 62 coins, 1109 trades | 2024-now +55% vs hold -18% (drop -44% vs -66%), 62 coins, 1663 trades

- BRK 55/20: 2018-2019 -23% vs hold -79% (drop -46% vs -90%), 34 coins, 294 trades | 2020-2021 +1170% vs hold +2313% (drop -32% vs -69%), 48 coins, 700 trades | 2022-2023 +6% vs hold -61% (drop -37% vs -79%), 62 coins, 635 trades | 2024-now +13% vs hold -18% (drop -44% vs -66%), 62 coins, 1014 trades

- T200: 2018-2019 -27% vs hold -56% (drop -37% vs -75%), 34 coins, 429 trades | 2020-2021 +627% vs hold +2159% (drop -53% vs -59%), 48 coins, 1458 trades | 2022-2023 -20% vs hold -61% (drop -46% vs -79%), 62 coins, 1274 trades | 2024-now -50% vs hold -18% (drop -69% vs -66%), 62 coins, 2033 trades



**RESULT: nothing beat the live 20/10 breakout at real fees.** Keep the live wallets as they are.
