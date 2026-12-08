# v9 rules backtest, run 2026-12-08 08:54 Central

Research only. rules/approved.json is NOT changed by this run.

```
RESULTS TO PASTE (copy from here to the end)
============================================================
v9 rules-first | real data to 2026-12-08 | fingerprint 54a1f544f7
backtester self-checks: {'planted edge': 'PASS', 'pure noise': 'PASS', 'cheater caught': 'PASS', 'real rules pass guard': 'PASS'}
core: QQQ above 200-day else GLD; neighbors + double cost PASS
funnel: {'ideas': 67, 'fit': 22, 'profit': 18, 'trades': 18, 'pf': 11, 'neighbors': 10, 'check': 8, 'locked': 4}
video setup (AAPL 20/50 cross): tune 32 trades, win 50%, PF 3.21, +234% vs hold +938% | check 5 trades, win 60%, PF 4.47, +32% vs hold +102% | locked 6 trades, win 33%, PF 1.82, +13% vs hold +46%
bench (passed locked): ['QQQ-dip', 'XLI-dip', 'IEF-cross', 'AAPL-cross']
picked: ['AAPL-cross', 'IEF-cross', 'XLI-dip'] | half size on volatile days: True
LOCKED: account +12.2%/yr, max drop -18.9% | SPY +12.3%/yr, max drop -19.8%
APPROVED JSON:
{"version": "v9", "made": "2026-12-08", "synthetic": false, "backtester_ok": true, "core_ok": true, "core": {"engine": "QQQ", "safe": "GLD", "n": 200, "kind": "sma", "weight": 0.7}, "sleeves": [{"id": "AAPL-cross", "ticker": "AAPL", "kind": "cross", "params": {"fast": 20, "slow": 50, "trend": 0, "max_days": 0, "stop": 0.08}, "weight": 0.1}, {"id": "IEF-cross", "ticker": "IEF", "kind": "cross", "params": {"fast": 20, "slow": 50, "trend": 0, "max_days": 0, "stop": 0.08}, "weight": 0.1}, {"id": "XLI-dip", "ticker": "XLI", "kind": "dip", "params": {"rsi_n": 2, "rsi_max": 10, "trend": 200, "exit_ma": 5, "max_days": 10, "stop": 0.08}, "weight": 0.1}], "half_size_volatile": true, "locked": {"cagr": 0.122, "max_drop": -0.189, "spy_cagr": 0.1234}}
```

<details><summary>Full log</summary>

```
prices: (4007, 25) 2011-01-03 to 2026-12-08 

=== STEP 1: CHECK THE BACKTESTER ===
planted edge : +0.93% per trade after 0.1% round-trip cost (pass +0.6%..+1.2%) -> PASS
pure noise   : -0.07% per trade after 0.1% round-trip cost (pass -0.4%..+0.2%) -> PASS
cheating signal: caught by the guard -> PASS (look-ahead: signal on 2007-09-13 changes when future data is removed)
real rules (core switch, dip, breakout, cross, exits) on SPY: no look-ahead -> PASS

=== STEP 2: ASSET STUDY (2012-2022) ===
SPY   snaps_back               trend gap -5%/yr  daily move calm 0.47% / volatile 0.96%
QQQ   snaps_back               trend gap -4%/yr  daily move calm 0.59% / volatile 1.17%
IWM   snaps_back               trend gap -12%/yr  daily move calm 0.70% / volatile 1.24%
DIA   snaps_back               trend gap -21%/yr  daily move calm 0.46% / volatile 0.92%
XLK   snaps_back               trend gap -12%/yr  daily move calm 0.62% / volatile 1.18%
XLF   snaps_back               trend gap -11%/yr  daily move calm 0.68% / volatile 1.20%
XLV   neither                  trend gap -29%/yr  daily move calm 0.52% / volatile 0.93%
XLE   snaps_back               trend gap +18%/yr  daily move calm 0.91% / volatile 1.57%
XLI   snaps_back               trend gap -12%/yr  daily move calm 0.59% / volatile 1.07%
XLY   snaps_back               trend gap +8%/yr  daily move calm 0.57% / volatile 1.15%
XLP   neither                  trend gap -37%/yr  daily move calm 0.43% / volatile 0.79%
XLU   neither                  trend gap -35%/yr  daily move calm 0.57% / volatile 0.96%
XLB   neither                  trend gap -22%/yr  daily move calm 0.66% / volatile 1.19%
XLRE  neither                  trend gap -18%/yr  daily move calm 0.66% / volatile 1.19%
XLC   snaps_back               trend gap +32%/yr  daily move calm 0.80% / volatile 1.52%
SMH   snaps_back               trend gap -14%/yr  daily move calm 0.89% / volatile 1.56%
GLD   neither                  trend gap -5%/yr  daily move calm 0.55% / volatile 0.84%
SLV   neither                  trend gap -6%/yr  daily move calm 0.93% / volatile 1.42%
TLT   keeps_going,snaps_back   trend gap +7%/yr  daily move calm 0.54% / volatile 0.82%
IEF   keeps_going,snaps_back   trend gap +6%/yr  daily move calm 0.23% / volatile 0.35%
EFA   snaps_back               trend gap -10%/yr  daily move calm 0.57% / volatile 0.98%
EEM   keeps_going,snaps_back   trend gap -8%/yr  daily move calm 0.75% / volatile 1.21%
AAPL  keeps_going,snaps_back   trend gap +14%/yr  daily move calm 0.95% / volatile 1.60%
SHY   keeps_going,snaps_back   trend gap +2%/yr  daily move calm 0.03% / volatile 0.06%
BIL   keeps_going,snaps_back   trend gap +1%/yr  daily move calm 0.01% / volatile 0.01%

=== STEP 3: CORE ===
engine trend gaps: {'SPY': '-5%', 'QQQ': '-4%', 'IWM': '-12%', 'DIA': '-21%'} -> engine QQQ
  GLD  on QQQ downtrend days: +12.4%/yr, correlation with QQQ +0.05
  TLT  on QQQ downtrend days: -12.1%/yr, correlation with QQQ -0.23
  IEF  on QQQ downtrend days: -3.3%/yr, correlation with QQQ -0.19
  SHY  on QQQ downtrend days: -0.4%/yr, correlation with QQQ -0.09
  BIL  on QQQ downtrend days: +1.1%/yr, correlation with QQQ -0.02
-> safe asset GLD
  sma200      tune: +14.0%/yr, max drop -29.7% -> PASS
  sma100      tune: +9.7%/yr, max drop -35.3% -> PASS
  sma150      tune: +16.6%/yr, max drop -29.7% -> PASS
  sma250      tune: +13.0%/yr, max drop -36.8% -> PASS
  ema200      tune: +15.2%/yr, max drop -29.7% -> PASS
  cross50/200 tune: +15.3%/yr, max drop -27.7% -> PASS
  double cost  tune: +13.4%/yr -> PASS
  core switches 82 times since 2011 (~5.2/yr)

=== STEP 4: SLEEVE FUNNEL ===
ideas -> fit -> profit -> enough trades -> PF>=1.3 -> neighbors -> check years: 67 -> 22 -> 18 -> 18 -> 11 -> 10 -> 8
video setup (AAPL 20/50 cross, 8% stop): tune 32 trades, win 50%, PF 3.21, +234% vs hold +938% | check 5 trades, win 60%, PF 4.47, +32% vs hold +102% | locked 6 trades, win 33%, PF 1.82, +13% vs hold +46%
crossover candidates that fit: ['TLT-cross', 'IEF-cross', 'EEM-cross', 'AAPL-cross'] | passed to locked test: ['TLT-cross', 'IEF-cross', 'AAPL-cross']

--- LOCKED TEST (sleeves, run once) ---
  QQQ-dip        tune 240 trades PF 1.37 | locked 45 trades, +1.4% total -> PASS
  XLK-dip        tune 249 trades PF 1.38 | locked 41 trades, -15.3% total -> FAIL
  XLI-dip        tune 239 trades PF 1.42 | locked 45 trades, +24.0% total -> PASS
  XLC-dip        tune  64 trades PF 1.82 | locked 34 trades, -8.8% total -> FAIL
  SMH-dip        tune 224 trades PF 1.36 | locked 38 trades, -7.7% total -> FAIL
  TLT-cross      tune  26 trades PF 1.72 | locked  4 trades, -2.5% total -> FAIL
  IEF-cross      tune  26 trades PF 2.16 | locked  5 trades, +1.6% total -> PASS
  AAPL-cross     tune  32 trades PF 3.21 | locked  6 trades, +13.5% total -> PASS

=== STEP 5: ACCOUNT ===
  core alone             tune return/drawdown 0.46
  + AAPL-cross           tune return/drawdown 0.50
  + IEF-cross            tune return/drawdown 0.52
  + XLI-dip              tune return/drawdown 0.52
  half-size sleeves on volatile days: better on tune -> ON

--- LOCKED TEST (account, run once) ---
  full account    tune +12.1%/yr (max drop -22.5%) | locked +12.2%/yr (max drop -18.9%)
  core alone      tune +14.0%/yr (max drop -29.7%) | locked +14.5%/yr (max drop -26.0%)
  SPY buy & hold  tune +12.7%/yr (max drop -32.0%) | locked +12.3%/yr (max drop -19.8%)

============================================================
RESULTS TO PASTE (copy from here to the end)
============================================================
v9 rules-first | real data to 2026-12-08 | fingerprint 54a1f544f7
backtester self-checks: {'planted edge': 'PASS', 'pure noise': 'PASS', 'cheater caught': 'PASS', 'real rules pass guard': 'PASS'}
core: QQQ above 200-day else GLD; neighbors + double cost PASS
funnel: {'ideas': 67, 'fit': 22, 'profit': 18, 'trades': 18, 'pf': 11, 'neighbors': 10, 'check': 8, 'locked': 4}
video setup (AAPL 20/50 cross): tune 32 trades, win 50%, PF 3.21, +234% vs hold +938% | check 5 trades, win 60%, PF 4.47, +32% vs hold +102% | locked 6 trades, win 33%, PF 1.82, +13% vs hold +46%
bench (passed locked): ['QQQ-dip', 'XLI-dip', 'IEF-cross', 'AAPL-cross']
picked: ['AAPL-cross', 'IEF-cross', 'XLI-dip'] | half size on volatile days: True
LOCKED: account +12.2%/yr, max drop -18.9% | SPY +12.3%/yr, max drop -19.8%
APPROVED JSON:
{"version": "v9", "made": "2026-12-08", "synthetic": false, "backtester_ok": true, "core_ok": true, "core": {"engine": "QQQ", "safe": "GLD", "n": 200, "kind": "sma", "weight": 0.7}, "sleeves": [{"id": "AAPL-cross", "ticker": "AAPL", "kind": "cross", "params": {"fast": 20, "slow": 50, "trend": 0, "max_days": 0, "stop": 0.08}, "weight": 0.1}, {"id": "IEF-cross", "ticker": "IEF", "kind": "cross", "params": {"fast": 20, "slow": 50, "trend": 0, "max_days": 0, "stop": 0.08}, "weight": 0.1}, {"id": "XLI-dip", "ticker": "XLI", "kind": "dip", "params": {"rsi_n": 2, "rsi_max": 10, "trend": 200, "exit_ma": 5, "max_days": 10, "stop": 0.08}, "weight": 0.1}], "half_size_volatile": true, "locked": {"cagr": 0.122, "max_drop": -0.189, "spy_cagr": 0.1234}}
```
</details>
