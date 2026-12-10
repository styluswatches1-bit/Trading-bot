# Crypto backtest c11: volatility sizing on bigger coins at real fees (0.8%)

Judging set: 63 c6 coins, 2017-11-09 to 2026-12-10. HELPS = more return per unit of drop than BRK in 3+ of 4 periods, money made in 3+ of 4, smaller drop than holding in all, coin flip p < 0.05 in 3+ of 4 (fixed before running).



**BRK (live) at 0.8%:** 2018-2019 +44% vs hold -91% (drop -59% vs -97%), return/drop 0.74, avg size 100%, 9 coins, p=0.019 | 2020-2021 +1865% vs hold +2988% (drop -29% vs -67%), return/drop 65.45, avg size 100%, 30 coins, p=0.000 | 2022-2023 -8% vs hold -42% (drop -48% vs -79%), return/drop -0.17, avg size 100%, 54 coins, p=0.037 | 2024-now -37% vs hold -60% (drop -68% vs -85%), return/drop -0.54, avg size 100%, 63 coins, p=0.428

**BRK-VOL at 0.8%:** 2018-2019 +26% vs hold -91% (drop -42% vs -97%), return/drop 0.62, avg size 58%, 9 coins, p=0.010 | 2020-2021 +542% vs hold +2988% (drop -11% vs -67%), return/drop 49.92, avg size 55%, 30 coins, p=0.000 | 2022-2023 +10% vs hold -42% (drop -36% vs -79%), return/drop 0.28, avg size 73%, 54 coins, p=0.002 | 2024-now -13% vs hold -60% (drop -48% vs -85%), return/drop -0.28, avg size 70%, 63 coins, p=0.041

-> **BRK-VOL does NOT help** (more return per unit of drop in 2 of 4, made money in 3 of 4, smaller drops than holding in all, better-than-random timing in 4 of 4)



**Reference only (prices already looked at)**

- BTC/ETH/SOL, BRK: 2018-2019 +26% vs hold -66% (drop -45% vs -88%), return/drop 0.57, avg size 100%, 2 coins | 2020-2021 +736% vs hold +1643% (drop -25% vs -57%), return/drop 29.84, avg size 100%, 2 coins | 2022-2023 +56% vs hold -29% (drop -53% vs -77%), return/drop 1.06, avg size 100%, 3 coins | 2024-now +0% vs hold -22% (drop -36% vs -70%), return/drop 0.00, avg size 100%, 3 coins

- BTC/ETH/SOL, BRK-VOL: 2018-2019 +30% vs hold -66% (drop -35% vs -88%), return/drop 0.86, avg size 81%, 2 coins | 2020-2021 +426% vs hold +1643% (drop -21% vs -57%), return/drop 20.03, avg size 82%, 2 coins | 2022-2023 +45% vs hold -29% (drop -46% vs -77%), return/drop 0.97, avg size 87%, 3 coins | 2024-now +4% vs hold -22% (drop -33% vs -70%), return/drop 0.12, avg size 90%, 3 coins

- Original 62, BRK: 2018-2019 +9% vs hold -72% (drop -40% vs -91%), return/drop 0.21, avg size 100%, 34 coins | 2020-2021 +951% vs hold +2313% (drop -33% vs -69%), return/drop 28.74, avg size 100%, 48 coins | 2022-2023 -14% vs hold -61% (drop -49% vs -79%), return/drop -0.28, avg size 100%, 62 coins | 2024-now +8% vs hold -18% (drop -49% vs -66%), return/drop 0.17, avg size 100%, 62 coins

- Original 62, BRK-VOL: 2018-2019 +14% vs hold -72% (drop -33% vs -91%), return/drop 0.44, avg size 67%, 34 coins | 2020-2021 +372% vs hold +2313% (drop -17% vs -69%), return/drop 21.92, avg size 64%, 48 coins | 2022-2023 -6% vs hold -61% (drop -36% vs -79%), return/drop -0.17, avg size 77%, 62 coins | 2024-now +24% vs hold -18% (drop -41% vs -66%), return/drop 0.59, avg size 79%, 62 coins



**RESULT: volatility sizing does not help enough; keep the live wallet as it is.**
