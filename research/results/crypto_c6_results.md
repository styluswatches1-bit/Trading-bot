# Crypto backtest c6: the 20-day breakout on 63 never-used coins

New coins loaded: KCS, OKB, CRO, LEO, HT, FET, OCEAN, INJ, AR, IMX10603, LDO, OP, ARB11841, SUI20947, APT21794, SEI, PEPE24478, FLOKI, WLD, STX4847, KAS, XDC, QNT, FLOW, MINA, ROSE, CELO, ANKR, SKL, STORJ, BAND, KNC, LRC, 1INCH, SUSHI, YFI, BAL, UMA, CVX, RPL, KAVA, IOTX, RVN, ZEN, SYS, NMR, OGN, CTSI, GLM, CHR, DENT, RSR, COTI, CELR, XEC, JST, SXP, API3, AGIX, GNO, ILV, BLUR, PENDLE. Daily closes 2017-06-01 to 2026-12-08.

PASS = smaller worst drop than holding in every period, money made in 3+ of 4, coin flip p < 0.05 in 3+ of 4. FIX WORKS = BRK+BTC beats BRK in both down periods (2018-19, 2022-23) and passes the same bar.



**BRK on the new coins:** 2018-2019 +63% vs hold -91% (drop -57% vs -97%), 9 coins, 234 trades, p=0.020 | 2020-2021 +2164% vs hold +2988% (drop -27% vs -67%), 30 coins, 930 trades, p=0.000 | 2022-2023 +6% vs hold -42% (drop -45% vs -79%), 54 coins, 1551 trades, p=0.041 | 2024-now -24% vs hold -60% (drop -63% vs -85%), 63 coins, 2542 trades, p=0.418

-> PASS (smaller drops than holding in all periods, made money in 3 of 4, better-than-random timing in 3 of 4)

**BRK+BTC (fix) on the new coins:** 2018-2019 -3% vs hold -91% (drop -60% vs -97%), 9 coins, 111 trades, p=0.389 | 2020-2021 +1481% vs hold +2988% (drop -22% vs -67%), 30 coins, 807 trades, p=0.001 | 2022-2023 +49% vs hold -42% (drop -26% vs -79%), 54 coins, 761 trades, p=0.000 | 2024-now -4% vs hold -60% (drop -52% vs -85%), 63 coins, 1883 trades, p=0.014

-> fix does not work (better than BRK in both down periods: no; own bar: smaller drops than holding in all periods, made money in 2 of 4, better-than-random timing in 3 of 4)

**BRK+BTC on the original 62 coins** (reference only, prices already looked at): 2018-2019 -11% vs hold -72% (drop -43% vs -91%), 34 coins, 367 trades, p=0.527 | 2020-2021 +730% vs hold +2313% (drop -32% vs -69%), 48 coins, 1351 trades, p=0.002 | 2022-2023 +28% vs hold -61% (drop -21% vs -79%), 62 coins, 844 trades, p=0.000 | 2024-now +56% vs hold -19% (drop -46% vs -66%), 62 coins, 1921 trades, p=0.001



**RESULT: breakout on never-used coins PASSED; Bitcoin-trend fix does not work.**
