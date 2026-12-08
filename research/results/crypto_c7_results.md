# Backtest c7: the 20-day breakout on 50 stock, bond, gold and other ETFs

Funds: SPY, QQQ, IWM, DIA, MDY, EFA, EEM, EWJ, EWG, EWU, EWZ, EWC, EWA, FXI, EWY, EWT, TLT, IEF, SHY, LQD, HYG, TIP, AGG, GLD, SLV, USO, UNG, DBA, DBC, UUP, FXE, FXY, FXB, VNQ, XLE, XLF, XLK, XLV, XLY, XLP, XLI, XLU, XLB, SMH, IBB, GDX, XME, KRE, ITB, XHB. Daily closes 2005-06-01 to 2026-12-07, 0.1% per buy/sell.

PASS = smaller worst drop than holding in every period, money made in 3+ of 5, coin flip p < 0.05 in 3+ of 5. FIX WORKS = BRK+SPY beats BRK in both down periods (2007-09, 2020-22) and passes the same bar.



**BRK:** 2007-2009 +4% vs hold -2% (drop -14% vs -45%), 45 funds, 1484 trades, p=0.091 | 2010-2014 +3% vs hold +49% (drop -7% vs -19%), 50 funds, 3035 trades, p=1.000 | 2015-2019 +4% vs hold +35% (drop -9% vs -18%), 50 funds, 3010 trades, p=0.931 | 2020-2022 +11% vs hold +11% (drop -6% vs -27%), 50 funds, 1676 trades, p=0.028 | 2023-now +11% vs hold +65% (drop -7% vs -14%), 50 funds, 2366 trades, p=0.998

-> FAIL (smaller drops than holding in all periods, made money in 5 of 5, better-than-random timing in 1 of 5)

**BRK+SPY (fix):** 2007-2009 -3% vs hold -2% (drop -10% vs -45%), 45 funds, 1016 trades, p=0.595 | 2010-2014 -1% vs hold +49% (drop -10% vs -19%), 50 funds, 2949 trades, p=1.000 | 2015-2019 -5% vs hold +35% (drop -10% vs -18%), 50 funds, 2864 trades, p=1.000 | 2020-2022 +5% vs hold +11% (drop -6% vs -27%), 50 funds, 1363 trades, p=0.251 | 2023-now +8% vs hold +65% (drop -6% vs -14%), 50 funds, 2309 trades, p=0.999

-> fix does not work (better than BRK in both down periods: no; own bar: smaller drops than holding in all periods, made money in 2 of 5, better-than-random timing in 0 of 5)



**RESULT: breakout outside crypto FAILED; market-trend fix does not work.**
