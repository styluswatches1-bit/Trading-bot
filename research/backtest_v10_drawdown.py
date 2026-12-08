# Backtest v10 - KEEPING THE STOCK BOT'S DROPS UNDER 10% (Wyatt's real-money limit), Dec 8, 2026
# Runs on GitHub (Actions -> rules-backtest-v10). Research only: never trades and NEVER changes rules/approved.json.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v10_drawdown.py
#
# Why: in v9's toughest test (2025-now) the approved account made +12.2%/yr but fell 18.9% at worst. Wyatt's
# real-money rule is a 10% max drop. Putting less money in the bot shrinks drops and returns by the SAME amount,
# so an idea only counts if it gets more return PER UNIT OF DROP than that.
#
# What it does (settings and pass rules fixed before any result was seen):
#   1. Runs v9 silently for its price data and machinery, then rebuilds the LIVE bot exactly from rules/approved.json.
#      Self-check: the rebuilt account must match v9's own account, and this script's day-by-day loop must match
#      v9's vectorized math (so the drop controls below are measured on the same bot).
#   2. Drop controls, each only changing the 70% core (sleeves keep their own 8% stops):
#        vol     core shrinks when its asset is moving more than usual (x median 1-yr vol / 20-day vol, max 70%)
#        brake   core halves (35%) once the account is 5%+ below its peak; back to 70% within 2% of the peak
#        both    vol and brake together
#        core100 core switch on the 100-day average instead of the 200-day
#   3. A control HELPS only if: TUNE return/drop >= 1.1x the bot's, CHECK return/drop > the bot's, and every
#      neighbor setting also beats the bot on TUNE. The best helper (by TUNE return/drop) is the pick; else no change.
#   4. Real-money size: the share of money that keeps the pick's worst TUNE/CHECK drop within 10%.
#   5. LOCKED (2025-now) is reported, but v9 already showed those numbers, so it is NOT a clean test. The clean test
#      is the forward paper trial.

import contextlib
import io
import json
import os
import pathlib
import runpy
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
V9 = ROOT / "research" / "backtest_v9_rules_first.py"
APPROVED = ROOT / "rules" / "approved.json"
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
LIMIT = 0.10                      # Wyatt's real-money max drop
BRAKE_AT, BRAKE_BACK, BRAKE_W = 0.05, 0.02, 0.5
VOL_N, VOL_MED = 20, 252
HELP_TUNE = 1.10

print("=" * 60 + "\nBacktest v10: keeping drops under 10%" + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)
print("running v9 for its prices and machinery (quietly)...")
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    G = runpy.run_path(str(V9), run_name="v9")
O, H, L, C = G["O"], G["H"], G["L"], G["C"]
stats, win = G["stats"], G["win"]
TUNE, CHECK, LOCKED, COST = G["TUNE"], G["CHECK"], G["LOCKED"], G["COST"]
print(f"prices {C.index[0].date()} .. {C.index[-1].date()}; v9 backtester self-checks:",
      "PASS" if G["BACKTESTER_OK"] else "FAIL")

ap = json.loads(APPROVED.read_text())
if SYNTHETIC:                                     # fake prices: use v9's own picks so the code path is exercised
    ap = dict(ap, core=dict(ap["core"], engine=G["engine"], safe=G["safe"]),
              sleeves=[{"id": r["id"], "ticker": r["ticker"], "kind": r["kind"], "params": r["params"], "weight": G["SLEEVE_W"]}
                       for r in G["picked"]], half_size_volatile=bool(G["half"]))
core = ap["core"]
ENG, SAFE, CW = core["engine"], core["safe"], core.get("weight", 0.7)
print(f"live bot: core {CW:.0%} {ENG} above its {core.get('n', 200)}-day else {SAFE}; sleeves",
      [s["id"] for s in ap["sleeves"]], "| half size on volatile days:", ap.get("half_size_volatile"))

# ---------------- sleeves: exactly as v9 / the live bot ----------------
idx = C.index
sleeve_r = pd.Series(0.0, index=idx)
for s in ap["sleeves"]:
    t = s["ticker"]
    tr, held = G["simulate_sleeve"](O[t], H[t], L[t], C[t], s["kind"], s["params"])
    w = pd.Series(s.get("weight", 0.1), index=idx)
    if ap.get("half_size_volatile"):
        w = w.where(~G["volatile_day"].reindex(idx).fillna(False).astype(bool), s.get("weight", 0.1) / 2)
    sleeve_r = sleeve_r + w * G["sleeve_daily_returns"](O[t], C[t], held, tr).reindex(idx).fillna(0.0)
sleeve_r = sleeve_r.to_numpy()

# ---------------- core: day-by-day loop so the core weight can react to the account ----------------
oo = (O.shift(-1) / O - 1)
oo_e, oo_s = oo[ENG].fillna(0.0).to_numpy(), oo[SAFE].fillna(0.0).to_numpy()


def core_on(n=core.get("n", 200), kind=core.get("kind", "sma")):
    return G["core_in_engine"](C[ENG], n, kind).reindex(idx).fillna(False).astype(float).to_numpy()


def vol_scale(n=VOL_N, med=VOL_MED, on=None):
    """Core multiplier from the HELD asset's volatility, decided at each close with data up to that close."""
    out = {}
    for a in (ENG, SAFE):
        v = C[a].pct_change().rolling(n, min_periods=n).std()
        m = v.rolling(med, min_periods=med // 2).median()
        out[a] = (m / v).clip(upper=1.0).fillna(1.0).reindex(idx).fillna(1.0).to_numpy()
    on = core_on() if on is None else on
    return np.where(on > 0.5, out[ENG], out[SAFE])


def run(on, scale=None, brake=None, cw=CW, cost=COST, band=0.0, count=None):
    """Account daily returns. Weights decided at close t are held from open t+1 (v9's convention: day t's return
    is open t -> open t+1 with the weights decided at close t-1). The brake looks at the account only through the
    return that ended at today's open, so it never uses tomorrow's price. band > 0: the core is only resized when
    its target moves by at least `band` of the account (a switch between engine and safe asset always trades).
    count: optional list that gets the number of core trades."""
    n = len(idx)
    r = np.zeros(n)
    w_prev = np.zeros(2)
    eq, peak, braked = 1.0, 1.0, False
    w_dec = np.zeros(2)                                   # weights decided at the previous close
    k_held, on_held, trades = None, None, 0
    for t in range(n):
        held = w_dec
        r[t] = held[0] * oo_e[t] + held[1] * oo_s[t] - cost * np.abs(held - w_prev).sum() + sleeve_r[t]
        w_prev = held
        k = cw * (scale[t] if scale is not None else 1.0)
        if brake is not None:                             # account through yesterday's return (known at today's close)
            if t >= 1:
                eq *= 1 + r[t - 1]
                peak = max(peak, eq)
            dd = eq / peak - 1
            if not braked and dd <= -brake[0]:
                braked = True
            elif braked and dd >= -brake[1]:
                braked = False
            if braked:
                k *= BRAKE_W
        if k_held is None or on[t] != on_held or abs(k - k_held) >= band:
            if k_held is not None and (on[t] != on_held or abs(k - k_held) > 1e-12):
                trades += 1
            k_held, on_held = k, on[t]
        w_dec = np.array([k_held * on[t], k_held * (1 - on[t])])
    if count is not None:
        count.append(trades)
    return pd.Series(r, index=idx)


ON = core_on()
BASE = run(ON)

# ---------------- self-checks ----------------
checks = {"v9 backtester": bool(G["BACKTESTER_OK"])}
v9_style = G["run_weights"](pd.DataFrame({ENG: ON * CW, SAFE: (1 - ON) * CW}, index=idx), O) + sleeve_r
gap = float((BASE - v9_style.reindex(idx).fillna(0)).abs().max())
checks["loop matches v9 math"] = gap < 1e-9
print(f"self-check: day-by-day loop vs v9's math, biggest daily gap {gap:.2e} ->", "PASS" if checks["loop matches v9 math"] else "FAIL")
if not SYNTHETIC:
    lk = stats(win(BASE, LOCKED))
    same = abs(lk["cagr"] - ap["locked"]["cagr"]) < 0.006 and abs(lk["mdd"] - ap["locked"]["max_drop"]) < 0.006
    checks["matches approved numbers"] = same
    print(f"self-check: rebuilt bot 2025-now {lk['cagr']:+.1%}/yr, drop {lk['mdd']:.1%} vs approved "
          f"{ap['locked']['cagr']:+.1%}/yr, {ap['locked']['max_drop']:.1%} ->", "PASS" if same else "FAIL (new data since approval can move it a little)")
# look-ahead guard on the volatility multiplier: cut the data at random days, today's value must not change
rng = np.random.default_rng(3)
full = vol_scale()
ok = True
for d in rng.choice(np.arange(400, len(idx) - 5), size=25, replace=False):
    cut_C = C.iloc[: d + 1]
    vals = []
    for a in (ENG, SAFE):
        v = cut_C[a].pct_change().rolling(VOL_N, min_periods=VOL_N).std()
        m = v.rolling(VOL_MED, min_periods=VOL_MED // 2).median()
        vals.append(float((m / v).clip(upper=1.0).fillna(1.0).iloc[-1]))
    want = vals[0] if ON[d] > 0.5 else vals[1]
    ok &= abs(want - full[d]) < 1e-12
checks["vol control has no look-ahead"] = bool(ok)
print("self-check: volatility control uses no future prices ->", "PASS" if ok else "FAIL")
OK = all(checks.values())

# ---------------- candidates + neighbors ----------------
VS = vol_scale()
CANDS = {
    "bot as is": lambda: BASE,
    "vol": lambda: run(ON, scale=VS),
    "brake": lambda: run(ON, brake=(BRAKE_AT, BRAKE_BACK)),
    "both": lambda: run(ON, scale=VS, brake=(BRAKE_AT, BRAKE_BACK)),
    "core100": lambda: run(core_on(100)),
}
NEIGH = {
    "vol": [lambda: run(ON, scale=vol_scale(10)), lambda: run(ON, scale=vol_scale(40))],
    "brake": [lambda: run(ON, brake=(0.04, 0.02)), lambda: run(ON, brake=(0.06, 0.02))],
    "both": [lambda: run(ON, scale=vol_scale(10), brake=(0.04, 0.02)), lambda: run(ON, scale=vol_scale(40), brake=(0.06, 0.02))],
    "core100": [lambda: run(core_on(150)), lambda: run(core_on(100, "ema"))],
}
R = {k: f() for k, f in CANDS.items()}
spy = (O["SPY"].shift(-1) / O["SPY"] - 1).reindex(idx).fillna(0.0)


def row(name, r):
    a, b, c = stats(win(r, TUNE)), stats(win(r, CHECK)), stats(win(r, LOCKED))
    return (f"  {name:10s} TUNE {a['cagr']:+.1%}/yr drop {a['mdd']:.1%} r/d {a['rdd']:.2f} | "
            f"CHECK {b['cagr']:+.1%}/yr drop {b['mdd']:.1%} r/d {b['rdd']:.2f} | "
            f"2025-now* {c['cagr']:+.1%}/yr drop {c['mdd']:.1%}")


print("\n=== RESULTS (r/d = yearly return per 1% of worst drop; higher = better) ===")
for k, r in R.items():
    print(row(k, r))
print(row("SPY hold", spy))
print("  * 2025-now was already seen in v9: shown for interest, not a clean test")

base_t, base_c = stats(win(BASE, TUNE))["rdd"], stats(win(BASE, CHECK))["rdd"]
helpers = {}
print("\n=== DOES ANY CONTROL HELP? (rules fixed before the run) ===")
for k in ("vol", "brake", "both", "core100"):
    t, c = stats(win(R[k], TUNE))["rdd"], stats(win(R[k], CHECK))["rdd"]
    nb = [stats(win(f(), TUNE))["rdd"] for f in NEIGH[k]]
    ok_t, ok_c, ok_n = t >= HELP_TUNE * base_t, c > base_c, all(x > base_t for x in nb)
    print(f"  {k:8s} tune r/d {t:.2f} vs {base_t:.2f} x{HELP_TUNE} {'PASS' if ok_t else 'FAIL'} | check {c:.2f} vs {base_c:.2f} "
          f"{'PASS' if ok_c else 'FAIL'} | neighbors {', '.join(f'{x:.2f}' for x in nb)} {'PASS' if ok_n else 'FAIL'}")
    if ok_t and ok_c and ok_n:
        helpers[k] = t
pick = max(helpers, key=helpers.get) if helpers else "bot as is"
P = R[pick]
worst = min(stats(win(P, TUNE))["mdd"], stats(win(P, CHECK))["mdd"])
share = min(1.0, np.floor(LIMIT / abs(worst) * 20) / 20) if worst < 0 else 1.0
pt, pc = stats(win(P, TUNE)), stats(win(P, CHECK))

print("\n" + "=" * 60 + "\nRESULTS TO PASTE (copy from here to the end)\n" + "=" * 60)
print("v10 drawdown test |", "SYNTHETIC TEST DATA" if SYNTHETIC else f"real data to {C.index[-1].date()}", "| approved",
      ap.get("fingerprint", "?"))
print("self-checks:", {k: ("PASS" if v else "FAIL") for k, v in checks.items()})
for k, r in R.items():
    print(row(k, r))
print(row("SPY hold", spy))
print("helps (all 3 rules):", list(helpers) or "none")
print(f"pick: {pick} | worst drop 2012-2024 {worst:.1%} | TUNE {pt['cagr']:+.1%}/yr, CHECK {pc['cagr']:+.1%}/yr")
print(f"REAL-MONEY SIZE: put at most {share:.0%} of the money you'd trade into the bot (the rest in cash) "
      f"to keep the worst 2012-2024 drop within {LIMIT:.0%}." if share < 1 else
      f"REAL-MONEY SIZE: the pick's worst 2012-2024 drop is already within {LIMIT:.0%}.")
if not OK:
    print("NOT TRUSTED: a self-check failed. Don't act on these numbers.")

# ---------------- 6. Realistic resizing (added Dec 8 after the first run; bands and pass rules fixed before this ran) ----
# The live bot can't resize the core by tiny amounts every day. It resizes only when the target moves by BAND of the
# account or more. The banded volatility control must pass the SAME 3 rules against the bot as is, and so must the
# 5% and 15% neighbor bands.
BAND, NEIGH_BANDS = 0.10, (0.05, 0.15)
cnt_base, cnt_daily, cnt_band = [], [], []
run(ON, count=cnt_base)
run(ON, scale=VS, count=cnt_daily)
RB = run(ON, scale=VS, band=BAND, count=cnt_band)
yrs = len(idx) / 252
bt, bc = stats(win(RB, TUNE))["rdd"], stats(win(RB, CHECK))["rdd"]
nbs = [stats(win(run(ON, scale=VS, band=b), TUNE))["rdd"] for b in NEIGH_BANDS]
okb = [bt >= HELP_TUNE * base_t, bc > base_c, all(x > base_t for x in nbs)]
BAND_PASS = all(okb) and OK
print("\n=== REALISTIC RESIZING (core resized only when its target moves 10%+ of the account) ===")
print(row("vol banded", RB))
print(f"  core trades per year: bot as is {cnt_base[0] / yrs:.1f}, vol daily {cnt_daily[0] / yrs:.1f}, vol banded {cnt_band[0] / yrs:.1f}")
print(f"  tune r/d {bt:.2f} vs {base_t:.2f} x{HELP_TUNE} {'PASS' if okb[0] else 'FAIL'} | check {bc:.2f} vs {base_c:.2f} "
      f"{'PASS' if okb[1] else 'FAIL'} | neighbor bands 5%/15% {nbs[0]:.2f}/{nbs[1]:.2f} {'PASS' if okb[2] else 'FAIL'}")
print("BANDED VOLATILITY CONTROL:", "PASS -> OK to build into the live bot (Wyatt said go on Dec 8)" if BAND_PASS
      else "FAIL -> don't build it")
print("NOTE: research only. rules/ is unchanged by this script; any change to the bot needs Wyatt's OK.")
