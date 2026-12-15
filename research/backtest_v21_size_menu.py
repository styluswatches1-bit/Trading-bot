# Backtest v21 - THE SIZE MENU: what the bot would have made and lost with more of the money in the market, next to
# the S&P 500, 2006-now (Dec 15, 2026). Runs on GitHub (Actions -> rules-backtest-v21). Research only.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v21_size_menu.py
#
# Why: Wyatt wants the bot to make more money than the S&P 500. v14-v20 showed the bot's timing beats a coin flip in
# long down markets but not in rising ones, and no timing fix changed that (v20: 0 of 11 markets). So the one honest
# lever left is SIZE: how much of the money the bot keeps in the market. More size means more return in bull years
# AND bigger drops; this script shows both, so Wyatt can choose with the numbers in front of him. No borrowing: every
# row stays at or under 100% of the money. Wyatt left the choice to Claude ("whatever's best to you"): Claude ruled
# out borrowing and lets him pick from this menu. Not a pass/fail test, and no timing rule changes, so it adds no
# luck risk; the rows below were fixed before the run.
# ROWS (same rules, same volatility control and 10% band as the live bot; only the sizes change):
#   TODAY      core 70% + three sleeves at 10% each (the live bot), idle cash earns nothing (as the paper account)
#   TODAY+T    the same, idle cash in a T-bill fund (BIL, from its 2007 start; 0% before)
#   85%+T      core 85% + three sleeves at 5% each, idle cash in T-bills
#   100%+T     core 100%, no sleeves, idle cash in T-bills (still never more than 100% of the money)
# PERIODS: 2006-11 (never seen by any rule choice), 2012-22 (where the rules were picked), 2023-24, 2025-now, 2006-now.
# Also shown: the share of the money that keeps each row's worst drop (any period) inside Wyatt's 10% limit.
# Caveat: QQQ was picked as the engine on 2012-22 data; it also beat SPY in the never-seen 2006-11 years, but tech
# leading the market is not guaranteed.

import contextlib
import io
import os
import pathlib
import runpy
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
N_RAND = int(os.environ.get("BT_N", "50" if SYNTHETIC else "1000"))
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v21_results.md"))
PASS_TUNE, PASS_CHECK = 0.90, 0.75
EARLY_START = "2004-12-01"                            # GLD started trading on 2004-11-18
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v21: the size menu - how much money in the market, vs the S&P 500 (2006-now)"
    + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)
print("running v10 (and v9 inside it) quietly with prices from Dec 2004 (v16 proved it is the same bot)...", flush=True)
V9_SRC = (ROOT / "research" / "backtest_v9_rules_first.py").read_text()
V10_SRC = (ROOT / "research" / "backtest_v10_drawdown.py").read_text()
V9_LINE, V10_LINE = 'START = "2011-01-01"', 'V9 = ROOT / "research" / "backtest_v9_rules_first.py"'
assert V9_SRC.count(V9_LINE) == 1 and V10_SRC.count(V10_LINE) == 1, "v9/v10 changed: update v16"
TMP9, TMP10 = ROOT / "research" / "_tmp_v21_v9.py", ROOT / "research" / "_tmp_v21_v10.py"
try:                                                   # same scripts, only the first price date changed
    TMP9.write_text(V9_SRC.replace(V9_LINE, f'START = "{EARLY_START}"'))
    TMP10.write_text(V10_SRC.replace(V10_LINE, f'V9 = ROOT / "research" / "{TMP9.name}"'))
    with contextlib.redirect_stdout(io.StringIO()):
        T = runpy.run_path(str(TMP10), run_name="v10")
finally:
    TMP9.unlink(missing_ok=True)
    TMP10.unlink(missing_ok=True)
G, ap, idx = T["G"], T["ap"], T["idx"]
stats, win, run = T["stats"], T["win"], T["run"]
TUNE, CHECK, LOCKED, BAND, COST = T["TUNE"], T["CHECK"], T["LOCKED"], T["BAND"], T["COST"]
O, H, L, C = T["O"], T["H"], T["L"], T["C"]
ENG, SAFE = T["ENG"], T["SAFE"]
ON = np.asarray(T["ON"], dtype=float)
n = len(idx)
rng = np.random.default_rng(21)
half = bool(ap.get("half_size_volatile"))
vd = G["volatile_day"].reindex(idx).fillna(False).astype(bool).to_numpy()
checks = {f"v10: {k}": bool(v) for k, v in T["checks"].items() if k != "matches approved numbers"}

# ---------------- account machinery (v10's loop, with the core's on/off and the sleeve returns swapped in) ----------
SC = {}
for a in (ENG, SAFE):
    v = C[a].pct_change().rolling(T["VOL_N"], min_periods=T["VOL_N"]).std()
    m = v.rolling(T["VOL_MED"], min_periods=T["VOL_MED"] // 2).median()
    SC[a] = (m / v).clip(upper=1.0).fillna(1.0).reindex(idx).fillna(1.0).to_numpy()


def scale_for(on):
    return np.where(on > 0.5, SC[ENG], SC[SAFE])


g = run.__globals__


def account(sleeve_arr, on=ON, brake=None):
    keep = g["sleeve_r"]
    g["sleeve_r"] = np.asarray(sleeve_arr, dtype=float)
    try:
        return run(on, scale=scale_for(on), band=BAND, brake=brake)
    finally:
        g["sleeve_r"] = keep


checks["scale_for = v10's vol_scale"] = float(np.abs(scale_for(ON) - T["vol_scale"](on=ON)).max()) < 1e-12
checks["account() rebuilds v10's live bot (RB)"] = float((account(T["sleeve_r"]) - T["RB"]).abs().max()) < 1e-12

# ---------------- live sleeves, half size picked once at the buy (v13's ENTRY = what the live bot does) ----------------
Ov, Cv = {}, {}
live_sl = np.zeros(n)
sleeve_trades = []                                    # (ticker, weight, days from entry to exit) of every real trade
for s in ap["sleeves"]:
    t, W = s["ticker"], s.get("weight", 0.1)
    Ov[t], Cv[t] = O[t].reindex(idx).to_numpy(), C[t].reindex(idx).to_numpy()
    tr, held = G["simulate_sleeve"](O[t], H[t], L[t], C[t], s["kind"], s["params"])
    dr = G["sleeve_daily_returns"](O[t], C[t], held, tr).reindex(idx).fillna(0.0).to_numpy()
    w_entry = np.zeros(n)
    for x in tr:
        i0, i1 = idx.get_loc(x["entry"]), idx.get_loc(x["exit"])
        w = W / 2 if (half and vd[i0]) else W
        w_entry[i0:i1 + 1] = w
        sleeve_trades.append((t, w, i1 - i0))
    live_sl += dr * w_entry
LIVE = account(live_sl)


def rand_sleeves(trades=None):
    """Every real sleeve trade, same ticker/size/length, moved to random non-overlapping days (buy and sell at opens)."""
    r = np.zeros(n)
    by_t = {}
    for t, w, ln in (sleeve_trades if trades is None else trades):
        by_t.setdefault(t, []).append((w, ln))
    for t, trs in by_t.items():
        o, c = Ov[t], Cv[t]
        first = int(np.argmax(np.isfinite(o) & np.isfinite(c)))
        order = rng.permutation(len(trs))
        lens = np.array([trs[k][1] for k in order]) + 1   # days touched: entry .. exit
        free = (n - 1 - first) - int(lens.sum())
        if free < 0:
            continue
        gaps = np.sort(rng.integers(0, free + 1, size=len(lens)))
        pos, prev_gap = first, 0
        for k, gp in zip(order, gaps):
            w, ln = trs[k]
            i0 = pos + int(gp - prev_gap)
            i1 = i0 + ln
            prev_gap, pos = gp, i1 + 1
            if ln == 0:
                r[i0] -= w * 2 * COST                 # in and out at the same open: only the costs
                continue
            r[i0] += w * (c[i0] / o[i0] - 1 - COST)
            if i1 > i0 + 1:
                r[i0 + 1:i1] += w * (c[i0 + 1:i1] / c[i0:i1 - 1] - 1)
            r[i1] += w * (o[i1] / c[i1 - 1] - 1 - COST)
    return np.nan_to_num(r)


# ---------------- random core: the real stretches, shuffled ----------------
def stretch_lengths(on):
    seg = np.split(on, np.flatnonzero(np.diff(on) != 0) + 1)
    return (np.array([len(s) for s in seg if s[0] > 0.5], dtype=int),
            np.array([len(s) for s in seg if s[0] <= 0.5], dtype=int))


ON_LENS, OFF_LENS = stretch_lengths(ON)


def rand_core(on_ref=None):
    """The core's real QQQ stretches and gold stretches, shuffled (on_ref: another core's on/off, default the live one)."""
    ON_LENS, OFF_LENS = stretch_lengths(ON) if on_ref is None else stretch_lengths(on_ref)
    share = (ON if on_ref is None else on_ref).mean()
    on_l, off_l, a, b = rng.permutation(ON_LENS), rng.permutation(OFF_LENS), 0, 0
    state = bool(rng.random() < share) if len(OFF_LENS) and len(ON_LENS) else bool(len(ON_LENS))
    res, i = np.zeros(n), 0
    while i < n:
        if state:
            if a >= len(on_l):
                on_l, a = rng.permutation(ON_LENS), 0
            ln, a = int(on_l[a]), a + 1
        else:
            if b >= len(off_l):
                off_l, b = rng.permutation(OFF_LENS), 0
            ln, b = int(off_l[b]), b + 1
        res[i:i + ln] = 1.0 if state else 0.0
        i += ln
        state = not state if len(OFF_LENS) and len(ON_LENS) else state
    return res


shares = [rand_core().mean() for _ in range(200)]
checks["random core: same share of days in the engine"] = abs(float(np.mean(shares)) - float(ON.mean())) < 0.03

# ---------------- the size menu ----------------
WINS = {"2006-11 (never seen)": ("2006-01-01", "2011-12-31"), "2012-22": ("2012-01-01", "2022-12-31"),
        "2023-24": ("2023-01-01", "2024-12-31"), "2025-now": ("2025-01-01", "2100-01-01"), "2006-now": ("2006-01-01", "2100-01-01")}
LIMIT = 0.10
oo_all = (O.shift(-1) / O - 1).reindex(idx)
bil = oo_all["BIL"].fillna(0.0).to_numpy() if "BIL" in oo_all.columns else np.zeros(n)
oo_e, oo_s = g["oo_e"], g["oo_s"]

# sleeve positions held over each day (open t -> open t+1), per unit of the live sleeve sizes
sleeve_share = np.zeros(n)
for s_ in ap["sleeves"]:
    t_, W = s_["ticker"], s_.get("weight", 0.1)
    tr, held = G["simulate_sleeve"](O[t_], H[t_], L[t_], C[t_], s_["kind"], s_["params"])
    for x in tr:
        i0, i1 = idx.get_loc(x["entry"]), idx.get_loc(x["exit"])
        w = W / 2 if (half and vd[i0]) else W
        sleeve_share[i0:i1] += w


def run_w(cw, sleeve_mult, tbill):
    """v10's account loop with the core weight `cw`, the sleeves scaled by `sleeve_mult`, and (if tbill) idle cash
    earning BIL. Returns daily returns."""
    scale = scale_for(ON)
    r = np.zeros(n)
    w_prev, w_dec = np.zeros(2), np.zeros(2)
    k_held = on_held = None
    idle_prev = 0.0
    sl = live_sl * sleeve_mult
    for t in range(n):
        held = w_dec
        r[t] = held[0] * oo_e[t] + held[1] * oo_s[t] - COST * np.abs(held - w_prev).sum() + sl[t]
        if tbill:
            idle = max(0.0, 1.0 - held.sum() - sleeve_share[t] * sleeve_mult)
            r[t] += idle * bil[t] - COST * abs(idle - idle_prev)
            idle_prev = idle
        w_prev = held
        k = cw * scale[t]
        if k_held is None or ON[t] != on_held or abs(k - k_held) >= BAND:
            k_held, on_held = k, ON[t]
        w_dec = np.array([k_held * ON[t], k_held * (1 - ON[t])])
    return pd.Series(r, index=idx)


checks["menu loop = the live bot (TODAY)"] = float((run_w(0.70, 1.0, False) - LIVE).abs().max()) < 1e-12
checks["never more than 100% of the money"] = float((sleeve_share * 1.0).max()) <= 0.30 + 1e-9
ROWS = {"TODAY": (0.70, 1.0, False), "TODAY+T": (0.70, 1.0, True), "85%+T": (0.85, 0.5, True), "100%+T": (1.00, 0.0, True)}
A = {k: run_w(*v) for k, v in ROWS.items()}
A["SPY held"] = pd.Series(np.nan_to_num(oo_all["SPY"].to_numpy()), index=idx)
A["QQQ held"] = pd.Series(np.nan_to_num(oo_all[ENG].to_numpy()), index=idx)


def up_months(r):
    m = (1 + r).groupby([r.index.year, r.index.month]).prod() - 1
    return float((m > 0).mean())


OK = all(checks.values())
out("self-checks: " + str({k: ("PASS" if v else "FAIL") for k, v in checks.items()}))
out(f"prices from {idx[0].date()} to {idx[-1].date()} | BIL (T-bill fund) from "
    f"{(oo_all['BIL'].first_valid_index().date() if 'BIL' in oo_all.columns else 'n/a')}")
out("")
hdr = f"{'row':10s} " + " | ".join(f"{k:>20s}" for k in WINS) + " | up months | money in for 10% limit"
out(hdr)
for k, r in A.items():
    cells, worst = [], 0.0
    for w in WINS.values():
        st_ = stats(win(r, w))
        cells.append(f"{st_['cagr']:+6.1%}/yr {st_['mdd']:6.1%}")
        worst = min(worst, st_["mdd"])
    share = min(1.0, np.floor(LIMIT / abs(worst) * 20) / 20) if worst < 0 else 1.0
    out(f"{k:10s} " + " | ".join(f"{c:>20s}" for c in cells)
        + f" | {up_months(win(r, WINS['2006-now'])):9.0%} | " + ("-" if "held" in k else f"{share:.0%}"))
out("  (yearly return, then worst drop, in each period; '2006-11' was never used to pick any rule)")
out("  money in for 10% limit: the share of the money that keeps the row's worst drop in ANY period within 10%")
if not OK:
    out("NOT TRUSTED: a self-check failed. Don't act on these numbers.")
out("NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v21 size menu vs the S&P 500 (2006-now), run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data {idx[0].date()} to {idx[-1].date()}.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
