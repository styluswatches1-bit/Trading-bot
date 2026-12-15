# Backtest v16 - THE LIVE STOCK BOT vs A COIN FLIP ON YEARS IT HAS NEVER SEEN (2006-2011), Dec 15, 2026
# Runs on GitHub (Actions -> rules-backtest-v16). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v16_unseen_years.py
#
# Why: v14 and v15 (Dec 15) found the live bot beats ~91% of random-timing copies in 2012-22 (the years its rules were
# picked on) but only ~36% in 2023-24, and none of 5 pre-set fixes did better. More fixes on the same 2012-24 prices
# would mostly find flukes. But every stock test so far loaded prices from 2011 (v9's START, a year of warm-up), so
# 2006-2011 has NEVER been used to pick, tune or judge anything. This tests the bot exactly as it runs (rules/approved.
# json, v13's sizing at the buy), unchanged, on those years. Written on 2026-12-15 after v14/v15, before any result.
#
# How: v9 and v10 run twice, as usual and with prices from Dec 2004 (only v9's START line changes, in a temp copy).
#   Self-check: from 2014 on, the early-start bot must match the usual bot exactly (same data, same rules).
#   Coin flip, Sharpe score and percentile exactly as v14 (1000 copies; the core's real stretches shuffled over the
#   whole 2004-now history; sleeve trades moved to random days).
# PASS MARKS (fixed before the run):
#   P1 beats a coin flip on never-seen years: the live bot beats >= 90% of copies over 2006-2011.
#   P2 not just the crash: the live bot beats >= 75% of copies over 2006-07 + 2010-11 (2008-09 left out).
# What we expect, said in advance: 200-day trend rules are known to have sidestepped much of 2008, so P1 will likely
#   pass and mostly shows crash protection. P2 is the informative one: does the timing help in normal years?
# Also shown (no pass mark): the core alone and the sleeves alone, each vs its own coin flip; SPY and QQQ held.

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
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v16_results.md"))
PASS_TUNE, PASS_CHECK = 0.90, 0.75
EARLY_START = "2004-12-01"                            # GLD started trading on 2004-11-18
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v16: the live stock bot vs a coin flip on NEVER-SEEN years (2006-2011)"
    + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)
print("running v10 (and v9 inside it) twice, quietly: as usual (prices from 2011) and from Dec 2004...", flush=True)
V9_SRC = (ROOT / "research" / "backtest_v9_rules_first.py").read_text()
V10_SRC = (ROOT / "research" / "backtest_v10_drawdown.py").read_text()
V9_LINE, V10_LINE = 'START = "2011-01-01"', 'V9 = ROOT / "research" / "backtest_v9_rules_first.py"'
assert V9_SRC.count(V9_LINE) == 1 and V10_SRC.count(V10_LINE) == 1, "v9/v10 changed: update v16"
TMP9, TMP10 = ROOT / "research" / "_tmp_v16_v9.py", ROOT / "research" / "_tmp_v16_v10.py"
try:                                                   # same scripts, only the first price date changed
    TMP9.write_text(V9_SRC.replace(V9_LINE, f'START = "{EARLY_START}"'))
    TMP10.write_text(V10_SRC.replace(V10_LINE, f'V9 = ROOT / "research" / "{TMP9.name}"'))
    with contextlib.redirect_stdout(io.StringIO()):
        T0 = runpy.run_path(str(ROOT / "research" / "backtest_v10_drawdown.py"), run_name="v10")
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
rng = np.random.default_rng(16)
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


def account(sleeve_arr, on=ON):
    keep = g["sleeve_r"]
    g["sleeve_r"] = np.asarray(sleeve_arr, dtype=float)
    try:
        return run(on, scale=scale_for(on), band=BAND)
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


def rand_sleeves():
    """Every real sleeve trade, same ticker/size/length, moved to random non-overlapping days (buy and sell at opens)."""
    r = np.zeros(n)
    by_t = {}
    for t, w, ln in sleeve_trades:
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


def rand_core():
    on_l, off_l, a, b = rng.permutation(ON_LENS), rng.permutation(OFF_LENS), 0, 0
    state = bool(rng.random() < ON.mean()) if len(OFF_LENS) and len(ON_LENS) else bool(len(ON_LENS))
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

# ---------------- never-seen years ----------------
DIAG = []
if not SYNTHETIC:
    # Same bot? The first run (2026-12-15 17:47 UTC) failed the old check "account identical to 1e-9 from 2014 on",
    # so it now says WHERE the two runs differ. The core switch itself has no memory, but the 10% resize band keeps
    # its size until the next core switch, and open sleeve trades carry over, so a start-up difference can last until
    # those reset. The check: same prices (within 1e-6), same core on/off every day from 2012-07, and the same account
    # (within 1e-6 a day) once the first core switch after 2013 has reset the band. Pass marks P1/P2 are unchanged.
    used = sorted({ENG, SAFE, "SPY"} | {s_["ticker"] for s_ in ap["sleeves"]})
    c0, c1 = T0["C"][used], T["C"][used]
    cd = c0.index.intersection(c1.index)
    cd = cd[cd >= pd.Timestamp("2011-01-03")]
    rel = float(((c1.reindex(cd) / c0.reindex(cd)) - 1).abs().max().max())
    on0 = pd.Series(np.asarray(T0["ON"], dtype=float), index=T0["idx"])
    on1 = pd.Series(ON, index=idx)
    od = on0.index.intersection(on1.index)
    od = od[od >= pd.Timestamp("2012-07-01")]
    on_diff = int((on0.reindex(od) != on1.reindex(od)).sum())
    flips = od[np.r_[False, np.diff(on1.reindex(od).to_numpy()) != 0]]
    reset = next((d for d in flips if d >= pd.Timestamp("2013-01-01")), od[-1])
    rb0, rb1 = T0["RB"], T["RB"]
    rd = rb0.index.intersection(rb1.index)
    gaps = (rb0.reindex(rd) - rb1.reindex(rd)).abs()
    after = gaps[gaps.index > reset]
    bad = gaps[gaps > 1e-6]
    DIAG.append(f"same-bot diagnostics: biggest price gap {rel:.1e} (relative, Yahoo rounding) on {used}; core on/off differs on "
                f"{on_diff} days from 2012-07; first core switch after 2013 {reset.date()}; account gap > 1e-6 on "
                f"{len(bad)} days" + (f" ({bad.index[0].date()} to {bad.index[-1].date()})" if len(bad) else "")
                + f"; biggest gap after the switch {float(after.max()) if len(after) else 0.0:.1e}")
    # Second run (17:53 UTC): core switches identical, account within 6.6e-07 a day after the 2015-08-21 reset, but
    # prices differed by up to 2.4e-04: Yahoo rounds adjusted prices a little differently per download. That changed
    # no decision, so the price tolerance is 0.1% (the decisions and the account are what must match).
    checks["same prices as the usual run (within 0.1%)"] = rel < 1e-3
    checks["same core switches from 2012-07"] = on_diff == 0
    checks["same account once the band resets"] = len(after) > 0 and float(after.max()) < 1e-6
checks["prices reach back before 2006"] = idx[0] < pd.Timestamp("2005-06-30")
WINS = {"2006-11": ("2006-01-01", "2011-12-31"), "2006-07": ("2006-01-01", "2007-12-31"),
        "2008-09 crash": ("2008-01-01", "2009-12-31"), "2010-11": ("2010-01-01", "2011-12-31"),
        "2012-22*": TUNE, "2023-24*": CHECK}
NOCRASH = "2006-11 w/o 2008-09"


def sharpe(r):
    r = np.asarray(r, dtype=float)
    sd = r.std(ddof=1) if len(r) > 1 else 0.0
    return float(r.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0


def pieces(acct):
    s = pd.Series(np.asarray(acct, dtype=float), index=idx)
    p = {k: win(s, w) for k, w in WINS.items()}
    p[NOCRASH] = pd.concat([p["2006-07"], p["2010-11"]])
    return p


def coin_flip(acct, rand_fn, n_rand=N_RAND):
    real = {k: sharpe(v) for k, v in pieces(acct).items()}
    sims = {k: [] for k in real}
    for _ in range(n_rand):
        for k, v in pieces(rand_fn()).items():
            sims[k].append(sharpe(v))
    return {"real": real, "pct": {k: float(np.mean(np.array(sims[k]) < real[k])) for k in real},
            "med": {k: float(np.median(sims[k])) for k in real}, "st": {k: stats(v) for k, v in pieces(acct).items()}}


ACCTS = {
    "live bot": (LIVE, lambda: account(rand_sleeves(), rand_core())),
    "core alone": (account(np.zeros(n)), lambda: account(np.zeros(n), rand_core())),
    "sleeves alone": (live_sl, rand_sleeves),
}
res = {}
for name, (acct, fn) in ACCTS.items():
    print(f"{name}: {N_RAND} coin-flip copies...", flush=True)
    res[name] = coin_flip(acct, fn)
oo = (O.shift(-1) / O - 1).reindex(idx).fillna(0.0)
HOLD = {t: pieces(oo[t].to_numpy()) for t in ("SPY", ENG)}

# ---------------- report ----------------
OK = all(checks.values())
ORDER = ["2006-11", "2006-07", "2008-09 crash", "2010-11", NOCRASH, "2012-22*", "2023-24*"]
out("self-checks: " + str({k: ("PASS" if v else "FAIL") for k, v in checks.items()}))
out(f"prices from {idx[0].date()} | live bot: core {ENG}/{SAFE}, sleeves {[s['id'] for s in ap['sleeves']]} | "
    f"{N_RAND} coin-flip copies per account")
out("never seen: 2006-2011 (every earlier stock test loaded prices from 2011 and judged 2012 on)")
for d_ in DIAG:
    out(d_)
out("")
for name, d in res.items():
    out(f"{name}:")
    for k in ORDER:
        s = d["st"][k]
        out(f"  {k:19s} Sharpe {d['real'][k]:+.2f} vs coin-flip median {d['med'][k]:+.2f} -> beats {d['pct'][k]:.0%} | "
            f"{s['cagr']:+.1%}/yr, worst drop {s['mdd']:.1%}")
for t, p in HOLD.items():
    out(f"{t} held: " + " | ".join(f"{k} {stats(p[k])['cagr']:+.1%}/yr, drop {stats(p[k])['mdd']:.1%}"
                                  for k in ("2006-11", "2008-09 crash", NOCRASH)))
out("  * 2012-22 and 2023-24 were used before (v9-v15): shown only to compare")
out("")
Lv = res["live bot"]["pct"]
p1, p2 = Lv["2006-11"] >= 0.90, Lv[NOCRASH] >= 0.75
out(f"P1 beats a coin flip on never-seen years (>= 90% over 2006-11): {Lv['2006-11']:.0%} {'PASS' if p1 else 'FAIL'}")
out(f"P2 not just the crash (>= 75% over 2006-07 + 2010-11): {Lv[NOCRASH]:.0%} {'PASS' if p2 else 'FAIL'}")
if not OK:
    out("VERDICT: NOT TRUSTED - a self-check failed. Don't act on these numbers.")
elif p1 and p2:
    out("VERDICT: the live bot's timing beat a coin flip on years it never saw, and not only because of 2008.")
elif p1:
    out("VERDICT: on never-seen years the bot beat a coin flip, but its edge came from the 2008-09 crash; in normal "
        "years its timing was no better than random. It is crash insurance, not an everyday edge.")
else:
    out("VERDICT: the live bot did NOT beat a coin flip on never-seen years.")
out("NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v16 live bot vs coin flip on never-seen years (2006-2011), run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data {idx[0].date()} to {idx[-1].date()}.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
