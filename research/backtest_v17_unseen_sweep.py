# Backtest v17 - EVERY IDEA ALREADY FIXED IN ADVANCE, ONCE, ON THE NEVER-SEEN YEARS 2006-2011 (Dec 15, 2026)
# Runs on GitHub (Actions -> rules-backtest-v17). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v17_unseen_sweep.py
#
# Why: Wyatt asked to keep testing until something promising turns up. v14/v15 found no fix that beats the live bot
# on 2012-24, and v16 found the live bot beat a coin flip on the never-seen years 2006-11 only in the 2008-09 crash
# (0% of copies in 2006-07 + 2010-11). 2006-11 is the only clean history left, so it is used ONCE, for EVERY idea that
# was fixed before v16's first result (2026-12-15 17:47 UTC) and that keeps the bot's QQQ/GLD core assets or its
# sleeve slots. No idea is picked by hand, and nothing is re-tuned. Written 2026-12-15, before any v17 result.
#   CORE IDEAS (judged as the whole account: idea core + live sleeves, vs a coin flip that shuffles THAT core's own
#   QQQ/gold stretches and moves the sleeve trades to random days):
#     monthly switch  QQQ vs its 200-day checked only at each month's last close (v12 L2 / v12b). Nudged: every 15 and
#                     every 30 trading days (v12b's neighbors).
#     100-day core    QQQ vs its 100-day average (v10). Nudged: 150-day; 100-day exponential average (v10's).
#     account brake   core halved once the account is 5% below its peak, back within 2% (v10 "both", with the live
#                     volatility control). Nudged: brake at 4% and 6% (v10's).
#     half size off   the live sleeves at full size on volatile days too (v13 OFF). Nothing to nudge.
#   SLEEVE IDEAS (judged as the sleeve alone, 30% budget, vs its own coin flip):
#     turn of month (v14 B; nudged 3 and 5 days), sector rotation (v14 C; nudged 3- and 12-month gain; XLRE and XLC
#     join once they trade), pre-holiday (v15 D; nudged day before / day after), Halloween (v15 G; nudged from October
#     / to June).
#   Left out, with reasons: core only (v14 A) was already shown in v16 (core alone: 18% / 1%); v11's 7-asset core and
#   v12's L1 need other core assets; GEM and VAA (v12) are published strategies whose authors saw these years.
# PROMISING ON NEVER-SEEN YEARS (strict, because 8 ideas are tried): beats >= 97.5% of its coin flips over 2006-11
#   AND >= 90% over 2006-07 + 2010-11 (no crash) AND every nudged setting beats >= 90% over 2006-11.
#   The script measures how often a no-edge copy passes the first two (each copy scored against the others) and prints
#   the chance that at least one of the 8 ideas passes by luck alone.
# PROMISING means "worth a paper side-by-side", Wyatt's call. rules/approved.json changes only when Wyatt asks.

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
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v17_results.md"))
PASS_TUNE, PASS_CHECK = 0.90, 0.75
EARLY_START = "2004-12-01"                            # GLD started trading on 2004-11-18
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v17: every idea fixed in advance, once, on NEVER-SEEN years (2006-2011)"
    + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)
print("running v10 (and v9 inside it) quietly with prices from Dec 2004 (v16 proved it is the same bot)...", flush=True)
V9_SRC = (ROOT / "research" / "backtest_v9_rules_first.py").read_text()
V10_SRC = (ROOT / "research" / "backtest_v10_drawdown.py").read_text()
V9_LINE, V10_LINE = 'START = "2011-01-01"', 'V9 = ROOT / "research" / "backtest_v9_rules_first.py"'
assert V9_SRC.count(V9_LINE) == 1 and V10_SRC.count(V10_LINE) == 1, "v9/v10 changed: update v16"
TMP9, TMP10 = ROOT / "research" / "_tmp_v17_v9.py", ROOT / "research" / "_tmp_v17_v10.py"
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
rng = np.random.default_rng(17)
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

# ---------------- the 8 ideas ----------------
WINS = {"2006-11": ("2006-01-01", "2011-12-31"), "2006-07": ("2006-01-01", "2007-12-31"),
        "2008-09 crash": ("2008-01-01", "2009-12-31"), "2010-11": ("2010-01-01", "2011-12-31")}
NOCRASH = "2006-11 w/o 2008-09"
MAIN_BAR, NOCRASH_BAR, NUDGE_BAR = 0.975, 0.90, 0.90
BUDGET = 0.30
SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"]

# core ideas
mon = pd.Series(idx.month, index=idx)
is_me = (mon != mon.shift(-1)).to_numpy().copy()
is_me[-1] = False


def sampled(every):
    """v12b: the live core's on/off, but only re-read at month ends (or every N trading days), held in between."""
    pts = is_me.copy() if every == "month" else np.zeros(n, dtype=bool)
    if every != "month":
        pts[::every] = True
    return pd.Series(ON).where(pts).ffill().fillna(0.0).to_numpy()


core_on = T["core_on"]
full_sl, full_trades = np.zeros(n), []
for s in ap["sleeves"]:
    t, W = s["ticker"], s.get("weight", 0.1)
    tr, held = G["simulate_sleeve"](O[t], H[t], L[t], C[t], s["kind"], s["params"])
    full_sl += W * G["sleeve_daily_returns"](O[t], C[t], held, tr).reindex(idx).fillna(0.0).to_numpy()
    full_trades += [(t, W, idx.get_loc(x["exit"]) - idx.get_loc(x["entry"])) for x in tr]
checks["full-size sleeves have the live trades"] = len(full_trades) == len(sleeve_trades)


def core_idea(on, brake=None, sl=None, trades=None):
    sl = live_sl if sl is None else sl
    return (account(sl, on, brake), lambda: account(rand_sleeves(trades), rand_core(on), brake))


# sleeve ideas (sleeve alone)
spy_o = O["SPY"].reindex(idx).to_numpy()
spy_oo = np.nan_to_num(np.append(spy_o[1:] / spy_o[:-1] - 1, 0.0))
m_codes = pd.factorize(idx.to_period("M"))[0]
m_start = np.flatnonzero(np.r_[True, m_codes[1:] != m_codes[:-1]])


def tom(starts, days):
    r = np.zeros(n)
    for s0 in starts:
        e = min(s0 + days, n - 1)
        if e <= s0:
            continue
        r[s0:e] += BUDGET * spy_oo[s0:e]
        r[s0] -= BUDGET * COST
        r[e - 1] -= BUDGET * COST
    return r


def tom_idea(days):
    bounds = list(m_start) + [n]
    return (tom([s0 - 1 for s0 in m_start[1:]], days),
            lambda: tom([int(rng.integers(a, b - days)) for a, b in zip(bounds[:-1], bounds[1:]) if b - a > days], days))


SECT = [t for t in SECTORS if t in C.columns]
Cs = C[SECT].reindex(idx)
DEC = [int(s0 - 1) for s0 in m_start[1:]]


def sector_picks(c, lb):
    mom_ = c / c.shift(lb) - 1
    above = c > c.rolling(200, min_periods=200).mean()
    ok_ = mom_.notna() & c.rolling(200, min_periods=200).mean().notna()
    res_ = {}
    for d in DEC:
        if d >= len(c):
            continue
        valid = [t for t in SECT if ok_[t].iloc[d]]
        top = sorted(valid, key=lambda t: -mom_[t].iloc[d])[:3]
        res_[d] = ([t for t in top if above[t].iloc[d]], valid)
    return res_


def sector_returns(held_by_month):
    Wt = pd.DataFrame(np.nan, index=idx, columns=SECT)
    for d, held in held_by_month.items():
        Wt.iloc[d] = 0.0
        for t in held:
            Wt.iloc[d, Wt.columns.get_loc(t)] = BUDGET / 3
    return G["run_weights"](Wt.ffill().fillna(0.0), O).reindex(idx).fillna(0.0).to_numpy()


PICKS = {lb: sector_picks(Cs, lb) for lb in (63, 126, 252)}
lk = True
for d in rng.choice([x for x in DEC if x > 300], size=12, replace=False):
    lk &= sector_picks(Cs.iloc[: d + 1], 126)[d][0] == PICKS[126][d][0]
checks["sector rotation uses no future prices"] = bool(lk)


def sector_idea(lb):
    return (sector_returns({d: v[0] for d, v in PICKS[lb].items()}),
            lambda: sector_returns({d: list(rng.choice(v[1], size=len(v[0]), replace=False)) if v[0] else []
                                    for d, v in PICKS[lb].items()}))


def from_mask(h):
    h = np.asarray(h, dtype=float)
    return BUDGET * h * spy_oo - BUDGET * COST * np.abs(np.diff(np.r_[0.0, h]))


def mask_idea(h, lo, hi):
    return (from_mask(h), lambda: from_mask(np.roll(h, int(rng.integers(lo, hi + 1)))))


SURPRISE = {pd.Timestamp("2012-10-31")}                 # first open after Hurricane Sandy's unplanned closure
pre = np.zeros(n)
for t in range(n - 1):
    if np.busday_count((idx[t] + pd.Timedelta(days=1)).date(), idx[t + 1].date()) > 0 and idx[t + 1] not in SURPRISE:
        pre[t] = 1.0
months = idx.month.to_numpy()
m_new = np.r_[True, months[1:] != months[:-1]]


def season(start_m, end_m):
    h, on_ = np.zeros(n), False
    for t in range(n):
        if m_new[t] and months[t] == start_m:
            on_ = True
        if m_new[t] and months[t] == end_m:
            on_ = False
        h[t] = 1.0 if on_ else 0.0
    return h


IDEAS = {   # name: (main, {nudged name: setting})
    "monthly switch": (core_idea(sampled("month")),
                       {"every 15 days": core_idea(sampled(15)), "every 30 days": core_idea(sampled(30))}),
    "100-day core": (core_idea(core_on(100)),
                     {"150-day": core_idea(core_on(150)), "100-day exponential": core_idea(core_on(100, "ema"))}),
    "account brake": (core_idea(ON, brake=(0.05, 0.02)),
                      {"brake at 4%": core_idea(ON, brake=(0.04, 0.02)), "brake at 6%": core_idea(ON, brake=(0.06, 0.02))}),
    "half size off": (core_idea(ON, sl=full_sl, trades=full_trades), {}),
    "turn of month (sleeve)": (tom_idea(4), {"3 days": tom_idea(3), "5 days": tom_idea(5)}),
    "sector rotation (sleeve)": (sector_idea(126), {"3-month gain": sector_idea(63), "12-month gain": sector_idea(252)}),
    "pre-holiday (sleeve)": (mask_idea(pre, 5, 247),
                             {"day before too": mask_idea(np.maximum(pre, np.r_[pre[1:], 0.0]), 5, 247),
                              "day after too": mask_idea(np.maximum(pre, np.r_[0.0, pre[:-1]]), 5, 247)}),
    "Halloween (sleeve)": (mask_idea(season(11, 5), 21, 231),
                           {"from October": mask_idea(season(10, 5), 21, 231), "to June": mask_idea(season(11, 6), 21, 231)}),
}


# ---------------- coin-flip scoring ----------------
def sharpe(r):
    r = np.asarray(r, dtype=float)
    sd = r.std(ddof=1) if len(r) > 1 else 0.0
    return float(r.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0


def pieces(acct):
    s_ = pd.Series(np.asarray(acct, dtype=float), index=idx)
    p = {k: win(s_, w) for k, w in WINS.items()}
    p[NOCRASH] = pd.concat([p["2006-07"], p["2010-11"]])
    return p


def coin_flip(acct, rand_fn, n_rand=N_RAND):
    real = {k: sharpe(v) for k, v in pieces(acct).items()}
    sims = {k: [] for k in real}
    for _ in range(n_rand):
        for k, v in pieces(rand_fn()).items():
            sims[k].append(sharpe(v))
    sims = {k: np.array(v) for k, v in sims.items()}
    return {"real": real, "pct": {k: float(np.mean(sims[k] < real[k])) for k in real},
            "med": {k: float(np.median(sims[k])) for k in real}, "sims": sims,
            "st": {k: stats(v) for k, v in pieces(acct).items()}}


def luck_rate(d):
    """Share of no-edge copies that would pass the first two bars if scored like the real idea (vs the other copies)."""
    a, b = d["sims"]["2006-11"], d["sims"][NOCRASH]
    m = len(a)
    pa = (np.argsort(np.argsort(a)) / max(m - 1, 1))
    pb = (np.argsort(np.argsort(b)) / max(m - 1, 1))
    return float(np.mean((pa >= MAIN_BAR) & (pb >= NOCRASH_BAR)))


print(f"live bot (reference): {N_RAND} coin-flip copies...", flush=True)
REF = coin_flip(LIVE, lambda: account(rand_sleeves(), rand_core()))
res, nres = {}, {}
for name, ((acct, fn), nudges) in IDEAS.items():
    print(f"{name}: {N_RAND} coin-flip copies...", flush=True)
    res[name] = coin_flip(acct, fn)
    for k, (a_, f_) in nudges.items():
        nres[(name, k)] = coin_flip(a_, f_, max(N_RAND // 2, 20))

# ---------------- report ----------------
OK = all(checks.values())
ORDER = ["2006-11", NOCRASH, "2008-09 crash"]
out("self-checks: " + str({k: ("PASS" if v else "FAIL") for k, v in checks.items()}))
out(f"prices from {idx[0].date()} | never seen: 2006-2011 | {N_RAND} coin-flip copies per idea ({max(N_RAND // 2, 20)} per nudge)")
out(f"PROMISING bar: >= {MAIN_BAR:.1%} over 2006-11, >= {NOCRASH_BAR:.0%} without 2008-09, nudged >= {NUDGE_BAR:.0%} over 2006-11")
out("")


def line(name, d):
    s_ = d["st"]["2006-11"]
    return (f"{name:26s} " + " | ".join(f"{k} beats {d['pct'][k]:.0%}" for k in ORDER)
            + f" | 2006-11 {s_['cagr']:+.1%}/yr, worst drop {s_['mdd']:.1%}")


out(line("live bot (reference)", REF))
promising, rates = {}, []
for name, d in res.items():
    out(line(name, d))
    nd = [(k, v) for (nm, k), v in nres.items() if nm == name]
    for k, v in nd:
        out(f"    nudged {k}: 2006-11 beats {v['pct']['2006-11']:.0%}, without the crash {v['pct'][NOCRASH]:.0%}")
    r1, r2 = d["pct"]["2006-11"] >= MAIN_BAR, d["pct"][NOCRASH] >= NOCRASH_BAR
    r3 = all(v["pct"]["2006-11"] >= NUDGE_BAR for _, v in nd)
    rates.append(luck_rate(d))
    out(f"    -> 2006-11 {'PASS' if r1 else 'FAIL'} | without the crash {'PASS' if r2 else 'FAIL'} | "
        f"nudged {'PASS' if r3 else 'FAIL'}" + ("" if nd else " (none)"))
    if r1 and r2 and r3:
        promising[name] = d["pct"]["2006-11"]
fam = 1 - float(np.prod([1 - x for x in rates]))
out("")
out(f"LUCK: a no-edge copy passes the first two bars {np.mean(rates):.1%} of the time on average; chance that at least "
    f"one of the {len(rates)} ideas passes by luck alone: {fam:.0%}.")
if not OK:
    out("VERDICT: NOT TRUSTED - a self-check failed. Don't act on these numbers.")
else:
    out("PROMISING ON NEVER-SEEN YEARS: " + (", ".join(sorted(promising, key=promising.get, reverse=True))
                                             + " -> worth a paper side-by-side (Wyatt decides)" if promising
                                             else "none of the 8 ideas. The clean history is used up; the next "
                                                  "evidence is the paper trial."))
out("NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v17 every pre-set idea on never-seen years (2006-2011), run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data {idx[0].date()} to {idx[-1].date()}.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
