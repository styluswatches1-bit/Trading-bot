# Backtest v20 - CAN THE BOT BEAT A COIN FLIP WHEN THE MARKET IS UP? Two standard fixes on 11 never-used markets
# (Dec 15, 2026). Runs on GitHub (Actions -> rules-backtest-v20). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v20_up_markets.py
#
# Why: v14-v19 found the bot's core rule beats a coin flip in long down markets but not in normal or rising years:
# its 200-day switch sells after dips and misses the rebound (whipsaw). Wyatt (Dec 15): "make it beat a coin flip when
# the market's up". All the US and v19 data is used, so this tests the two standard fixes for that weakness, ONCE, on
# 11 country indexes no test has run these rules on (c7 ran a different, crypto breakout rule on some of these
# countries' funds since 2007; v11 held the EFA/EEM funds, which contain them, in a 7-asset core 2012-24). Data from
# 1995 (earlier data for several is patchy or hyperinflation-era). Written 2026-12-15, before any v20 data was loaded.
#
# THE QUESTION, made fair: on the days a rule is in the market during UP YEARS (calendar years the index closed higher
#   than the year before), did it pick better days than random? Score = the average index return per day held in up
#   years. Coin flip = 1000 copies with the same trades or stretches at random times; percentile = share beaten.
#   Per day held, so how much of the year a rule is invested doesn't matter (up years are picked with hindsight, which
#   would otherwise hand any trend rule free credit). Down years are shown for interest.
# RULES (index, next open, 0.05% a trade):
#   BASE    the core rule: in while the close is above the 200-day average (as v18/v19).
#   FIX 1   BUFFER: once in, stay in until the close is 3% BELOW the 200-day average; back in above it (fewer false
#           exits on small dips). Nudged: 2% and 5%.
#   FIX 2   DIP: the live XLI-dip sleeve's exact rule from rules/signals.py and rules/approved.json, run on the index:
#           buy when RSI(2) < 10 above the 200-day, sell on a close above the 5-day average or after 10 days, 8% stop.
#           Coin flip: the same trades (same lengths, same stop) at random days. Nudged: RSI(2) below 5 and below 15.
# PASS MARKS (fixed before the run), with M = markets that load (needs 9+ with 15+ years):
#   a fix BEATS A COIN FLIP IN UP MARKETS if (1) it beats >= 75% of its coin flips in up years in at least 60% of the
#   M markets (7 of 11), (2) both nudged settings reach 75% in at least half of them, and, for FIX 1, which changes the
#   core, (3) it keeps the crash protection: across markets the median worst drop of the account (70% x the live
#   volatility control) is no more than 3 points worse than BASE's.
#   With no edge each market clears 75% a quarter of the time, so 7 of 11 by luck is ~1% if markets were independent;
#   they move together, so the real chance is higher. Two fixes are tried.
# A PASS means "worth a side-by-side on the paper bot" (Wyatt decides): there is no clean US data left to backtest it on.

import math
import os
import pathlib
import sys
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rules import signals as S  # noqa: E402  (the live rules file)

SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
N_RAND = int(os.environ.get("BT_N", "50" if SYNTHETIC else "1000"))
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v20_results.md"))
START = "1995-01-01"
MARKETS = {"Canada": "^GSPTSE", "France": "^FCHI", "Switzerland": "^SSMI", "Netherlands": "^AEX", "Spain": "^IBEX",
           "Australia": "^AXJO", "Brazil": "^BVSP", "Mexico": "^MXX", "Korea": "^KS11", "Taiwan": "^TWII",
           "India": "^BSESN"}
CW, BAND, COST, SMA_N, VOL_N, VOL_MED = 0.70, 0.10, 0.0005, 200, 20, 252
BUFFERS = {"3%": 0.03, "2%": 0.02, "5%": 0.05}
AP = json.loads((ROOT / "rules" / "approved.json").read_text())
DIP = dict(next(s["params"] for s in AP["sleeves"] if s["kind"] == "dip"))
DIPS = {"RSI<10": DIP, "RSI<5": dict(DIP, rsi_max=5), "RSI<15": dict(DIP, rsi_max=15)}
BAR, MAIN_SHARE, NUDGE_SHARE, DROP_SLACK = 0.75, 0.60, 0.50, 0.03
rng = np.random.default_rng(20)
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v20: can the bot beat a coin flip when the market is up?"
    + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)


def load(sym):
    if SYNTHETIC:
        idx = pd.bdate_range(START, "2026-12-01")
        e = rng.normal(0.0003, 0.012, len(idx))
        c = pd.Series(1000 * np.exp(np.cumsum(e)), index=idx)
        o = c.shift(1).fillna(c.iloc[0]) * np.exp(rng.normal(0, 0.003, len(idx)))
        h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.004, len(idx))))
        lo = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.004, len(idx))))
        return o, pd.Series(h, index=idx), pd.Series(lo, index=idx), c
    import yfinance as yf
    px = yf.download(sym, start=START, auto_adjust=False, progress=False)
    if px is None or len(px) == 0:
        return None
    if isinstance(px.columns, pd.MultiIndex):
        px = px.xs(sym, axis=1, level=-1)
    px = px[px["Close"] > 0].dropna(subset=["Close"])
    c = px["Close"].astype(float)
    o = px["Open"].astype(float)
    o = o.where((o > 0) & np.isfinite(o), c)                # missing/zero opens -> that day's close
    h = px["High"].astype(float).where(lambda x: (x > 0) & np.isfinite(x), np.maximum(o, c))
    lo = px["Low"].astype(float).where(lambda x: (x > 0) & np.isfinite(x), np.minimum(o, c))
    return o, np.maximum(h, np.maximum(o, c)), np.minimum(lo, np.minimum(o, c)), c


def stretch_lengths(on):
    seg = np.split(on, np.flatnonzero(np.diff(on) != 0) + 1)
    return (np.array([len(s) for s in seg if s[0] > 0.5], dtype=int),
            np.array([len(s) for s in seg if s[0] <= 0.5], dtype=int))


def rand_on(on):
    on_l, off_l = stretch_lengths(on)
    a_l, b_l, a, b = rng.permutation(on_l), rng.permutation(off_l), 0, 0
    n = len(on)
    state, res, i = bool(rng.random() < on.mean()), np.zeros(n), 0
    while i < n:
        if state:
            if a >= len(a_l):
                a_l, a = rng.permutation(on_l), 0
            ln, a = int(a_l[a]), a + 1
        else:
            if b >= len(b_l):
                b_l, b = rng.permutation(off_l), 0
            ln, b = int(b_l[b]), b + 1
        res[i:i + ln] = 1.0 if state else 0.0
        i += ln
        state = not state
    return res


def buffer_on(c, sma, x):
    """In while above the 200-day; once in, out only when the close is x below it (hysteresis)."""
    cv, sv = c.to_numpy(), sma.to_numpy()
    on, state = np.zeros(len(cv)), 0.0
    for t in range(len(cv)):
        if not np.isfinite(sv[t]):
            state = 0.0
        elif state == 0.0 and cv[t] > sv[t]:
            state = 1.0
        elif state == 1.0 and cv[t] < (1 - x) * sv[t]:
            state = 0.0
        on[t] = state
    return on


def walk_trades(o, c, lo, trades, stop, n):
    """Per-unit daily returns of trades given as (entry day, planned days): buy at the entry open, 8% stop checked
    every day before the planned exit (filled at the stop, or the open if it gaps below), else sell at the exit
    day's open. Same arithmetic as rules/signals.py sleeve_daily_returns. Returns (returns, days touched)."""
    r, touched = np.zeros(n), np.zeros(n, dtype=bool)
    for i0, ln in trades:
        px = o[i0]
        sp = px * (1 - stop) if stop else -np.inf
        i1, xp = min(i0 + ln, n - 1), None
        for j in range(i0, i1):
            if lo[j] <= sp:
                i1, xp = j, (sp if j == i0 else min(o[j], sp))
                break
        if xp is None:
            xp = o[i1]
        touched[i0:i1 + 1] = True
        r[i0] += c[i0] / px - 1 - COST
        if i1 > i0:
            if i1 > i0 + 1:
                r[i0 + 1:i1] += c[i0 + 1:i1] / c[i0:i1 - 1] - 1
            r[i1] += xp / c[i1 - 1] - 1 - COST
        else:
            r[i1] += xp / c[i0] - 1 - COST
    return r, touched


def rand_trades(trades, first, n):
    lens = np.array([ln for _, ln in trades]) + 1
    free = (n - 1 - first) - int(lens.sum())
    if free < 0 or not len(trades):
        return []
    order = rng.permutation(len(trades))
    gaps = np.sort(rng.integers(0, free + 1, size=len(trades)))
    res, pos, prev = [], first, 0
    for k, gp in zip(order, gaps):
        ln = trades[k][1]
        i0 = pos + int(gp - prev)
        res.append((i0, ln))
        prev, pos = gp, i0 + ln + 1
    return res


def market(name, sym):
    d = load(sym)
    if d is None:
        return None
    O, H, L, C = d
    idx, n = C.index, len(C)
    if n < 15 * 250:
        return None
    o, h, lo, c = (x.to_numpy() for x in (O, H, L, C))
    oo = np.nan_to_num(np.append(o[1:] / o[:-1] - 1, 0.0))   # day t: open t -> open t+1
    sma = C.rolling(SMA_N, min_periods=SMA_N).mean()
    first = SMA_N + VOL_MED // 2
    yr = idx.year.to_numpy()
    last = C.groupby(yr).last()
    up_years = {y for y in last.index if (y - 1) in last.index and last[y] > last[y - 1]}
    has_prev = np.isin(yr, [y for y in last.index if (y - 1) in last.index])
    scored = (np.arange(n) >= first) & has_prev
    up = scored & np.isin(yr, list(up_years))
    down = scored & ~np.isin(yr, list(up_years))
    ck = {}

    # core rules: held on day t if in at the close of t-1
    ons = {"BASE": ((C > sma) & sma.notna()).to_numpy().astype(float)}
    ons.update({f"BUFFER {k}": buffer_on(C, sma, x) for k, x in BUFFERS.items()})
    ok = True
    for dd in rng.choice(np.arange(first, n - 5), size=10, replace=False):
        cut = C.iloc[: dd + 1]
        ok &= buffer_on(cut, cut.rolling(SMA_N, min_periods=SMA_N).mean(), 0.03)[-1] == ons["BUFFER 3%"][dd]
    ck["buffer uses no future prices"] = bool(ok)

    def core_score(on, mask):
        held = np.r_[0.0, on[:-1]] > 0.5
        m = held & mask
        return float(oo[m].mean()) if m.sum() > 20 else np.nan

    # account worst drop over the scored years (70% x volatility control, 10% band; as v18/v19)
    v = C.pct_change().rolling(VOL_N, min_periods=VOL_N).std()
    med = v.rolling(VOL_MED, min_periods=VOL_MED // 2).median()
    scale = (med / v).clip(upper=1.0).fillna(1.0).to_numpy()

    def account_mdd(on):
        r = np.zeros(n)
        w_prev = w_dec = 0.0
        k_held = on_held = None
        for t in range(n):
            held = w_dec
            r[t] = held * oo[t] - COST * abs(held - w_prev)
            w_prev = held
            k = CW * scale[t]
            if k_held is None or on[t] != on_held or abs(k - k_held) >= BAND:
                k_held, on_held = k, on[t]
            w_dec = k_held * on[t]
        eq = np.cumprod(1 + r[scored])
        return float((eq / np.maximum.accumulate(eq) - 1).min())

    res = {}
    for k, on in ons.items():
        real_u, real_d = core_score(on, up), core_score(on, down)
        nr = N_RAND if k in ("BASE", "BUFFER 3%") else max(N_RAND // 2, 20)
        su, sd = [], []
        for _ in range(nr):
            ro = rand_on(on)
            su.append(core_score(ro, up))
            sd.append(core_score(ro, down))
        su, sd = np.array(su), np.array(sd)
        res[k] = {"up": float(np.nanmean(su < real_u)), "down": float(np.nanmean(sd < real_d)),
                  "up_bp": real_u * 1e4, "flip_bp": float(np.nanmedian(su)) * 1e4, "mdd": account_mdd(on),
                  "share": float(on[scored].mean())}
    ck["coin flip keeps the days in the market"] = abs(np.mean([rand_on(ons["BASE"]).mean() for _ in range(100)])
                                                       - ons["BASE"].mean()) < 0.03

    # dip sleeve: the live rule from rules/signals.py
    for k, p in DIPS.items():
        tr, held = S.simulate_sleeve(O, H, L, C, "dip", p)
        live_r = S.sleeve_daily_returns(O, C, held, tr).to_numpy()
        trades = [(idx.get_loc(x["entry"]), idx.get_loc(x["exit"]) - idx.get_loc(x["entry"])
                   + (1 if x["why"] == "stop" else 0)) for x in tr]
        mine, touched = walk_trades(o, c, lo, trades, p.get("stop"), n)
        if k == "RSI<10":
            ck["trade math = live sleeve_daily_returns"] = float(np.abs(mine - live_r).max()) < 1e-9
        m_u, m_d = touched & up, touched & down
        real_u = float(mine[m_u].mean()) if m_u.sum() > 20 else np.nan
        real_d = float(mine[m_d].mean()) if m_d.sum() > 20 else np.nan
        nr = N_RAND if k == "RSI<10" else max(N_RAND // 2, 20)
        su, sd = [], []
        for _ in range(nr):
            rr, tt = walk_trades(o, c, lo, rand_trades(trades, SMA_N, n), p.get("stop"), n)
            su.append(float(rr[tt & up].mean()) if (tt & up).sum() > 20 else np.nan)
            sd.append(float(rr[tt & down].mean()) if (tt & down).sum() > 20 else np.nan)
        su, sd = np.array(su), np.array(sd)
        yrs = scored.sum() / 252
        res[f"DIP {k}"] = {"up": float(np.nanmean(su < real_u)), "down": float(np.nanmean(sd < real_d)),
                           "up_bp": real_u * 1e4, "flip_bp": float(np.nanmedian(su)) * 1e4,
                           "trades_yr": len(tr) / max(yrs, 1e-9),
                           "up_total": float(np.prod(1 + 0.30 * mine[up]) ** (252 / max(up.sum(), 1)) - 1)}
    big = float(np.abs(np.diff(np.log(c))).max())
    return {"res": res, "ck": ck, "first": idx[0].date(), "years": round(n / 252, 1), "up_years": len(up_years),
            "scored_years": len(set(yr[scored])), "big_move": float(np.expm1(big))}


R, checks = {}, {}
for name, sym in MARKETS.items():
    print(f"{name} ({sym})...", flush=True)
    try:
        d = market(name, sym)
    except Exception as e:                                  # one bad download must not sink the others
        print(f"  skipped: {type(e).__name__}: {e}", flush=True)
        d = None
    if d is None:
        out(f"{name} ({sym}): not enough data, left out")
        continue
    R[name] = d
    checks.update({f"{name}: {k}": v for k, v in d["ck"].items()})
M = len(R)
checks["9+ markets with 15+ years"] = M >= 9
need_main, need_nudge = math.ceil(MAIN_SHARE * M), math.ceil(NUDGE_SHARE * M)
OK = all(checks.values())

out("self-checks: " + ("ALL PASS" if OK else str({k: ("PASS" if v else "FAIL") for k, v in checks.items() if not v})))
out(f"{M} markets, data from 1995 | score = average index return per day held in UP years vs {N_RAND} coin flips")
out(f"pass: >= {BAR:.0%} in {need_main}+ of {M} markets; nudged >= {BAR:.0%} in {need_nudge}+; buffer keeps the drops "
    f"(median worst drop no more than {DROP_SLACK:.0%} worse than BASE)")
out("")
out(f"{'market':12s} {'years':>5s} {'up':>3s} | {'BASE':>5s} {'BUF3%':>5s} {'BUF2%':>5s} {'BUF5%':>5s} | "
    f"{'DIP10':>5s} {'DIP5':>5s} {'DIP15':>5s} | dip trades/yr | biggest 1-day move")
for name, d in R.items():
    r = d["res"]
    out(f"{name:12s} {d['scored_years']:5d} {d['up_years']:3d} | "
        + " ".join(f"{r[k]['up']:5.0%}" for k in ("BASE", "BUFFER 3%", "BUFFER 2%", "BUFFER 5%")) + " | "
        + " ".join(f"{r[k]['up']:5.0%}" for k in ("DIP RSI<10", "DIP RSI<5", "DIP RSI<15"))
        + f" | {r['DIP RSI<10']['trades_yr']:4.1f} | {d['big_move']:+.0%}")
out("  (share of coin flips beaten in UP years; 75%+ counts)")
out("")


def count(k, key="up"):
    return sum(d["res"][k][key] >= BAR for d in R.values())


def avg(k, f):
    return float(np.nanmean([d["res"][k][f] for d in R.values()]))


for k in ("BASE", "BUFFER 3%", "DIP RSI<10"):
    out(f"{k:11s} up years: {count(k)} of {M} markets at 75%+ | avg per day held {avg(k, 'up_bp'):+.1f} bp vs coin flip "
        f"{avg(k, 'flip_bp'):+.1f} bp | down years: {count(k, 'down')} of {M} at 75%+")
mdd_gap = float(np.median([d["res"]["BUFFER 3%"]["mdd"] - d["res"]["BASE"]["mdd"] for d in R.values()]))
out(f"worst drops (account, median across markets): BASE {np.median([d['res']['BASE']['mdd'] for d in R.values()]):.1%}, "
    f"BUFFER 3% {np.median([d['res']['BUFFER 3%']['mdd'] for d in R.values()]):.1%} (gap {mdd_gap:+.1%})")
out(f"dip sleeve at 30%, yearly return in up years (median across markets): "
    f"{np.median([d['res']['DIP RSI<10']['up_total'] for d in R.values()]):+.1%}")
out("")
f1 = [count("BUFFER 3%") >= need_main, all(count(f"BUFFER {k}") >= need_nudge for k in ("2%", "5%")), mdd_gap >= -DROP_SLACK]
f2 = [count("DIP RSI<10") >= need_main, all(count(f"DIP {k}") >= need_nudge for k in ("RSI<5", "RSI<15"))]
out(f"FIX 1 BUFFER: (1) {count('BUFFER 3%')} of {M} {'PASS' if f1[0] else 'FAIL'} | (2) nudged "
    f"{count('BUFFER 2%')}/{count('BUFFER 5%')} {'PASS' if f1[1] else 'FAIL'} | (3) drops {'PASS' if f1[2] else 'FAIL'}")
out(f"FIX 2 DIP:    (1) {count('DIP RSI<10')} of {M} {'PASS' if f2[0] else 'FAIL'} | (2) nudged "
    f"{count('DIP RSI<5')}/{count('DIP RSI<15')} {'PASS' if f2[1] else 'FAIL'}")
if not OK:
    out("VERDICT: NOT TRUSTED - a self-check failed. Don't act on these numbers.")
else:
    wins = [nm for nm, ok_ in (("FIX 1 BUFFER", all(f1)), ("FIX 2 DIP", all(f2))) if ok_]
    out("VERDICT: " + (", ".join(wins) + " beat a coin flip in up markets on never-used data -> worth a side-by-side on "
                       "the paper bot (Wyatt decides)" if wins else
                       "neither fix beat a coin flip in up markets. The up-market lag is the price of the crash "
                       "protection; the only lever left is how much money is in the market, which also sets the drops."))
out("NOTE: research only. rules/ and approved.json are unchanged by this script; any change needs Wyatt's OK.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v20 up markets: buffer and dip fixes on 11 never-used markets, run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else 'Real index data from 1995.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
