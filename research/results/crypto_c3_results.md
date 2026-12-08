# Crypto backtest c3: the 200-day trend rule on many coins
62 coins loaded from Yahoo (BTC, ETH, XRP, BCH, LTC, EOS, XLM, ADA, TRX, XMR, DASH, ETC, NEO, XEM, ZEC, VET, QTUM, OMG, ICX, LSK, BAT, WAVES, ZRX, DOGE, BNB, LINK, DOT, UNI, SOL, AVAX, ATOM, ALGO, FIL, XTZ, THETA, AAVE, NEAR, ICP, SHIB, LUNC, FTT, CEL, SRM, BTG, DGB, ZIL, ONT, HBAR, EGLD, SAND, MANA, AXS, CRV, MKR, SNX, CHZ, ENJ, KSM, RUNE, XVG, SC, STEEM), daily closes 2017-06-01 to 2026-12-08. Cost 0.3% per buy/sell, 1000 coin flips.
PASS (T200 only, fixed in advance), in 2022-2023 AND 2024-now: beat holding, smaller worst drop, coin flip p < 0.05; and made money over 2022-now combined.

**T200** (the test)
- 2018-2021: too few coins
- 2022-2023 (62 coins): rule -12% (worst drop -41%) vs holding -61% (drop -79%); beat holding on 85% of coins; in the market 24% of days, 1274 trades; growth per coin -12%/yr vs holding -67%/yr, coin flip median -16%/yr (p=0.181) -> FAIL
- 2024-now (62 coins): rule -41% (worst drop -65%) vs holding -18% (drop -66%); beat holding on 77% of coins; in the market 34% of days, 2031 trades; growth per coin -25%/yr vs holding -57%/yr, coin flip median -17%/yr (p=0.986) -> FAIL
- combined (62 coins): rule -49% (worst drop -64%) vs holding -70% (drop -79%); beat holding on 87% of coins; in the market 30% of days, 3305 trades

**T100** (reference only)
- 2018-2021: too few coins
- 2022-2023 (62 coins): rule -13% (worst drop -51%) vs holding -61% (drop -79%); beat holding on 85% of coins; in the market 31% of days, 1868 trades; growth per coin -13%/yr vs holding -67%/yr, coin flip median -23%/yr (p=0.032) -> ok
- 2024-now (62 coins): rule -25% (worst drop -58%) vs holding -18% (drop -66%); beat holding on 87% of coins; in the market 36% of days, 3216 trades; growth per coin -24%/yr vs holding -57%/yr, coin flip median -22%/yr (p=0.675) -> FAIL
- combined (62 coins): rule -41% (worst drop -59%) vs holding -70% (drop -79%); beat holding on 87% of coins; in the market 34% of days, 5084 trades

**T50** (reference only)
- 2018-2021: too few coins
- 2022-2023 (62 coins): rule -2% (worst drop -50%) vs holding -61% (drop -79%); beat holding on 89% of coins; in the market 37% of days, 2564 trades; growth per coin -9%/yr vs holding -67%/yr, coin flip median -30%/yr (p=0.000) -> ok
- 2024-now (62 coins): rule -8% (worst drop -58%) vs holding -18% (drop -66%); beat holding on 81% of coins; in the market 37% of days, 4586 trades; growth per coin -24%/yr vs holding -57%/yr, coin flip median -26%/yr (p=0.349) -> FAIL
- combined (62 coins): rule -28% (worst drop -61%) vs holding -70% (drop -79%); beat holding on 89% of coins; in the market 37% of days, 7150 trades

**BRK** (reference only)
- 2018-2021: too few coins
- 2022-2023 (62 coins): rule -2% (worst drop -44%) vs holding -61% (drop -79%); beat holding on 89% of coins; in the market 31% of days, 1677 trades; growth per coin -13%/yr vs holding -67%/yr, coin flip median -23%/yr (p=0.045) -> ok
- 2024-now (62 coins): rule +34% (worst drop -43%) vs holding -18% (drop -66%); beat holding on 84% of coins; in the market 29% of days, 2579 trades; growth per coin -13%/yr vs holding -57%/yr, coin flip median -19%/yr (p=0.083) -> FAIL
- combined (62 coins): rule +16% (worst drop -45%) vs holding -70% (drop -79%); beat holding on 87% of coins; in the market 30% of days, 4257 trades

**RESULT: T200 did not pass.**
