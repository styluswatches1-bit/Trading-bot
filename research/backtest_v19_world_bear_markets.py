# Backtest v19 - THE CORE RULE IN OTHER COUNTRIES' LONG BEAR MARKETS (Japan's lost decades and more), Dec 15, 2026
# Runs on GitHub (Actions -> rules-backtest-v19). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v19_world_bear_markets.py
#
# Why: Wyatt (Dec 15) asked for data "from depressions and when the market is down for a while". v18 covered US
# history 1928-2005. The best-known market that stayed down for a long while is Japan after 1989 (the Nikkei fell
# about 80% by 2003). No earlier test used any of these country indexes (v11 used the EFA/EEM funds only from 2012),
# so this runs the SAME core rule as v18 (index above its 200-day average else cash, 70% x the live volatility
# control, 10% band, next open, 0.05% a trade, price-only) on four markets, through 2011 (never-used years for them).
# Nothing is tuned. Written 2026-12-15 after v18's result, before any v19 data was downloaded.
#
# MARKETS and their DOWN windows (calendar years from well-known history, not from the rule's dates):
#   Japan     ^N225   1990-2003 lost decade | 2008-09 world crash
#   Germany   ^GDAXI  2000-03 dot-com bust  | 2008-09
#   UK        ^FTSE   2000-03               | 2008-09
#   Hong Kong ^HSI    1997-98 Asian crisis  | 2000-03 | 2008-09
#   NORMAL = every other year of each market's data up to 2011.
# COIN FLIP per market as v18: 1000 copies shuffling that market's own in-market and cash stretches.
# PASS MARKS (fixed before the run):
#   P1 long down markets: beats >= 90% of copies over its DOWN windows in at least 3 of the 4 markets.
#   P2 normal years: beats >= 75% of copies over its NORMAL years in at least 3 of the 4 markets.
# What we expect, said in advance: trend rules stepping aside in long bear markets is well documented, so P1 will
#   likely pass; P2 is open (v16: the live bot lost to a coin flip in normal US years 2006-07 and 2010-11, while v18's
#   US index history 1928-2005 passed).
# NOT the live bot (index not QQQ, cash not gold, no sleeves): it tests whether the core rule's logic holds up in long
#   bear markets outside the US. This is the last history test planned; after it the evidence is the paper trial.

import os
import pathlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
N_RAND = int(os.environ.get("BT_N", "50" if SYNTHETIC else "1000"))
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v19_results.md"))
END = "2011-12-31"
CW, BAND, COST, SMA_N, VOL_N, VOL_MED = 0.70, 0.10, 0.0005, 200, 20, 252
MARKETS = {
    "Japan": ("^N225", "1965-01-01", {"1990-2003 lost decade": ("1990-01-01", "2003-12-31"),
                                      "2008-09 world crash": ("2008-01-01", "2009-12-31")}),
    "Germany": ("^GDAXI", "1987-01-01", {"2000-03 dot-com bust": ("2000-01-01", "2003-12-31"),
                                         "2008-09 world crash": ("2008-01-01", "2009-12-31")}),
    "UK": ("^FTSE", "1984-01-01", {"2000-03 dot-com bust": ("2000-01-01", "2003-12-31"),
                                   "2008-09 world crash": ("2008-01-01", "2009-12-31")}),
    "Hong Kong": ("^HSI", "1986-12-01", {"1997-98 Asian crisis": ("1997-01-01", "1998-12-31"),
                                         "2000-03 dot-com bust": ("2000-01-01", "2003-12-31"),
                                         "2008-09 world crash": ("2008-01-01", "2009-12-31")}),
}
P1, P2, NEED = 0.90, 0.75, 3
rng = np.random.default_rng(19)
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v19: the core rule in other countries' long bear markets"
    + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)


def prices(sym, start):
    if SYNTHETIC:
        idx = pd.bdate_range(start, END)
        e = rng.normal(0.0002, 0.012, len(idx))
        e[(idx >= "1990-01-01") & (idx <= "1992-12-31")] -= 0.002
        cl = pd.Series(100 * np.exp(np.cumsum(e)), index=idx)
        return cl, cl.shift(1).fillna(cl.iloc[0]) * np.exp(rng.normal(0, 0.002, len(idx)))
    import yfinance as yf
    px = yf.download(sym, start=start, end="2012-01-01", auto_adjust=False, progress=False)
    if isinstance(px.columns, pd.MultiIndex):
        px = px.xs(sym, axis=1, level=-1)
    px = px[px["Close"] > 0].dropna(subset=["Close"])
    cl, op = px["Close"].astype(float), px["Open"].astype(float)
    return cl, op.where((op > 0) & np.isfinite(op), cl)    # missing/zero opens -> trade at that day's close


def sharpe(r):
    sd = r.std(ddof=1) if len(r) > 1 else 0.0
    return float(r.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0


def st(r):
    eq = np.cumprod(1 + r)
    yrs = len(r) / 252
    return {"cagr": float(eq[-1] ** (1 / yrs) - 1) if eq[-1] > 0 else -1.0,
            "mdd": float((eq / np.maximum.accumulate(eq) - 1).min())}


def stretch_lengths(on):
    seg = np.split(on, np.flatnonzero(np.diff(on) != 0) + 1)
    return (np.array([len(s) for s in seg if s[0] > 0.5], dtype=int),
            np.array([len(s) for s in seg if s[0] <= 0.5], dtype=int))


def market(name, sym, start, down):
    cl, op = prices(sym, start)
    idx, n = cl.index, len(cl)
    oo = np.nan_to_num((op.shift(-1) / op - 1).to_numpy())
    sma = cl.rolling(SMA_N, min_periods=SMA_N).mean()
    on_real = ((cl > sma) & sma.notna()).to_numpy().astype(float)
    v = cl.pct_change().rolling(VOL_N, min_periods=VOL_N).std()
    m = v.rolling(VOL_MED, min_periods=VOL_MED // 2).median()
    scale = (m / v).clip(upper=1.0).fillna(1.0).to_numpy()

    def run(on, band=BAND, sc=scale):
        r = np.zeros(n)
        w_prev = w_dec = 0.0
        k_held = on_held = None
        for t in range(n):
            held = w_dec
            r[t] = held * oo[t] - COST * abs(held - w_prev)
            w_prev = held
            k = CW * sc[t]
            if k_held is None or on[t] != on_held or abs(k - k_held) >= band:
                k_held, on_held = k, on[t]
            w_dec = k_held * on[t]
        return r

    ck = {}
    w = CW * on_real
    held = np.r_[0.0, w[:-1]]
    vec = held * oo - COST * np.abs(np.diff(np.r_[0.0, held]))
    ck["loop = vector math"] = float(np.abs(run(on_real, 0.0, np.ones(n)) - vec).max()) < 1e-12
    ok = True
    for d in rng.choice(np.arange(400, n - 5), size=15, replace=False):
        c_ = cl.iloc[: d + 1]
        s_ = c_.rolling(SMA_N, min_periods=SMA_N).mean()
        ok &= float(c_.iloc[-1] > s_.iloc[-1]) == on_real[d]
    ck["no look-ahead"] = bool(ok)
    ck["enough history"] = n > 2500 and idx[-1] >= pd.Timestamp("2011-12-01")
    on_l, off_l = stretch_lengths(on_real)

    def rand_on():
        a_l, b_l, a, b = rng.permutation(on_l), rng.permutation(off_l), 0, 0
        state, res, i = bool(rng.random() < on_real.mean()), np.zeros(n), 0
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

    scored = idx >= idx[min(SMA_N + VOL_MED // 2, n - 1)]
    in_down = np.zeros(n, dtype=bool)
    for a, b in down.values():
        in_down |= (idx >= a) & (idx <= b)
    masks = {"DOWN": in_down & scored, "NORMAL": ~in_down & scored}
    masks.update({k: (idx >= a) & (idx <= b) & scored for k, (a, b) in down.items()})
    rule = run(on_real)
    hold = np.nan_to_num((cl.shift(-1) / cl - 1).to_numpy())
    real = {k: sharpe(rule[mk]) for k, mk in masks.items()}
    sims = {k: [] for k in masks}
    for _ in range(N_RAND):
        r = run(rand_on())
        for k, mk in masks.items():
            sims[k].append(sharpe(r[mk]))
    pct = {k: float(np.mean(np.array(sims[k]) < real[k])) for k in masks}
    med = {k: float(np.median(sims[k])) for k in masks}
    rows = {k: (st(rule[mk]), st(hold[mk])) for k, mk in masks.items()}
    return {"ck": ck, "pct": pct, "med": med, "real": real, "rows": rows, "first": idx[0].date(),
            "inmkt": float(on_real[scored].mean()), "down": list(down)}


res, checks = {}, {}
for name, (sym, start, down) in MARKETS.items():
    print(f"{name} ({sym}): {N_RAND} coin-flip copies...", flush=True)
    res[name] = market(name, sym, start, down)
    checks.update({f"{name}: {k}": v for k, v in res[name]["ck"].items()})

OK = all(checks.values())
out("self-checks: " + str({k: ("PASS" if v else "FAIL") for k, v in checks.items()}))
out("price-only (no dividends, no interest) for the rule, its coin flips and buy-and-hold alike; data through 2011")
out("")
out(f"{'market / window':34s} {'rule':>6s} {'flip':>6s} {'beats':>6s} | {'rule':>15s} | {'index held':>15s}")
for name, d in res.items():
    out(f"{name} (from {d['first']}, in the market {d['inmkt']:.0%} of days)")
    for k in ["DOWN", "NORMAL"] + d["down"]:
        a, b = d["rows"][k]
        out(f"  {k:32s} {d['real'][k]:+6.2f} {d['med'][k]:+6.2f} {d['pct'][k]:6.0%} | {a['cagr']:+6.1%}/yr {a['mdd']:5.0%} | "
            f"{b['cagr']:+6.1%}/yr {b['mdd']:5.0%}")
out("  (rule / flip: Sharpe; rule / index held: yearly return, then worst drop; the rule holds 70% at most)")
out("")
n1 = sum(d["pct"]["DOWN"] >= P1 for d in res.values())
n2 = sum(d["pct"]["NORMAL"] >= P2 for d in res.values())
p1, p2 = n1 >= NEED, n2 >= NEED
out(f"P1 long down markets (>= {P1:.0%} in {NEED}+ of 4): {n1} of 4 {'PASS' if p1 else 'FAIL'}")
out(f"P2 normal years (>= {P2:.0%} in {NEED}+ of 4): {n2} of 4 {'PASS' if p2 else 'FAIL'}")
if not OK:
    out("VERDICT: NOT TRUSTED - a self-check failed. Don't act on these numbers.")
else:
    out("VERDICT: " + ("outside the US too, the core rule beat a coin flip in long bear markets AND normal years." if p1 and p2
                       else "outside the US, the core rule beat a coin flip in long bear markets but not in normal years: "
                            "crash insurance." if p1 else
                       "outside the US, the core rule did not reliably beat a coin flip in long bear markets."))
out("NOTE: research only, and not the live bot (index not QQQ, cash not gold, no sleeves). rules/ is unchanged.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v19 core rule in other countries' long bear markets, run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else 'Real index data to 2011.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
