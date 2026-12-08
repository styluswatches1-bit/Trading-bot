# VOID backtest v4: the coins the bot really watched

Run 2026-12-08 05:32 UTC. 196 saved bot states. 101 coins were watched while RugCheck-clean and 1+ day old (incl. coins that died since; 31 still have $50k+ pools). Dec 04 17:53 - Dec 08 04:44 UTC (3.5 days, 814 coin-hours to trade). Halves split Dec 06 11:18.

**Live check:** 13 live dip trades replayed at the same minutes: live -8.44%/trade, this test -8.13%/trade. This test's rule + safety gate also fired within 3 min on 9 of 13.

  OPCAT live -24.3% / test -8.0% | FLOAT live +3.2% / test +6.0% (no signal) | VINE live -1.3% / test -1.3% (no signal) | Fartcoin live +2.5% / test +1.7% (no signal) | QI live -22.7% / test -20.1% | P=NIS live +9.4% / test +9.0% | Pois live +8.9% / test -0.7% | QI live -12.7% / test -13.4% | MEMESTONK live -35.8% / test -39.2% | Pistacio live -22.5% / test -26.7% | Pistacio live -23.6% / test -23.0% | OPCAT live +10.4% / test +11.4% | mihao live -1.0% / test -1.3% (no signal)

**Current bot (dip-v2, +40%/-20%/2h):** ALL list 53 trades -8.89%/trade (1st half -13.71%, 2nd half -7.48%), win 25%, w/o top 3 -11.89%, vs random buys p=0.92. ALIVE list 4 trades -7.48%/trade.

**Survivor effect** (dip rules, current exits): coins still on today's busy lists -6.11%/trade (52), coins not on them -4.44%/trade (116).

**Wallet** ($1,000, $50 a coin, 4 coins max) with the current bot: $777.88 after 52 trades (biggest drop $-250.14).

**Picked on the first half, judged on the second:** nothing made money on the picking half (25+ trades).

**Picked on the second half, judged on the first:** nothing made money on the picking half (25+ trades).

**RESULT:** nothing passed

Exit grid for the current entry (ALL list, all days; reference only): TP 80/SL 10/240m -3.37% (54) | TP none/SL 10/240m -4.17% (54) | TP 80/SL 30/60m -4.24% (51) | ... worst TP 25/SL 30/240m -12.75%



All combinations, ALL list (reference only, NOT used to pick): 1st half / 2nd half / all days (trades), random p all days, ALIVE all days

- LIVE: NOW -13.71% / -7.48% / -8.89% (53) p=0.94 ALIVE -7.48% | LONG -11.66% / -8.67% / -9.39% (50) p=0.86 ALIVE -14.43% | WIDE -2.78% / -7.33% / -6.34% (46) p=0.68 ALIVE -14.59% | TRAIL -16.16% / -9.62% / -11.16% (51) p=0.95 ALIVE -13.55% | QTRAIL -8.69% / -5.56% / -6.33% (57) p=0.76 ALIVE -1.71%

- NOKNIFE: NOW -4.04% / -2.80% / -3.14% (115) p=0.32 ALIVE -4.23% | LONG -4.93% / -2.99% / -3.48% (106) p=0.43 ALIVE -6.93% | WIDE +5.21% / -6.84% / -3.69% (92) p=0.31 ALIVE -7.12% | TRAIL -5.99% / -4.90% / -5.19% (111) p=0.33 ALIVE -5.89% | QTRAIL -2.38% / -3.17% / -2.96% (132) p=0.04 ALIVE -3.36%

- BOUNCE4: NOW -10.94% / -15.73% / -14.70% (28) p=0.98 ALIVE -20.84% | LONG -10.94% / -16.33% / -15.17% (28) p=0.98 ALIVE -20.84% | WIDE -12.97% / -5.84% / -7.42% (27) p=0.67 ALIVE -30.42% | TRAIL -19.07% / -17.37% / -17.73% (28) p=1.00 ALIVE -20.84% | QTRAIL -10.80% / -7.88% / -8.56% (30) p=0.89 ALIVE -10.18%

- DEEP: NOW -9.38% / +11.12% / +5.05% (27) p=0.06 ALIVE -20.49% | LONG -5.00% / +14.30% / +8.58% (27) p=0.04 ALIVE -20.99% | WIDE +4.24% / +19.89% / +15.67% (26) p=0.03 ALIVE -30.79% | TRAIL -16.60% / -0.17% / -5.04% (27) p=0.43 ALIVE -20.99% | QTRAIL -13.34% / -7.00% / -8.88% (27) p=0.87 ALIVE -10.76%

- SHALLOW: NOW -3.26% / -8.51% / -7.27% (93) p=0.86 ALIVE -3.46% | LONG -3.48% / -8.80% / -7.53% (88) p=0.87 ALIVE -8.34% | WIDE -11.20% / -11.11% / -11.13% (80) p=0.95 ALIVE -7.36% | TRAIL -3.75% / -7.65% / -6.75% (95) p=0.68 ALIVE -8.20% | QTRAIL -2.84% / -5.49% / -4.86% (110) p=0.47 ALIVE -4.77%

- OLDCOIN: NOW -22.38% / -11.17% / -11.80% (18) p=0.94 ALIVE n/a | LONG -22.38% / -5.72% / -6.70% (17) p=0.61 ALIVE n/a | WIDE -35.89% / -4.62% / -6.71% (15) p=0.69 ALIVE n/a | TRAIL -22.38% / -7.17% / -8.02% (18) p=0.65 ALIVE n/a | QTRAIL +1.74% / -7.03% / -6.20% (21) p=0.82 ALIVE n/a

- BUSY: NOW -25.28% / -29.18% / -27.62% (5) p=n/a ALIVE n/a | LONG -25.28% / -29.18% / -27.62% (5) p=n/a ALIVE n/a | WIDE -38.25% / -36.29% / -37.08% (5) p=n/a ALIVE n/a | TRAIL -25.28% / -29.18% / -27.62% (5) p=n/a ALIVE n/a | QTRAIL -14.26% / -19.66% / -17.50% (5) p=n/a ALIVE n/a

- VOLDIP: NOW -23.52% / +1.62% / -3.41% (20) p=0.32 ALIVE -20.49% | LONG -23.78% / +5.36% / -0.47% (20) p=0.11 ALIVE -20.99% | WIDE -35.61% / +4.60% / -1.75% (19) p=0.19 ALIVE -30.79% | TRAIL -23.78% / -6.60% / -9.87% (21) p=0.75 ALIVE -20.99% | QTRAIL -12.52% / -2.86% / -4.70% (21) p=0.32 ALIVE -10.76%

- PULLBACK: NOW -8.55% / -9.34% / -9.16% (40) p=0.97 ALIVE -3.37% | LONG -11.26% / -11.45% / -11.40% (40) p=0.99 ALIVE -12.89% | WIDE -23.53% / -4.45% / -8.97% (38) p=0.97 ALIVE -10.49% | TRAIL -11.43% / -8.88% / -9.46% (40) p=0.98 ALIVE -12.21% | QTRAIL -2.35% / -7.77% / -6.58% (41) p=0.96 ALIVE -4.22%

- JUMP: NOW -2.89% / -5.35% / -4.56% (175) p=0.50 ALIVE -4.01% | LONG -2.80% / -5.96% / -4.91% (156) p=0.46 ALIVE -4.99% | WIDE -0.05% / -11.23% / -7.72% (140) p=0.77 ALIVE -5.66% | TRAIL -5.89% / -4.73% / -5.10% (173) p=0.39 ALIVE -6.18% | QTRAIL -4.56% / -5.97% / -5.54% (224) p=0.95 ALIVE -4.91%

- BREAKOUT: NOW +0.15% / -8.70% / -5.65% (61) p=0.92 ALIVE -1.45% | LONG +0.92% / -11.70% / -7.34% (55) p=0.97 ALIVE -5.18% | WIDE -4.59% / -7.58% / -6.46% (51) p=0.86 ALIVE -4.34% | TRAIL -0.47% / -9.41% / -6.27% (57) p=0.96 ALIVE -3.47% | QTRAIL -1.73% / -5.90% / -4.51% (63) p=0.85 ALIVE -3.55%

- TREND: NOW -0.58% / -5.27% / -3.82% (136) p=0.47 ALIVE -3.23% | LONG -3.43% / -5.64% / -4.98% (123) p=0.48 ALIVE -2.89% | WIDE -8.06% / -7.99% / -8.01% (106) p=0.79 ALIVE -4.20% | TRAIL -5.28% / -7.34% / -6.71% (133) p=0.88 ALIVE -4.97% | QTRAIL -3.71% / -5.45% / -4.91% (157) p=0.86 ALIVE -4.15%



avg = profit per $50 trade after fees and price impact. w/o top 3 = without the 3 best coins. p = share of random-time buys that did as well (small is good). Took 47 min.
