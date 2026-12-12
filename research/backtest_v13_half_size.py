# Backtest v13 - HALF SIZE ON VOLATILE DAYS, sized the way the live bot really does it, + a LUCK CHECK (Dec 12, 2026)
# Runs on GitHub (Actions -> rules-backtest-v13). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v13_half_size.py
#
# Why (quant review, Dec 12): v9 switched "half size on volatile days" ON because it scored better on 2012-22. But
# v9 and v10 resize every sleeve EVERY DAY it is held (10% on calm days, 5% on volatile ones, for free), while the
# live bot picks the size once, at the buy, and keeps it. The evidence for the setting came from something the bot
# doesn't do. Fixed on 2026-12-12 BEFORE any result was seen:
#   DAILY  the backtests' version (v10's live-bot rebuild, RB): sleeve size changes each day of a trade.
#   ENTRY  the live bot's version: half size for the whole trade if the decision close was volatile, else full.
#   OFF    always full size (10%).
#   KEEP half size only if ENTRY beats OFF on return per unit of drop in 2012-22 AND in 2023-24. Otherwise the
#   recommendation is to turn it off (rules/approved.json changes only when Wyatt asks).
#   2025-now was already seen in v9/v10: reported, not a clean test.
# LUCK CHECK (Deflated Sharpe Ratio, Bailey & Lopez de Prado 2014) on the live version (ENTRY): the chance that the
# bot's edge over its SPY exposure (daily return minus beta x SPY) is real rather than the best of N lucky tries.
# About 40 stock versions have been tested on this history, many near-copies, so N = 10, 20 and 40 are shown for
# 2012-22 (where everything was chosen); 2023-24 and 2025-now count as single tests (N = 1).
# Read: 0.95+ = edge likely real; 0.50-0.95 = can't tell from luck yet; under 0.50 = probably luck.

import contextlib
import io
import math
import os
import pathlib
import runpy
from datetime import datetime, timezone
from statistics import NormalDist

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v13_results.md"))
TRIALS = (10, 20, 40)
ND = NormalDist()
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v13: half size on volatile days, live-style + luck check"
    + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)
print("running v10 (and v9 inside it) quietly...", flush=True)
with contextlib.redirect_stdout(io.StringIO()):
    T = runpy.run_path(str(ROOT / "research" / "backtest_v10_drawdown.py"), run_name="v10")
G, ap, idx = T["G"], T["ap"], T["idx"]
stats, win, run, vol_scale = T["stats"], T["win"], T["run"], T["vol_scale"]
TUNE, CHECK, LOCKED, BAND = T["TUNE"], T["CHECK"], T["LOCKED"], T["BAND"]
O, H, L, C = T["O"], T["H"], T["L"], T["C"]
ON = np.asarray(T["ON"], dtype=float)
INFO_ONLY = {"matches approved numbers"}               # frozen Dec 8 figures that newer prices move (see v12)
checks = {f"v10: {k}": bool(v) for k, v in T["checks"].items() if k not in INFO_ONLY}
half = bool(ap.get("half_size_volatile"))
vd = G["volatile_day"].reindex(idx).fillna(False).astype(bool).to_numpy()   # known at the close before each day

# ---------------- the three sleeve versions (core identical) ----------------
n = len(idx)
daily, entry, off = np.zeros(n), np.zeros(n), np.zeros(n)
trades = 0
halved = 0
for s in ap["sleeves"]:
    t, W = s["ticker"], s.get("weight", 0.1)
    tr, held = G["simulate_sleeve"](O[t], H[t], L[t], C[t], s["kind"], s["params"])
    dr = G["sleeve_daily_returns"](O[t], C[t], held, tr).reindex(idx).fillna(0.0).to_numpy()
    daily += dr * (np.where(vd, W / 2, W) if half else W)
    w_entry = np.zeros(n)                              # only trade days carry a return, so other days don't matter
    for x in tr:
        i0, i1 = idx.get_loc(x["entry"]), idx.get_loc(x["exit"])
        small = half and bool(vd[i0])                  # vd at the fill day = SPY's volatility at the decision close
        w_entry[i0:i1 + 1] = W / 2 if small else W
        trades += 1
        halved += small
    entry += dr * w_entry
    off += dr * W
checks["daily version = v10's sleeves"] = float(np.abs(daily - np.asarray(T["sleeve_r"])).max()) < 1e-12

g = run.__globals__                                    # v10's run() reads its module-level sleeve_r


def account(sleeve_arr):
    keep = g["sleeve_r"]
    g["sleeve_r"] = sleeve_arr
    try:
        return run(ON, scale=vol_scale(on=ON), band=BAND)
    finally:
        g["sleeve_r"] = keep


A = {"DAILY": account(daily), "ENTRY": account(entry), "OFF": account(off)}
checks["DAILY = the live-bot rebuild (v10 RB)"] = float((A["DAILY"] - T["RB"]).abs().max()) < 1e-12
OK = all(checks.values())


def fmt(r, w):
    s = stats(win(r, w))
    return f"{s['cagr']:+.1%}/yr drop {s['mdd']:.1%} r/d {s['rdd']:.2f}"


def rdd(r, w):
    return stats(win(r, w))["rdd"]


out("self-checks: " + str({k: ("PASS" if v else "FAIL") for k, v in checks.items()}))
out(f"live sleeves: {[s['id'] for s in ap['sleeves']]} | half size on volatile days in approved.json: {half} | "
    f"{trades} sleeve trades since {idx[0].year}, {halved} of them half size at the buy")
for k in ("DAILY", "ENTRY", "OFF"):
    out(f"  {k:6s} 2012-22 {fmt(A[k], TUNE)} | 2023-24 {fmt(A[k], CHECK)} | 2025-now* {fmt(A[k], LOCKED)}")
oks = [rdd(A["ENTRY"], TUNE) > rdd(A["OFF"], TUNE), rdd(A["ENTRY"], CHECK) > rdd(A["OFF"], CHECK)]
out(f"  ENTRY vs OFF: 2012-22 r/d {rdd(A['ENTRY'], TUNE):.2f} vs {rdd(A['OFF'], TUNE):.2f} "
    f"{'PASS' if oks[0] else 'FAIL'} | 2023-24 {rdd(A['ENTRY'], CHECK):.2f} vs {rdd(A['OFF'], CHECK):.2f} "
    f"{'PASS' if oks[1] else 'FAIL'}")
out("  * 2025-now was already seen in v9/v10: shown for interest, not a clean test")
if not OK:
    out("HALF SIZE VERDICT: NOT TRUSTED - a self-check failed.")
elif not half:
    out("HALF SIZE VERDICT: approved.json has half size off; nothing to decide.")
elif all(oks):
    out("HALF SIZE VERDICT: KEEP. Sized at the buy (as the live bot does), half size still helps in both periods.")
else:
    out("HALF SIZE VERDICT: TURN OFF (Wyatt decides). Sized at the buy, as the live bot really does it, half size does "
        "not beat full size in both periods; v9's pick came from daily resizing the bot doesn't do.")


# ---------------- luck check (Deflated Sharpe Ratio) on the live version ----------------
def dsr(r, n_trials):
    """Chance (0-1) that the true Sharpe of r is above what the best of n_trials lucky tries would show (luck-only
    spread of Sharpe = 1/T). Returns (score, yearly Sharpe, yearly luck bar)."""
    r = np.asarray(r, dtype=float)
    r = r[~np.isnan(r)]
    T_ = len(r)
    sd = r.std(ddof=1)
    if T_ < 30 or sd == 0:
        return float("nan"), float("nan"), float("nan")
    sr = r.mean() / sd
    z0 = (r - r.mean()) / r.std(ddof=0)
    g3, g4 = float(np.mean(z0 ** 3)), float(np.mean(z0 ** 4))
    if n_trials <= 1:
        sr0 = 0.0
    else:
        eg = 0.5772156649                              # Euler-Mascheroni constant
        sr0 = math.sqrt(1.0 / T_) * ((1 - eg) * ND.inv_cdf(1 - 1 / n_trials) + eg * ND.inv_cdf(1 - 1 / (n_trials * math.e)))
    den = 1 - g3 * sr + (g4 - 1) / 4 * sr ** 2
    z = (sr - sr0) * math.sqrt(T_ - 1) / math.sqrt(max(den, 1e-12))
    return ND.cdf(z), sr * math.sqrt(252), sr0 * math.sqrt(252)


spy = T["oo"]["SPY"].reindex(idx).fillna(0.0)          # SPY open to open, the same days as the account's returns
bot = A["ENTRY"]


def active(w):
    b, m = win(bot, w), win(spy, w)
    beta = float(np.cov(b, m)[0, 1] / np.var(m, ddof=1)) if np.var(m) > 0 else 0.0
    return b - beta * m, beta


out("")
out("LUCK CHECK on the live version (ENTRY). Edge = daily return minus beta x SPY (what SPY exposure explains).")
for name, w, trials in (("2012-22", TUNE, TRIALS), ("2023-24", CHECK, (1,)), ("2025-now*", LOCKED, (1,))):
    act, beta = active(w)
    raw0 = dsr(win(bot, w), 1)
    parts = []
    for k in trials:
        sc, sr, bar = dsr(act, k)
        parts.append(f"N={k}: {sc:.2f} (edge Sharpe {sr:+.2f}/yr vs luck bar {bar:.2f})")
    out(f"  {name:9s} beta {beta:.2f} | bot's own Sharpe {raw0[1]:+.2f}/yr | edge over SPY exposure: " + "; ".join(parts))
out("  Read: 0.95+ = edge likely real; 0.50-0.95 = can't tell from luck yet; under 0.50 = probably luck.")
out("NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v13 half size (live-style) + luck check, run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data to {idx[-1].date()}.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
