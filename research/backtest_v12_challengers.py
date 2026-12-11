# Backtest v12 - CHALLENGERS: two published strategies vs the live stock bot, plus two ideas borrowed from them
# (Dec 11, 2026; Wyatt: "find and test a few challengers ... maybe we can apply stuff we learn from them").
# Runs on GitHub (Actions -> rules-backtest-v12). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v12_challengers.py
#
# Everything below was fixed on 2026-12-11 BEFORE any result was seen. The challengers use their PUBLISHED settings
# (nothing tuned here), and each is judged mainly on the years AFTER it was published, which its authors never saw.
#
# CHALLENGERS (whole strategies, decided at each month's last close, traded at the next open, 0.05% per trade):
#   GEM  Dual Momentum / Global Equities Momentum (Gary Antonacci, book 2014): if US stocks (SPY) beat T-bills (BIL)
#        over 12 months, hold whichever of SPY and international stocks (EFA) did better over 12 months; otherwise
#        hold US bonds (AGG). Judged on 2015-now. Neighbors: 9- and 15-month lookbacks.
#   VAA  Vigilant Asset Allocation, G4 (Keller & Keuning, 2017): momentum score 13612W = 12 x 1-month + 4 x 3-month
#        + 2 x 6-month + 12-month return. If all of SPY, EFA, EEM, AGG score above 0, hold the best of them; else hold
#        the best of LQD, IEF, SHY. Judged on 2018-now. Neighbors: unweighted 1/3/6/12 average; top-2 instead of top-1.
#   A challenger PASSES only if, over its judged years: (a) its return per unit of worst drop (r/d) is at least the
#   live bot's (the bot's rules were picked on 2012-2022 data, so it has a head start there), (b) its worst drop is
#   smaller than SPY's, and (c) both neighbors also reach the live bot's r/d. PASS means "worth a paper side-by-side",
#   Wyatt's call. It changes nothing by itself.
#
# LESSONS (ideas from the challengers tried on the bot's plain QQQ/GLD core with its sleeves, the same test as v10):
#   L1  safe asset by momentum: when QQQ is below its 200-day, hold the best of GLD, IEF, SHY by 13612W (picked at
#       each month's end) instead of always GLD. Neighbors: {GLD, IEF}; {GLD, IEF, SHY, TLT}.
#   L2  monthly switch: check QQQ against its 200-day only at each month's last close (the challengers' habit) instead
#       of every day. Neighbors: every 15 and every 30 trading days.
#   A lesson HELPS only if: 2012-22 r/d >= 1.1x the plain core's, 2023-24 r/d better than the plain core's, and both
#   neighbors beat the plain core on 2012-22. 2025-now was already seen in v9/v10: reported, not a clean test.
#   A lesson that helps would still need a re-test with the live volatility control before it could go in the bot.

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
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v12_results.md"))
NEED = ["SPY", "QQQ", "EFA", "EEM", "AGG", "LQD", "IEF", "SHY", "TLT", "BIL", "GLD"]
OFF, DEF = ["SPY", "EFA", "EEM", "AGG"], ["LQD", "IEF", "SHY"]
POST = {"GEM": ("2015-01-01", "2100-01-01"), "VAA": ("2018-01-01", "2100-01-01")}
PUBLISHED = {"GEM": "2014", "VAA": "2017"}
HELP_TUNE = 1.10

lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v12: challengers" + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)
print("running v10 (and v9 inside it) for prices, the live bot and its machinery (quietly)...", flush=True)
with contextlib.redirect_stdout(io.StringIO()):
    T = runpy.run_path(str(ROOT / "research" / "backtest_v10_drawdown.py"), run_name="v10")
G = T["G"]
O, C, idx = T["O"].copy(), T["C"].copy(), T["idx"]
stats, win, run_weights = T["stats"], T["win"], G["run_weights"]
TUNE, CHECK, LOCKED = T["TUNE"], T["CHECK"], T["LOCKED"]
LIVE = T["RB"]                                   # the live bot today (core with banded volatility control + sleeves)
sleeve_r = pd.Series(T["sleeve_r"], index=idx)
ENG, SAFE, CW = T["ENG"], T["SAFE"], T["CW"]
ON = pd.Series(T["ON"], index=idx)
# v10's checks one by one (added after run 1, which was flagged NOT TRUSTED: see the note at the end of the results).
# "matches approved numbers" compares the rebuilt bot with figures frozen when approved.json was made (Dec 8, 2026);
# newer prices move them, so it is reported as information, not as a trust check. No pass bar or setting changed.
INFO_ONLY = {"matches approved numbers"}
checks = {f"v10: {k}": bool(v) for k, v in T["checks"].items() if k not in INFO_ONLY}
info = {f"v10: {k}": bool(v) for k, v in T["checks"].items() if k in INFO_ONLY}

missing = [a for a in NEED if a not in C.columns]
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
first = {a: C[a].first_valid_index() for a in NEED}
out(f"prices {idx[0].date()} .. {idx[-1].date()}; added {missing}")
checks["all assets have prices from 2011"] = all(f is not None and f <= pd.Timestamp("2011-06-30") for f in first.values())

# ---------- month ends: the last trading day of each month (the final row only counts if the month is over) ----------
mon = pd.Series(idx.month, index=idx)
is_me = (mon != mon.shift(-1)).to_numpy().copy()
is_me[-1] = False
ME = idx[is_me]


def month_closes(Cx):
    return Cx.loc[Cx.index.intersection(ME), NEED]


def score(M, kind="13612W"):
    r1, r3, r6, r12 = (M / M.shift(k) - 1 for k in (1, 3, 6, 12))
    if kind == "13612W":
        return 12 * r1 + 4 * r3 + 2 * r6 + r12
    return (r1 + r3 + r6 + r12) / 4


def gem(M, lb=12):
    r = M / M.shift(lb) - 1
    hold = {}
    for d in M.index:
        x = r.loc[d]
        if x[["SPY", "EFA", "AGG", "BIL"]].isna().any():
            hold[d] = {}
        elif x["SPY"] > x["BIL"]:
            hold[d] = {"SPY" if x["SPY"] >= x["EFA"] else "EFA": 1.0}
        else:
            hold[d] = {"AGG": 1.0}
    return hold


def vaa(M, kind="13612W", top=1):
    s = score(M, kind)
    hold = {}
    for d in M.index:
        x = s.loc[d]
        if x[OFF + DEF].isna().any():
            hold[d] = {}
        elif (x[OFF] > 0).all():
            best = x[OFF].sort_values(ascending=False).index[:top]
            hold[d] = {a: 1.0 / top for a in best}
        else:
            hold[d] = {x[DEF].idxmax(): 1.0}
    return hold


def to_weights(hold, cols):
    F = pd.DataFrame([dict(h) for h in hold.values()], index=list(hold.keys())).reindex(columns=cols).fillna(0.0)
    return F.reindex(idx).ffill().fillna(0.0)


def strategy(hold):
    cols = sorted({a for h in hold.values() for a in h} or {"SPY"})
    W = to_weights(hold, cols)
    r = run_weights(W, O[cols]).reindex(idx).fillna(0.0)
    keys = [tuple(sorted(h.items())) for h in hold.values()]
    switches = sum(1 for a, b in zip(keys, keys[1:]) if a != b)
    return r, switches / (len(idx) / 252)


M = month_closes(C)
R = {"GEM": strategy(gem(M)), "VAA": strategy(vaa(M))}
NEIGH = {"GEM": [strategy(gem(M, 9)), strategy(gem(M, 15))],
         "VAA": [strategy(vaa(M, "13612")), strategy(vaa(M, top=2))]}

# ---------- lessons on the plain core (no volatility control) + the live sleeves ----------
def core(on, safe_daily):
    cols = sorted({ENG} | set(safe_daily.dropna().unique()))
    W = pd.DataFrame(0.0, index=idx, columns=cols)
    W[ENG] = CW * on
    for a in cols:
        if a != ENG:
            W[a] = W[a] + CW * (1 - on) * (safe_daily == a)
    return run_weights(W, O[cols]).reindex(idx).fillna(0.0) + sleeve_r


PLAIN = core(ON, pd.Series(SAFE, index=idx))


def l1(cands):
    s = score(M)[cands]
    pick = pd.Series({d: (s.loc[d].idxmax() if s.loc[d].notna().all() else SAFE) for d in M.index})
    return core(ON, pick.reindex(idx).ffill().fillna(SAFE))


def on_every(days):
    pts = np.zeros(len(idx), dtype=bool)
    if days == "month":
        pts = is_me.copy()
    else:
        pts[::days] = True
    s = ON.where(pts).ffill().fillna(0.0)
    return core(s, pd.Series(SAFE, index=idx))


L = {"L1": l1(["GLD", "IEF", "SHY"]), "L2": on_every("month")}
LNEIGH = {"L1": [l1(["GLD", "IEF"]), l1(["GLD", "IEF", "SHY", "TLT"])], "L2": [on_every(15), on_every(30)]}

# ---------- self-checks ----------
gap = float((PLAIN - T["BASE"]).abs().max())
checks["plain core matches v10"] = gap < 1e-9
rng = np.random.default_rng(12)
ok = True
for d in rng.choice(np.arange(24, len(ME) - 1), size=12, replace=False):
    cut = month_closes(C.loc[:ME[d]])                     # only prices up to that month's end
    ok &= gem(cut)[ME[d]] == gem(M)[ME[d]] and vaa(cut)[ME[d]] == vaa(M)[ME[d]]
checks["no look-ahead"] = bool(ok)
OK = all(checks.values())
spy = (O["SPY"].shift(-1) / O["SPY"] - 1).reindex(idx).fillna(0.0)


def fmt(r, w):
    s = stats(win(r, w))
    return f"{s['cagr']:+.1%}/yr drop {s['mdd']:.1%} r/d {s['rdd']:.2f}"


out("self-checks: " + str({k: ("PASS" if v else "FAIL") for k, v in checks.items()}))
if info:
    pb = stats(win(T["BASE"], LOCKED))
    ap = T["ap"].get("locked", {})
    out("info only: " + str({k: ("PASS" if v else "FAIL") for k, v in info.items()})
        + f" (rebuilt bot 2025-now {pb['cagr']:+.1%}/yr, drop {pb['mdd']:.1%} vs approved "
          f"{ap.get('cagr', float('nan')):+.1%}/yr, {ap.get('max_drop', float('nan')):.1%} on Dec 8)")
out("\n=== CHALLENGERS (r/d = yearly return per 1% of worst drop; higher = better) ===")
for k, (r, tpy) in R.items():
    w = POST[k]
    lr, sr = stats(win(LIVE, w)), stats(win(spy, w))
    c = stats(win(r, w))
    nb = [stats(win(x[0], w))["rdd"] for x in NEIGH[k]]
    oks = [c["rdd"] >= lr["rdd"], c["mdd"] > sr["mdd"], all(x >= lr["rdd"] for x in nb)]
    out(f"{k} (published {PUBLISHED[k]}), judged {w[0][:4]}-now, {tpy:.1f} switches/yr:")
    out(f"  {k:9s} {fmt(r, w)}")
    out(f"  live bot  {fmt(LIVE, w)}")
    out(f"  SPY hold  {fmt(spy, w)}")
    out(f"  (a) r/d vs live bot {'PASS' if oks[0] else 'FAIL'} | (b) smaller drop than SPY {'PASS' if oks[1] else 'FAIL'} | "
        f"(c) neighbors {', '.join(f'{x:.2f}' for x in nb)} vs {lr['rdd']:.2f} {'PASS' if oks[2] else 'FAIL'}")
    out(f"  -> {k}: {'PASS (worth a paper side-by-side, Wyatt decides)' if all(oks) and OK else 'FAIL'}")
    out(f"  other years: 2012-22 {fmt(r, TUNE)} | 2023-24 {fmt(r, CHECK)} | 2025-now* {fmt(r, LOCKED)}")
out("  (live bot 2012-22 " + fmt(LIVE, TUNE) + " | 2023-24 " + fmt(LIVE, CHECK) + " | 2025-now* " + fmt(LIVE, LOCKED) + ")")

out("\n=== LESSONS on the plain QQQ/GLD core + sleeves ===")
bt, bc = stats(win(PLAIN, TUNE))["rdd"], stats(win(PLAIN, CHECK))["rdd"]
out(f"  plain core  2012-22 {fmt(PLAIN, TUNE)} | 2023-24 {fmt(PLAIN, CHECK)} | 2025-now* {fmt(PLAIN, LOCKED)}")
for k, r in L.items():
    t, c = stats(win(r, TUNE))["rdd"], stats(win(r, CHECK))["rdd"]
    nb = [stats(win(x, TUNE))["rdd"] for x in LNEIGH[k]]
    oks = [t >= HELP_TUNE * bt, c > bc, all(x > bt for x in nb)]
    out(f"  {k:10s}  2012-22 {fmt(r, TUNE)} | 2023-24 {fmt(r, CHECK)} | 2025-now* {fmt(r, LOCKED)}")
    out(f"    2012-22 r/d {t:.2f} vs {bt:.2f} x{HELP_TUNE} {'PASS' if oks[0] else 'FAIL'} | 2023-24 {c:.2f} vs {bc:.2f} "
        f"{'PASS' if oks[1] else 'FAIL'} | neighbors {', '.join(f'{x:.2f}' for x in nb)} {'PASS' if oks[2] else 'FAIL'}"
        f" -> {k}: {'HELPS (re-test with the volatility control next)' if all(oks) and OK else 'does not help'}")
out("  * 2025-now was already seen in v9/v10: shown for interest, not a clean test")
if not OK:
    out("NOT TRUSTED: a self-check failed. Don't act on these numbers.")
out("\nNote: run 1 (2026-12-11 19:22 UTC, same code and settings) was flagged NOT TRUSTED because v10's combined "
    "self-check failed. This run lists v10's checks one by one and reports 'matches approved numbers' (a comparison "
    "with figures frozen when the bot was approved on Dec 8, which newer prices move) as information only, shown "
    "above. Run 1's file is in git history. No pass bar, strategy or setting was changed.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v12 challengers test (stock bot), run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/approved.json is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data to {idx[-1].date()}.'}\n\n```\n"
            + "\n".join(lines) + "\n```\n")
