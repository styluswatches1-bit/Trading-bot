# Backtest v15 - COIN-FLIP TEST, BATCH 2: two calendar fixes (Dec 15, 2026)
# Runs on GitHub (Actions -> rules-backtest-v15). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v15_calendar_fixes.py
#
# Wyatt: "keep backtesting until we find a promising result". Batch 1 is v14 (core only, turn of the month, sector
# rotation). This batch was written and pushed on 2026-12-15 WHILE v14 was still running on GitHub, before any v14
# real-data result was seen (the commit time shows it), so nothing here was chosen from v14's numbers. Same coin flip,
# same pass mark, same four PROMISING rules as v14 (read v14's header), applied to two more fixes. Each replaces the
# three live sleeves with the same 30% budget in SPY; the core is unchanged. Both calendars are known in advance.
#   D  pre-holiday (Ariel 1990; Lakonishok & Smidt 1988): 30% SPY from the open of each trading day right before a
#      market holiday to the next open (about 9 days a year). Hurricane Sandy's surprise closure (Oct 29-30, 2012) is
#      left out: nobody knew it in advance. Nudged: also hold the day before; also hold the day after.
#   G  Halloween / "sell in May" (Bouman & Jacobsen 2002; every year tested here is after publication): 30% SPY from
#      the first open of November to the first open of May, cash the rest of the year. Nudged: from October; to June.
#   COIN FLIP for D and G: the same hold days shifted together by a random number of trading days (D: 5-247, at least
#   a week away; G: 21-231, at least a month away), wrapping around, so the count, spacing and exposure are identical.
# LUCK: with v14's 3 fixes this makes 5 tries on the same 2012-24 prices; a no-edge fix clears the coin-flip mark
#   ~2.5% of the time, so ~12% that at least one of the 5 clears it by luck. Rule (4) (nudged settings) cuts that.
#   This is the last batch on this history: after it, the next evidence is the paper trial (Mar 8, 2027 check).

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
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v15_results.md"))
PASS_TUNE, PASS_CHECK = 0.90, 0.75
BUDGET = 0.30                                         # the three sleeves' share, reused by every fix
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v15: coin-flip test, batch 2 (calendar fixes)"
    + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)
print("running v10 (and v9 inside it) quietly...", flush=True)
with contextlib.redirect_stdout(io.StringIO()):
    T = runpy.run_path(str(ROOT / "research" / "backtest_v10_drawdown.py"), run_name="v10")
G, ap, idx = T["G"], T["ap"], T["idx"]
stats, win, run = T["stats"], T["win"], T["run"]
TUNE, CHECK, LOCKED, BAND, COST = T["TUNE"], T["CHECK"], T["LOCKED"], T["BAND"], T["COST"]
O, H, L, C = T["O"], T["H"], T["L"], T["C"]
ENG, SAFE = T["ENG"], T["SAFE"]
ON = np.asarray(T["ON"], dtype=float)
n = len(idx)
rng = np.random.default_rng(15)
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

# ---------------- the two calendar fixes ----------------
spy_o = O["SPY"].reindex(idx).to_numpy()
spy_oo = np.nan_to_num(np.append(spy_o[1:] / spy_o[:-1] - 1, 0.0))


def from_mask(h):
    """BUDGET in SPY on the days where h is 1 (open to next open), paying the cost on every buy and sell."""
    h = np.asarray(h, dtype=float)
    return BUDGET * h * spy_oo - BUDGET * COST * np.abs(np.diff(np.r_[0.0, h]))


def shifted(h, lo, hi):
    return np.roll(h, int(rng.integers(lo, hi + 1)))


SURPRISE = {pd.Timestamp("2012-10-31")}                 # first open after Hurricane Sandy's unplanned closure
pre = np.zeros(n)
for t in range(n - 1):
    gap = np.busday_count((idx[t] + pd.Timedelta(days=1)).date(), idx[t + 1].date())
    if gap > 0 and idx[t + 1] not in SURPRISE:
        pre[t] = 1.0
D_MASKS = {"real": pre, "day before too": np.maximum(pre, np.r_[pre[1:], 0.0]),
           "day after too": np.maximum(pre, np.r_[0.0, pre[:-1]])}

months = idx.month.to_numpy()
m_new = np.r_[True, months[1:] != months[:-1]]


def season(start_m, end_m):
    """1 from the first open of month start_m to (not including) the first open of month end_m."""
    h, on = np.zeros(n), False
    for t in range(n):
        if m_new[t] and months[t] == start_m:
            on = True
        if m_new[t] and months[t] == end_m:
            on = False
        h[t] = 1.0 if on else 0.0
    return h


G_MASKS = {"real": season(11, 5), "from October": season(10, 5), "to June": season(11, 6)}

yrs = n / 252
if not SYNTHETIC:
    checks["pre-holiday: 8-10 days a year"] = 8 <= pre.sum() / yrs <= 10.5
checks["Halloween: about half the year in SPY"] = 0.45 <= G_MASKS["real"].mean() <= 0.55
checks["coin flip keeps exposure"] = abs(shifted(G_MASKS["real"], 21, 231).sum() - G_MASKS["real"].sum()) < 1e-9

# ---------------- coin-flip scoring (same as v14) ----------------
WINS = {"2012-22": TUNE, "2023-24": CHECK, "2025-now*": LOCKED}


def sharpe(r):
    r = np.asarray(r, dtype=float)
    sd = r.std(ddof=1)
    return float(r.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0


def scores(acct):
    s = pd.Series(np.asarray(acct, dtype=float), index=idx)
    return {k: sharpe(win(s, w)) for k, w in WINS.items()}


def coin_flip(acct, rand_fn, n_rand=N_RAND):
    real = scores(acct)
    sims = {k: [] for k in WINS}
    for _ in range(n_rand):
        sc = scores(rand_fn())
        for k in WINS:
            sims[k].append(sc[k])
    st = {k: stats(win(pd.Series(np.asarray(acct, dtype=float), index=idx), w)) for k, w in WINS.items()}
    pct = {k: float(np.mean(np.array(sims[k]) < real[k])) for k in WINS}
    return {"real": real, "pct": pct, "med": {k: float(np.median(sims[k])) for k in WINS}, "st": st,
            "pass": pct["2012-22"] >= PASS_TUNE and pct["2023-24"] >= PASS_CHECK}


def fix(mask, lo, hi):
    return (account(from_mask(mask)), lambda: account(from_mask(shifted(mask, lo, hi)), rand_core()))


MAIN = {
    "live bot": (LIVE, lambda: account(rand_sleeves(), rand_core())),
    "D pre-holiday": fix(D_MASKS["real"], 5, 247),
    "G Halloween": fix(G_MASKS["real"], 21, 231),
}
NUDGED = {"D pre-holiday": {k: fix(m, 5, 247) for k, m in D_MASKS.items() if k != "real"},
          "G Halloween": {k: fix(m, 21, 231) for k, m in G_MASKS.items() if k != "real"}}
res, nres = {}, {}
for name, (acct, fn) in MAIN.items():
    print(f"{name}: {N_RAND} coin-flip copies...", flush=True)
    res[name] = coin_flip(acct, fn)
for name, d in NUDGED.items():
    for k, (acct, fn) in d.items():
        print(f"{name} nudged ({k}): {N_RAND // 2} coin-flip copies...", flush=True)
        nres[(name, k)] = coin_flip(acct, fn, max(N_RAND // 2, 20))

# ---------------- report ----------------
OK = all(checks.values())
out("self-checks: " + str({k: ("PASS" if v else "FAIL") for k, v in checks.items()}))
out(f"live bot: core {ENG}/{SAFE}, sleeves {[s['id'] for s in ap['sleeves']]} | {N_RAND} coin-flip copies per account | "
    f"pre-holiday days {int(pre.sum())} ({pre.sum() / yrs:.1f} a year)")
out(f"pass mark: beat >= {PASS_TUNE:.0%} of coin-flip copies in 2012-22 and >= {PASS_CHECK:.0%} in 2023-24 (Sharpe)")
out("")
for name, d in res.items():
    out(f"{name}:  coin-flip mark {'PASS' if d['pass'] else 'FAIL'}")
    for k in WINS:
        s = d["st"][k]
        out(f"  {k:9s} Sharpe {d['real'][k]:+.2f} vs coin-flip median {d['med'][k]:+.2f} -> beats {d['pct'][k]:.0%} | "
            f"{s['cagr']:+.1%}/yr, worst drop {s['mdd']:.1%}, r/d {s['rdd']:.2f}")
for (name, k), d in nres.items():
    out(f"  nudged {name} ({k}): 2012-22 beats {d['pct']['2012-22']:.0%} | 2023-24 beats {d['pct']['2023-24']:.0%}")
out("  * 2025-now was already seen in v9/v10: shown for interest, not part of the pass mark")
out("  (the live bot's coin flip uses fresh random draws, so its percentiles can differ a little from v14's)")
out("")
Lv = res["live bot"]
promising = {}
for name in ("D pre-holiday", "G Halloween"):
    d = res[name]
    r1 = d["pass"]
    r2 = all(d["pct"][k] >= Lv["pct"][k] for k in ("2012-22", "2023-24"))
    r3 = all(d["st"][k]["rdd"] >= Lv["st"][k]["rdd"] for k in ("2012-22", "2023-24"))
    r4 = all(v["pct"]["2012-22"] >= PASS_TUNE for (nm, _), v in nres.items() if nm == name)
    out(f"fix {name}: (1) coin-flip mark {'PASS' if r1 else 'FAIL'} | (2) ranks >= live bot {'PASS' if r2 else 'FAIL'} | "
        f"(3) r/d >= live bot {'PASS' if r3 else 'FAIL'} | (4) nudged settings {'PASS' if r4 else 'FAIL'}")
    if r1 and r2 and r3 and r4:
        promising[name] = d["pct"]["2012-22"]
if not OK:
    out("VERDICT: NOT TRUSTED - a self-check failed. Don't act on these numbers.")
else:
    out("PROMISING: " + (f"{max(promising, key=promising.get)} -> worth a paper side-by-side (Wyatt decides)"
                         if promising else "neither calendar fix -> see v14 for batch 1"))
out("LUCK: 5 fixes tried across v14 + v15; ~12% that at least one clears the coin-flip mark by luck alone.")
out("NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v15 coin-flip test batch 2 (calendar fixes), run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data to {idx[-1].date()}.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
