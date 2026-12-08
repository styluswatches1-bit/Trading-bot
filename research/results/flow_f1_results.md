# f1 homemade options-flow backtest, run 2026-12-08 13:39 Central

Research only: nothing trades from this. The Flow screen (docs/flow.html) replays it, labeled as a backtest.

```
RESULTS TO PASTE (copy from here to the end)
============================================================
f1 homemade options flow, settings 8d37eb2461
backtester self-checks: {'planted edge': 'PASS', 'pure noise': 'PASS', 'cheater caught': 'PASS', 'real scanner passes guard (fake data)': 'PASS', 'gap through stop sells at the open': 'PASS', 'real scanner passes guard (real data)': 'PASS'}
data: 30 stocks, 5,153,910 option bars, 7,122 alerts
picked: grade >= 0.5
  TUNE              614 trades, win 32%, avg -4.0%, PF 0.85, $-61,949 ($-1,143/week), worst account drop -71.1% | random calls: avg -4.2%, PF 0.85 (614)
     exits: {'CAP': 120, 'EXPIRY': 88, 'STOP': 372, 'TIME': 17, 'GIVEBK': 17}
  CHECK             388 trades, win 33%, avg -1.3%, PF 0.95, $-13,030 ($-343/week), worst account drop -66.1% | random calls: avg -3.0%, PF 0.89 (388)
     exits: {'CAP': 73, 'STOP': 224, 'EXPIRY': 75, 'GIVEBK': 9, 'TIME': 7}
gates: 0. backtester self-checks: PASS | 0. enough data: PASS | 1. tune: profit after costs: FAIL | 1. tune: enough trades: PASS | 1. tune: profit factor: FAIL | 2. beats random calls (tune): PASS | 3. neighbors make money (tune): FAIL | 4. double costs (6% a side, tune): FAIL | 5. check window (Apr-Dec 2025): FAIL
LOCKED: not run (an earlier gate failed)
VERDICT: FAIL at 1. tune: profit after costs. No bot gets built from this.
```

<details><summary>Full log</summary>

```
============================================================
Backtest f1: homemade options flow   (settings 8d37eb2461)
============================================================

=== STEP 1: CHECK THE BACKTESTER (fake option prices) ===
planted edge : 723 trades, +26.1% per trade after 3%+3% costs (pass +5.0%..+60.0%) -> PASS
pure noise   : 721 trades, -4.6% per trade after 3%+3% costs (pass -12.0%..-1.0%) -> PASS
cheating scanner: caught by the guard -> PASS (look-ahead: ZZZ240528C00151400 on 2024-05-15 changes when later days are removed)
real scanner on fake data: no look-ahead -> PASS
gap through the stop sells at the open -> PASS

=== STEP 2: DATA (Alpaca, read-only) ===
stock bars (sip feed): 986 trading days 2023-01-03 .. 2026-12-07
  AAPL :  9224 contracts,  8993 with bars,  163985 bars, first 2024-02-01 -> 313 alerts (48s)
  MSFT : 15282 contracts, 14617 with bars,  244137 bars, first 2024-02-01 -> 330 alerts (79s)
  NVDA : 15310 contracts, 14715 with bars,  316095 bars, first 2024-02-01 -> 391 alerts (75s)
  AMZN :  8774 contracts,  8592 with bars,  159875 bars, first 2024-02-01 -> 309 alerts (47s)
  META : 23317 contracts, 22552 with bars,  379526 bars, first 2024-02-01 -> 361 alerts (108s)
  GOOGL: 11022 contracts, 10636 with bars,  180792 bars, first 2024-02-01 -> 309 alerts (56s)
  TSLA : 18019 contracts, 17899 with bars,  341613 bars, first 2024-02-01 -> 391 alerts (90s)
  AMD  : 16584 contracts, 16277 with bars,  260560 bars, first 2024-02-01 -> 357 alerts (79s)
  NFLX : 14168 contracts, 12795 with bars,  245085 bars, first 2024-02-01 -> 300 alerts (67s)
  AVGO : 18254 contracts, 16434 with bars,  242210 bars, first 2024-03-07 -> 322 alerts (86s)
  INTC :  8769 contracts,  8714 with bars,  177395 bars, first 2024-02-01 -> 246 alerts (52s)
  MU   : 21933 contracts, 20632 with bars,  322472 bars, first 2024-02-01 -> 370 alerts (109s)
  PLTR :  8103 contracts,  8019 with bars,  196958 bars, first 2024-02-01 -> 325 alerts (44s)
  COIN : 11213 contracts, 10748 with bars,  202166 bars, first 2024-02-01 -> 273 alerts (58s)
  BA   :  5519 contracts,  5326 with bars,  112204 bars, first 2024-02-01 -> 233 alerts (32s)
  DIS  :  5961 contracts,  5749 with bars,  106036 bars, first 2024-02-01 -> 101 alerts (33s)
  JPM  :  5795 contracts,  5111 with bars,   94810 bars, first 2024-02-01 -> 200 alerts (33s)
  BAC  :  4615 contracts,  4405 with bars,   84052 bars, first 2024-02-01 -> 105 alerts (26s)
  XOM  :  5208 contracts,  4911 with bars,   94368 bars, first 2024-02-01 -> 140 alerts (41s)
  UBER :  5076 contracts,  4985 with bars,  114857 bars, first 2024-02-01 -> 156 alerts (28s)
  PYPL :  5022 contracts,  4924 with bars,  105825 bars, first 2024-02-01 -> 158 alerts (29s)
  CRM  :  6958 contracts,  6415 with bars,  112361 bars, first 2024-02-01 -> 172 alerts (37s)
  ORCL :  8337 contracts,  7946 with bars,  153897 bars, first 2024-02-01 -> 253 alerts (45s)
  QCOM :  5949 contracts,  5519 with bars,  100492 bars, first 2024-02-01 -> 183 alerts (33s)
  BABA :  7704 contracts,  7520 with bars,  153568 bars, first 2024-02-01 -> 272 alerts (46s)
  SHOP :  7947 contracts,  7667 with bars,  131054 bars, first 2024-02-01 -> 139 alerts (43s)
  SOFI :  3374 contracts,  3350 with bars,   95980 bars, first 2024-02-01 -> 99 alerts (22s)
  NIO  :  1332 contracts,  1321 with bars,   39080 bars, first 2024-02-01 -> 6 alerts (12s)
  WMT  :  5532 contracts,  5153 with bars,  106343 bars, first 2024-02-01 -> 150 alerts (32s)
  MARA :  4505 contracts,  4402 with bars,  116114 bars, first 2024-02-01 -> 158 alerts (27s)
option bars: 5,153,910; alerts (default scan): 7,122; Alpaca requests: 3,324 -> PASS
real scanner on real data: no look-ahead -> PASS

=== STEP 3: GRADER (learned on the TUNE window only) ===
  premium size               correlation with the trade's result +0.049 -> higher = better
  volume vs normal           correlation with the trade's result +0.002 -> ignored (no link)
  repeat alerts              correlation with the trade's result -0.007 -> ignored (no link)
  how far out of the money   correlation with the trade's result -0.059 -> lower = better
  days to expiry             correlation with the trade's result -0.081 -> lower = better
  stock vs 20-day average    correlation with the trade's result -0.023 -> lower = better
  option's move that day     correlation with the trade's result -0.026 -> lower = better
  learned from 2043 tune alerts

=== STEP 4: FUNNEL ===
TUNE window (Mar 2024 - Mar 2025), every candidate:
  every alert       688 trades, win 28%, avg -7.5%, PF 0.74, $-129,272 ($-2,385/week), worst account drop -128.1% | random calls: avg -6.6%, PF 0.78 (688)
  grade >= 0.5      614 trades, win 32%, avg -4.0%, PF 0.85, $-61,949 ($-1,143/week), worst account drop -71.1% | random calls: avg -4.2%, PF 0.85 (614)
  grade >= 0.6      367 trades, win 30%, avg -6.3%, PF 0.77, $-58,121 ($-1,072/week), worst account drop -65.0% | random calls: avg -8.2%, PF 0.72 (367)
  grade >= 0.7      113 trades, win 26%, avg -11.3%, PF 0.58, $-31,945 ($-589/week), worst account drop -35.7% | random calls: avg -15.7%, PF 0.51 (113)
picked: grade >= 0.5 (best TUNE profit factor with 30+ trades)
  0. backtester self-checks          all passed -> PASS
  0. enough data                     5,153,910 option bars -> PASS
  1. tune: profit after costs        $-61,949 -> FAIL
  1. tune: enough trades             614 (need 30) -> PASS
  1. tune: profit factor             0.85 (need 1.3) -> FAIL
  2. beats random calls (tune)       avg -4.0% vs -4.2%, PF 0.85 vs 0.85 -> PASS
     exit stop30       686 trades, win 27%, avg -3.2%, PF 0.87, $-54,088 ($-998/week) | random calls: avg -5.2%, PF 0.82 (686)
     exit stop50       564 trades, win 36%, avg -2.9%, PF 0.90, $-41,339 ($-763/week) | random calls: avg -4.7%, PF 0.83 (564)
     exit cap75        647 trades, win 35%, avg -3.9%, PF 0.85, $-63,568 ($-1,173/week) | random calls: avg -3.7%, PF 0.87 (647)
     exit cap150       572 trades, win 30%, avg -2.6%, PF 0.91, $-37,885 ($-699/week) | random calls: avg -3.5%, PF 0.88 (572)
     exit days5        656 trades, win 33%, avg -4.1%, PF 0.85, $-66,937 ($-1,235/week) | random calls: avg -3.9%, PF 0.86 (656)
     exit days15       603 trades, win 32%, avg -4.4%, PF 0.84, $-67,062 ($-1,237/week) | random calls: avg -4.3%, PF 0.85 (603)
     volume 3x         656 trades, win 34%, avg +0.0%, PF 1.00, $+204 ($+4/week), worst account drop -39.3% | random calls: avg -7.8%, PF 0.74 (383)
     volume 8x         486 trades, win 30%, avg -3.2%, PF 0.88, $-38,392 ($-708/week), worst account drop -53.1% | random calls: avg -2.8%, PF 0.90 (486)
     premium $100k     640 trades, win 32%, avg -3.0%, PF 0.89, $-47,256 ($-872/week), worst account drop -62.5% | random calls: avg -4.6%, PF 0.84 (597)
     premium $500k     570 trades, win 32%, avg -3.3%, PF 0.88, $-46,927 ($-866/week), worst account drop -57.2% | random calls: avg -5.0%, PF 0.83 (570)
     no market filter  635 trades, win 33%, avg -3.4%, PF 0.87, $-54,409 ($-1,004/week), worst account drop -69.7% | random calls: avg -4.5%, PF 0.84 (635)
     grade >= 0.4      699 trades, win 31%, avg -3.4%, PF 0.88, $-59,773 ($-1,103/week), worst account drop -69.3% | random calls: avg -6.9%, PF 0.77 (699)
     grade >= 0.6      367 trades, win 30%, avg -6.3%, PF 0.77, $-58,121 ($-1,072/week), worst account drop -65.0% | random calls: avg -8.2%, PF 0.72 (367)
  3. neighbors make money (tune)     1 of 13 (need 75%) -> FAIL
  4. double costs (6% a side, tune)  $-130,073 -> FAIL
  5. check window (Apr-Dec 2025)     388 trades, $-13,030, PF 0.95 -> FAIL
  6. LOCKED (2026)                   not run: an earlier gate failed, so 2026 stays unseen

replay file for the Flow screen: /home/runner/work/Trading-bot/Trading-bot/research/results/flow_f1_replay.json (1002 trades, 3815 decisions)

============================================================
RESULTS TO PASTE (copy from here to the end)
============================================================
f1 homemade options flow, settings 8d37eb2461
backtester self-checks: {'planted edge': 'PASS', 'pure noise': 'PASS', 'cheater caught': 'PASS', 'real scanner passes guard (fake data)': 'PASS', 'gap through stop sells at the open': 'PASS', 'real scanner passes guard (real data)': 'PASS'}
data: 30 stocks, 5,153,910 option bars, 7,122 alerts
picked: grade >= 0.5
  TUNE              614 trades, win 32%, avg -4.0%, PF 0.85, $-61,949 ($-1,143/week), worst account drop -71.1% | random calls: avg -4.2%, PF 0.85 (614)
     exits: {'CAP': 120, 'EXPIRY': 88, 'STOP': 372, 'TIME': 17, 'GIVEBK': 17}
  CHECK             388 trades, win 33%, avg -1.3%, PF 0.95, $-13,030 ($-343/week), worst account drop -66.1% | random calls: avg -3.0%, PF 0.89 (388)
     exits: {'CAP': 73, 'STOP': 224, 'EXPIRY': 75, 'GIVEBK': 9, 'TIME': 7}
gates: 0. backtester self-checks: PASS | 0. enough data: PASS | 1. tune: profit after costs: FAIL | 1. tune: enough trades: PASS | 1. tune: profit factor: FAIL | 2. beats random calls (tune): PASS | 3. neighbors make money (tune): FAIL | 4. double costs (6% a side, tune): FAIL | 5. check window (Apr-Dec 2025): FAIL
LOCKED: not run (an earlier gate failed)
VERDICT: FAIL at 1. tune: profit after costs. No bot gets built from this.
```
</details>
