# VOID backtest v5: the young coins the bot watched (1 hour to 1 day old)

Run 2026-12-08 07:36 UTC. 199 saved bot states. 312 coins were watched while RugCheck-clean and 1 hour to 1 day old (incl. coins that died since; 2 still have $50k+ pools). Dec 04 17:54 - Dec 08 05:49 UTC (3.5 days, 813 coin-hours to trade). Halves split Dec 06 11:51.

**Live check:** 2 live dip trades replayed at the same minutes: live -13.22%/trade, this test -15.12%/trade. This test's rule + safety gate also fired within 3 min on 0 of 2.

  OPCAT live -24.3% / no data | FLOAT live +3.2% / no data | VINE live -1.3% / no data | Fartcoin live +2.5% / no data | QI live -22.7% / no data | P=NIS live +9.4% / test +9.0% (no signal) | Pois live +8.9% / no data | QI live -12.7% / no data | MEMESTONK live -35.8% / test -39.2% (no signal) | Pistacio live -22.5% / no data | Pistacio live -23.6% / no data | OPCAT live +10.4% / no data | mihao live -1.0% / no data | PsyopAnime live -24.1% / no data

**Current rule (dip-v2, +40%/-20%/2h) on these young coins** (the live bot can't buy them today): ALL list 382 trades -8.86%/trade (1st half -9.58%, 2nd half -8.36%), win 25%, w/o top 3 -9.94%, vs random buys p=0.22. ALIVE list 4 trades -10.20%/trade.

**Survivor effect** (dip rules, current exits): coins still on today's busy lists -5.80%/trade (104), coins not on them -9.08%/trade (810).

**Wallet** ($1,000, $50 a coin, 4 coins max) with the current bot: $-271.51 after 319 trades (biggest drop $-1,294.15).

**Picked on the first half, judged on the second:** nothing made money on the picking half (25+ trades).

**Picked on the second half, judged on the first:** nothing made money on the picking half (25+ trades).

**RESULT:** nothing passed both ways

Exit grid for the current entry (ALL list, all days; reference only): TP 15/SL 10/60m -3.51% (414) | TP 15/SL 10/120m -3.63% (414) | TP 15/SL 10/240m -3.71% (414) | ... worst TP none/SL 30/240m -21.31%



All combinations, ALL list (reference only, NOT used to pick): 1st half / 2nd half / all days (trades), random p all days, ALIVE all days

- LIVE: NOW -9.58% / -8.36% / -8.86% (382) p=0.26 ALIVE -10.20% | LONG -9.54% / -9.48% / -9.51% (378) p=0.29 ALIVE -0.27% | WIDE -13.30% / -12.90% / -13.07% (340) p=0.10 ALIVE +8.12% | TRAIL -6.77% / -7.55% / -7.23% (391) p=0.07 ALIVE -10.74% | QTRAIL -3.25% / -4.33% / -3.88% (415) p=0.10 ALIVE -1.88%

- NOKNIFE: NOW -9.88% / -7.72% / -8.60% (532) p=0.31 ALIVE +4.96% | LONG -9.96% / -7.70% / -8.64% (526) p=0.20 ALIVE +15.51% | WIDE -12.29% / -13.01% / -12.71% (445) p=0.07 ALIVE +46.49% | TRAIL -7.87% / -7.23% / -7.49% (549) p=0.33 ALIVE +6.99% | QTRAIL -4.02% / -3.77% / -3.88% (607) p=0.09 ALIVE -4.62%

- BOUNCE4: NOW -10.63% / -7.17% / -8.58% (299) p=0.37 ALIVE -3.63% | LONG -10.57% / -7.53% / -8.78% (296) p=0.33 ALIVE -16.93% | WIDE -8.98% / -14.63% / -12.26% (279) p=0.07 ALIVE -22.98% | TRAIL -7.55% / -5.91% / -6.59% (303) p=0.08 ALIVE -5.99% | QTRAIL -2.95% / -4.96% / -4.13% (315) p=0.19 ALIVE -1.78%

- DEEP: NOW -11.07% / -9.50% / -10.14% (280) p=0.59 ALIVE -3.96% | LONG -10.27% / -11.09% / -10.75% (278) p=0.65 ALIVE -17.49% | WIDE -7.83% / -14.15% / -11.48% (256) p=0.02 ALIVE +34.28% | TRAIL -7.22% / -9.22% / -8.40% (286) p=0.41 ALIVE -5.80% | QTRAIL -4.71% / -5.72% / -5.31% (295) p=0.35 ALIVE +6.55%

- SHALLOW: NOW -12.76% / -8.08% / -9.99% (405) p=0.80 ALIVE +14.76% | LONG -12.46% / -8.96% / -10.41% (398) p=0.73 ALIVE +26.06% | WIDE -16.74% / -13.54% / -14.87% (347) p=0.64 ALIVE +39.44% | TRAIL -9.26% / -8.20% / -8.64% (421) p=0.72 ALIVE +17.36% | QTRAIL -7.43% / -5.28% / -6.15% (463) p=0.95 ALIVE +26.41%

- BUSY: NOW -10.14% / -10.92% / -10.63% (131) p=0.59 ALIVE -4.85% | LONG -10.18% / -11.15% / -10.79% (129) p=0.54 ALIVE +8.38% | WIDE -11.81% / -14.41% / -13.41% (115) p=0.05 ALIVE +18.19% | TRAIL -5.15% / -10.52% / -8.50% (133) p=0.44 ALIVE -5.57% | QTRAIL -1.86% / -6.06% / -4.46% (142) p=0.22 ALIVE +1.10%

- VOLDIP: NOW -1.91% / -1.38% / -1.54% (57) p=0.14 ALIVE +16.98% | LONG +0.31% / -7.28% / -4.94% (55) p=0.41 ALIVE -7.16% | WIDE -1.57% / -6.59% / -4.98% (53) p=0.08 ALIVE -7.16% | TRAIL -3.32% / -3.35% / -3.34% (57) p=0.33 ALIVE +13.62% | QTRAIL +1.06% / -3.05% / -1.82% (57) p=0.31 ALIVE +11.96%

- PULLBACK: NOW -10.77% / -9.39% / -9.98% (260) p=0.91 ALIVE +3.27% | LONG -10.33% / -9.80% / -10.03% (259) p=0.81 ALIVE -2.77% | WIDE -14.92% / -16.83% / -15.99% (243) p=0.84 ALIVE +13.50% | TRAIL -10.46% / -7.00% / -8.49% (265) p=0.79 ALIVE -4.80% | QTRAIL -6.66% / -7.14% / -6.94% (277) p=0.95 ALIVE -5.94%

- JUMP: NOW -7.72% / -7.00% / -7.29% (568) p=0.14 ALIVE +0.92% | LONG -8.51% / -7.96% / -8.19% (554) p=0.33 ALIVE -3.95% | WIDE -8.32% / -11.74% / -10.31% (455) p=0.03 ALIVE +25.30% | TRAIL -7.16% / -7.77% / -7.52% (593) p=0.41 ALIVE -0.19% | QTRAIL -4.81% / -4.23% / -4.47% (660) p=0.19 ALIVE +10.99%

- BREAKOUT: NOW -0.80% / -3.22% / -2.36% (48) p=0.66 ALIVE +46.59% | LONG -0.88% / -6.09% / -4.24% (48) p=0.69 ALIVE +46.59% | WIDE +6.43% / -13.09% / -6.43% (44) p=0.50 ALIVE +81.25% | TRAIL -6.40% / -0.07% / -2.31% (48) p=0.48 ALIVE +59.59% | QTRAIL -2.51% / -0.69% / -1.33% (48) p=0.41 ALIVE +59.59%

- TREND: NOW -8.22% / -9.45% / -8.92% (315) p=0.98 ALIVE -15.95% | LONG -8.17% / -10.32% / -9.38% (306) p=0.93 ALIVE -17.39% | WIDE -13.23% / -13.92% / -13.62% (275) p=0.90 ALIVE +16.59% | TRAIL -9.40% / -8.85% / -9.08% (323) p=0.99 ALIVE -5.94% | QTRAIL -4.15% / -6.69% / -5.66% (354) p=0.88 ALIVE -0.97%



avg = profit per $50 trade after fees and price impact. w/o top 3 = without the 3 best coins. p = share of random-time buys that did as well (small is good). Took 114 min.
