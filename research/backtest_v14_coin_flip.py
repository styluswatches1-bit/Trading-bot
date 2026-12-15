# Backtest v14 - DOES THE STOCK BOT BEAT A COIN FLIP? AND CAN A FIX MAKE IT? (Dec 15, 2026)
# Runs on GitHub (Actions -> rules-backtest-v14). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v14_coin_flip.py
#
# Wyatt asked "does my trading bot beat a coin flip?", then "can we try to make it beat a coin flip for the most
# part", then "keep backtesting until we find a promising result". To keep that honest, everything below (the coin
# flip, the pass mark, the three fixes, their nudged settings and what counts as promising) was fixed on 2026-12-15
# BEFORE any real-data result was seen, and nothing is re-tuned after.
#
# COIN FLIP = a random-timing copy of an account with the SAME exposure and costs:
#   core    the real core's QQQ stretches and GLD stretches, each shuffled into a random order (same days in QQQ, same
#           number of switches), with the same 70% x volatility control and 10% band.
#   sleeves every real sleeve trade is kept (same ticker, size, length, costs) but moved to random non-overlapping
#           days; random trades buy at an open and sell at an open.
#   fixes   turn of the month: each 4-day hold moved to a random start inside its month. Sector rotation: each month
#           the same number of sectors as the real rule held, picked at random.
#   N = 1000 copies per account (BT_N to change). Score = Sharpe of daily account returns in each period;
#   percentile = share of copies the account beats.
#
# PASS MARK ("beats a coin flip for the most part"): beats >= 90% of copies in 2012-22 AND >= 75% in 2023-24 (shorter,
#   so less power). 2025-now was already seen in v9/v10: reported, not part of the mark.
#
# FIXES (each replaces the three live sleeves and uses the same 30% budget; the core is unchanged):
#   A  core only: no sleeves, their 30% in cash (the Dec 12 review found the sleeve ideas split 4 up / 4 down on
#      2025-now, a coin flip). No setting to nudge.
#   B  turn of the month (backlog #3): 30% in SPY from the open of each month's last trading day to the open of the
#      4th trading day of the next month. The calendar is known in advance: no look-ahead. Nudged: 3 and 5 days.
#   C  sector rotation (backlog #2): at each month's last close rank the sector SPDRs (XLK XLF XLV XLE XLI XLY XLP XLU
#      XLB XLRE XLC, each once it has data) by 6-month gain; hold the top 3 at 10% each, each only while above its
#      200-day average (else that 10% is cash), traded at the next open. Nudged: 3-month and 12-month gain.
# PROMISING = all of: (1) the pass mark; (2) ranks at least as high as the live bot vs its own coin flip in 2012-22
#   and 2023-24; (3) return per unit of worst drop (r/d) at least the live bot's in 2012-22 and 2023-24; (4) every
#   nudged setting also beats >= 90% of its coin flips in 2012-22. If more than one is promising, the one with the
#   higher 2012-22 percentile is the pick. PROMISING means "worth a paper side-by-side", Wyatt's call; it changes
#   nothing by itself, and rules/approved.json changes only when Wyatt asks.
# LUCK: a strategy with no edge clears the pass mark about 0.10 x 0.25 = 2.5% of the time, so with 3 fixes there is
#   about a 7% chance at least one clears it by luck alone; rule (4) cuts that further. This is the 4th batch of stock
#   ideas on the same 2012-24 prices (v10-v13 before it), so a pass here is a reason to paper-test, not proof.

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
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v14_results.md"))
PASS_TUNE, PASS_CHECK = 0.90, 0.75
BUDGET = 0.30                                         # the three sleeves' share, reused by every fix
SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"]
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v14: does the stock bot beat a coin flip?"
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
rng = np.random.default_rng(14)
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

# ---------------- fix B: turn of the month ----------------
spy_o = O["SPY"].reindex(idx).to_numpy()
spy_oo = np.nan_to_num(np.append(spy_o[1:] / spy_o[:-1] - 1, 0.0))
m_codes = pd.factorize(idx.to_period("M"))[0]
m_start = np.flatnonzero(np.r_[True, m_codes[1:] != m_codes[:-1]])   # first trading day of each month


def tom(starts, days):
    """BUDGET in SPY held open-to-open for `days` days from each start, with costs at the buy and the sell."""
    r = np.zeros(n)
    for s in starts:
        e = min(s + days, n - 1)
        if e <= s:
            continue
        r[s:e] += BUDGET * spy_oo[s:e]
        r[s] -= BUDGET * COST
        r[e - 1] -= BUDGET * COST
    return r


def tom_real(days):
    return tom([s - 1 for s in m_start[1:]], days)   # buy at the open of the previous month's last trading day


def tom_rand(days):
    bounds = list(m_start) + [n]
    starts = [int(rng.integers(a, b - days)) for a, b in zip(bounds[:-1], bounds[1:]) if b - a > days]
    return tom(starts, days)


# ---------------- fix C: sector rotation ----------------
SECT = [t for t in SECTORS if t in C.columns]
Cs = C[SECT].reindex(idx)
DEC = [int(s - 1) for s in m_start[1:]]                # each month's last close (decision), traded at the next open


def sector_picks(c, lb):
    """{decision day position: (sectors held, sectors with enough data)} using closes up to each decision only."""
    mom = c / c.shift(lb) - 1
    above = c > c.rolling(200, min_periods=200).mean()
    ok = mom.notna() & c.rolling(200, min_periods=200).mean().notna()
    res = {}
    for d in DEC:
        if d >= len(c):
            continue
        valid = [t for t in SECT if ok[t].iloc[d]]
        top = sorted(valid, key=lambda t: -mom[t].iloc[d])[:3]
        res[d] = ([t for t in top if above[t].iloc[d]], valid)
    return res


def sector_returns(held_by_month):
    Wt = pd.DataFrame(np.nan, index=idx, columns=SECT)
    for d, held in held_by_month.items():
        Wt.iloc[d] = 0.0
        for t in held:
            Wt.iloc[d, Wt.columns.get_loc(t)] = BUDGET / 3
    Wt = Wt.ffill().fillna(0.0)
    return G["run_weights"](Wt, O).reindex(idx).fillna(0.0).to_numpy()


def sector_real(lb):
    return sector_returns({d: v[0] for d, v in PICKS[lb].items()})


def sector_rand(lb):
    return sector_returns({d: list(rng.choice(v[1], size=len(v[0]), replace=False)) if v[0] else []
                           for d, v in PICKS[lb].items()})


PICKS = {lb: sector_picks(Cs, lb) for lb in (63, 126, 252)}
ok = True                                              # look-ahead guard: cutting the prices at a decision day changes nothing
for d in rng.choice([x for x in DEC if x > 300], size=min(12, len(DEC)), replace=False):
    cut = sector_picks(Cs.iloc[: d + 1], 126)
    ok &= cut[d][0] == PICKS[126][d][0]
checks["sector rotation uses no future prices"] = bool(ok)
checks["turn of the month holds 4 days a month"] = abs(float((tom_real(4) != 0).sum()) / max(len(m_start) - 1, 1) - 4) < 0.2

# ---------------- coin-flip scoring ----------------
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


MAIN = {
    "live bot": (LIVE, lambda: account(rand_sleeves(), rand_core())),
    "A core only": (account(np.zeros(n)), lambda: account(np.zeros(n), rand_core())),
    "B turn of month": (account(tom_real(4)), lambda: account(tom_rand(4), rand_core())),
    "C sector rotation": (account(sector_real(126)), lambda: account(sector_rand(126), rand_core())),
}
NUDGED = {
    "B turn of month": {"3 days": (account(tom_real(3)), lambda: account(tom_rand(3), rand_core())),
                        "5 days": (account(tom_real(5)), lambda: account(tom_rand(5), rand_core()))},
    "C sector rotation": {"3-month gain": (account(sector_real(63)), lambda: account(sector_rand(63), rand_core())),
                          "12-month gain": (account(sector_real(252)), lambda: account(sector_rand(252), rand_core()))},
}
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
out(f"live bot: core {ENG}/{SAFE} ({ENG} {ON.mean():.0%} of days, {len(ON_LENS)} {ENG} stretches), sleeves "
    f"{[s['id'] for s in ap['sleeves']]} ({len(sleeve_trades)} trades) | {N_RAND} coin-flip copies per account")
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
out("")
Lv = res["live bot"]
promising = {}
for name in ("A core only", "B turn of month", "C sector rotation"):
    d = res[name]
    r1 = d["pass"]
    r2 = all(d["pct"][k] >= Lv["pct"][k] for k in ("2012-22", "2023-24"))
    r3 = all(d["st"][k]["rdd"] >= Lv["st"][k]["rdd"] for k in ("2012-22", "2023-24"))
    nd = [v for (nm, _), v in nres.items() if nm == name]
    r4 = all(v["pct"]["2012-22"] >= PASS_TUNE for v in nd)
    out(f"fix {name}: (1) coin-flip mark {'PASS' if r1 else 'FAIL'} | (2) ranks >= live bot {'PASS' if r2 else 'FAIL'} | "
        f"(3) r/d >= live bot {'PASS' if r3 else 'FAIL'} | (4) nudged settings {'PASS' if r4 else 'FAIL'}"
        + ("" if nd else " (none to nudge)"))
    if r1 and r2 and r3 and r4:
        promising[name] = d["pct"]["2012-22"]
if not OK:
    out("VERDICT: NOT TRUSTED - a self-check failed. Don't act on these numbers.")
else:
    out(f"LIVE BOT vs COIN FLIP: {'BEATS IT (pass mark met)' if Lv['pass'] else 'NOT PROVEN (pass mark missed)'}")
    out("PROMISING: " + (f"{max(promising, key=promising.get)} -> worth a paper side-by-side (Wyatt decides)"
                         if promising else "none of the 3 fixes -> keep the bot as is"))
out("LUCK: a no-edge strategy clears the coin-flip mark ~2.5% of the time; with 3 fixes, ~7% that one clears it by luck.")
out("NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v14 coin-flip test + 3 fixes, run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data to {idx[-1].date()}.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
