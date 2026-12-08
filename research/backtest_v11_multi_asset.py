# Backtest v11 - IDEA #1: SPREAD THE STOCK BOT'S CORE ACROSS 7 ASSETS (Dec 8, 2026)
# Runs on GitHub (Actions -> rules-backtest-v11). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v11_multi_asset.py
#
# Why: the live core holds QQQ or gold. Different assets tend to fall at different times, so a core spread over
# several, each only while it trends up, might cut drops (Wyatt's 10% real-money limit) more than it cuts returns.
#
# Rules fixed 2026-12-08 BEFORE any result was seen:
#   BASELINE  the live bot today: QQQ/GLD core with the banded volatility control (v10) + the approved sleeves.
#   MULTI     core = SPY, EFA, EEM, IEF, VNQ, DBC, GLD (US stocks, developed and emerging stocks, bonds, real estate,
#             commodities, gold), 10% each (70% total), each held only while it closes above its 200-day average;
#             otherwise that 10% sits in cash. Same sleeves.
#   MULTI-VOL the same, each asset's 10% also shrunk by the v10 volatility multiplier (median / current 20-day vol).
#   A version HELPS only if: 2012-22 return per unit of drop >= 1.1x the baseline's, 2023-24 return per unit of drop
#   better than the baseline's, and its 150-day and 250-day neighbors also beat the baseline on 2012-22.
#   2025-now was already seen in v9/v10: reported, not a clean test.

import contextlib
import io
import os
import pathlib
import runpy

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
ASSETS = ["SPY", "EFA", "EEM", "IEF", "VNQ", "DBC", "GLD"]
SHARE = 0.70 / len(ASSETS)
HELP_TUNE, LIMIT = 1.10, 0.10

print("=" * 60 + "\nBacktest v11: multi-asset trend core" + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)
print("running v10 (and v9 inside it) for prices, the live bot and its machinery (quietly)...")
with contextlib.redirect_stdout(io.StringIO()):
    T = runpy.run_path(str(ROOT / "research" / "backtest_v10_drawdown.py"), run_name="v10")
G = T["G"]                                   # v9's globals
O, C, idx = T["O"].copy(), T["C"].copy(), T["idx"]
stats, win, run_weights = T["stats"], T["win"], G["run_weights"]
TUNE, CHECK, LOCKED, COST = T["TUNE"], T["CHECK"], T["LOCKED"], T["COST"]
BASE = T["RB"]                               # the live bot today (banded volatility control)
sleeve_r = pd.Series(T["sleeve_r"], index=idx)
checks = {"v9/v10 self-checks": bool(T["OK"])}

missing = [a for a in ASSETS if a not in C.columns]
if missing:
    if SYNTHETIC:
        o2, _, _, c2 = G["synthetic_prices"](missing)
    else:
        px = G["yf"].download(missing, start=G["START"], auto_adjust=True, progress=False, threads=True)
        o2, c2 = px["Open"], px["Close"]
        if isinstance(c2, pd.Series):
            o2, c2 = o2.to_frame(missing[0]), c2.to_frame(missing[0])
    for a in missing:
        O[a], C[a] = o2[a].reindex(idx), c2[a].reindex(idx)
print(f"prices {idx[0].date()} .. {idx[-1].date()}; added {missing}; first prices:",
      {a: str(C[a].first_valid_index().date()) for a in ASSETS})
checks["all 7 assets have prices from 2011"] = all(C[a].first_valid_index() <= pd.Timestamp("2011-06-30") for a in ASSETS)


def core_scale(c, n=20, med=252):
    v = c.pct_change(fill_method=None).rolling(n, min_periods=n).std()
    m = v.rolling(med, min_periods=med // 2).median()
    return (m / v).clip(upper=1.0).fillna(1.0)


def multi(n=200, vol=False):
    W = {}
    for a in ASSETS:
        on = G["core_in_engine"](C[a], n, "sma").astype(float).reindex(idx).fillna(0.0)
        w = SHARE * on
        if vol:
            w = w * core_scale(C[a]).reindex(idx).fillna(1.0)
        W[a] = w
    W = pd.DataFrame(W, index=idx)
    r = run_weights(W, O[ASSETS].reindex(idx)) .reindex(idx).fillna(0.0) + sleeve_r
    flips = int((W.diff().abs() > 1e-12).sum().sum())
    return r, flips / (len(idx) / 252)


# self-check: the same runner gives v10's numbers for the plain QQQ/GLD core (so MULTI is measured the same way)
eng, safe, cw = T["ENG"], T["SAFE"], T["CW"]
on0 = pd.Series(T["ON"], index=idx)
plain = run_weights(pd.DataFrame({eng: on0 * cw, safe: (1 - on0) * cw}, index=idx), O).reindex(idx).fillna(0.0) + sleeve_r
gap = float((plain - T["BASE"]).abs().max())
checks["runner matches v10"] = gap < 1e-9
print(f"self-check: runner vs v10's bot-before numbers, biggest daily gap {gap:.1e} ->", "PASS" if gap < 1e-9 else "FAIL")
# look-ahead guard: each asset's trend switch and volatility multiplier on a day must not change if later days are cut
rng = np.random.default_rng(4)
ok = True
for a in ASSETS:
    full_on, full_v = G["core_in_engine"](C[a], 200, "sma"), core_scale(C[a])
    for d in rng.choice(np.arange(400, len(idx) - 5), size=8, replace=False):
        cut = C[a].iloc[: d + 1]
        ok &= bool(full_on.iloc[d]) == bool(G["core_in_engine"](cut, 200, "sma").iloc[-1])
        ok &= abs(float(full_v.iloc[d]) - float(core_scale(cut).iloc[-1])) < 1e-12
checks["no look-ahead"] = bool(ok)
print("self-check: trend switches and volatility multipliers use no future prices ->", "PASS" if ok else "FAIL")
OK = all(checks.values())

R = {"live bot": (BASE, None)}
R["MULTI"] = multi()
R["MULTI-VOL"] = multi(vol=True)
NEIGH = {"MULTI": [multi(150), multi(250)], "MULTI-VOL": [multi(150, True), multi(250, True)]}
spy = (O["SPY"].shift(-1) / O["SPY"] - 1).reindex(idx).fillna(0.0)


def row(name, r, tpy=None):
    a, b, c = stats(win(r, TUNE)), stats(win(r, CHECK)), stats(win(r, LOCKED))
    return (f"  {name:10s} 2012-22 {a['cagr']:+.1%}/yr drop {a['mdd']:.1%} r/d {a['rdd']:.2f} | "
            f"2023-24 {b['cagr']:+.1%}/yr drop {b['mdd']:.1%} r/d {b['rdd']:.2f} | "
            f"2025-now* {c['cagr']:+.1%}/yr drop {c['mdd']:.1%}" + (f" | {tpy:.0f} core trades/yr" if tpy else ""))


print("\n=== RESULTS (r/d = yearly return per 1% of worst drop; higher = better) ===")
for k, (r, tpy) in R.items():
    print(row(k, r, tpy))
print(row("SPY hold", spy))
print("  * 2025-now was already seen: shown for interest, not a clean test")
bt, bc = stats(win(BASE, TUNE))["rdd"], stats(win(BASE, CHECK))["rdd"]
helpers = {}
print("\n=== DOES IT HELP? (rules fixed before the run) ===")
for k in ("MULTI", "MULTI-VOL"):
    r = R[k][0]
    t, c = stats(win(r, TUNE))["rdd"], stats(win(r, CHECK))["rdd"]
    nb = [stats(win(x[0], TUNE))["rdd"] for x in NEIGH[k]]
    oks = [t >= HELP_TUNE * bt, c > bc, all(x > bt for x in nb)]
    print(f"  {k:9s} 2012-22 r/d {t:.2f} vs {bt:.2f} x{HELP_TUNE} {'PASS' if oks[0] else 'FAIL'} | 2023-24 {c:.2f} vs {bc:.2f} "
          f"{'PASS' if oks[1] else 'FAIL'} | 150/250-day {nb[0]:.2f}/{nb[1]:.2f} {'PASS' if oks[2] else 'FAIL'}")
    if all(oks):
        helpers[k] = t
pick = max(helpers, key=helpers.get) if helpers else None
print("\n" + "=" * 60 + "\nRESULTS TO PASTE (copy from here to the end)\n" + "=" * 60)
print("v11 multi-asset core |", "SYNTHETIC TEST DATA" if SYNTHETIC else f"real data to {idx[-1].date()}")
print("self-checks:", {k: ("PASS" if v else "FAIL") for k, v in checks.items()})
for k, (r, tpy) in R.items():
    print(row(k, r, tpy))
print(row("SPY hold", spy))
print("helps (all 3 rules):", list(helpers) or "none")
if pick and OK:
    P = R[pick][0]
    worst = min(stats(win(P, TUNE))["mdd"], stats(win(P, CHECK))["mdd"])
    share = min(1.0, np.floor(LIMIT / abs(worst) * 20) / 20) if worst < 0 else 1.0
    print(f"VERDICT: {pick} PASSED. Worst 2012-2024 drop {worst:.1%}; real money could go {share:.0%} into the bot "
          f"(vs ~55% today). Building it into the live bot needs Wyatt's OK and its own paper trial.")
elif not OK:
    print("VERDICT: NOT TRUSTED - a self-check failed.")
else:
    print("VERDICT: FAIL. Spreading the core did not beat the live bot on return per unit of drop. Keep the current core.")
