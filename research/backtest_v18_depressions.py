# Backtest v18 - THE BOT'S CORE RULE THROUGH DEPRESSIONS AND LONG DOWN MARKETS (S&P 500, 1928-2005), Dec 15, 2026
# Runs on GitHub (Actions -> rules-backtest-v18). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v18_depressions.py
#
# Why: Wyatt (Dec 15): "make sure you have some data from depressions and when the market is down for a while, since
# the market is not great right now". The live bot can't be tested before 2004 (GLD began trading Nov 2004, QQQ in
# 1999), so this tests the LOGIC of its core on the S&P 500 index back to 1928: the Great Depression, the 1937 slump and
# the war years, the flat 1966-82 market with the 1973-74 crash, and the 2000-02 dot-com bust. It stops at 2005
# because 2006 on was already used (v9-v17). Written 2026-12-15, before any v18 result.
#
# THE RULE (the live core's logic, nothing tuned): hold the S&P 500 while its close is above its 200-day average, else
#   cash; decided at the close, traded at the next open (Yahoo's index opens before 1962 equal the close, so then it is
#   the next close); 70% x the live volatility control (1-year median 20-day volatility / today's, max 1), resized only
#   when the target moves 10% of the account; 0.05% per trade.
#   NOT the live bot: index instead of QQQ, cash instead of gold, no sleeves, and price-only (no dividends, no
#   interest) for the rule and its coin flips alike.
# COIN FLIP: 1000 copies that shuffle the rule's own in-market and in-cash stretches over 1928-2005 (same days in the
#   market, same number of switches), same volatility control, band and costs. Score = Sharpe of daily returns.
# WINDOWS (calendar years, picked from well-known history, not from the rule's dates):
#   DOWN    1929-32 Great Depression | 1937-42 second slump + war | 1966-82 flat market, 1970s inflation, 1973-74 crash |
#           2000-02 dot-com bust
#   NORMAL  every other year of 1928-2005
# PASS MARKS (fixed before the run):
#   P1 depressions and long down markets: beats >= 90% of copies over the 4 DOWN windows together.
#   P2 normal years: beats >= 75% of copies over the NORMAL years together.
#   P3 whole 1928-2005: beats >= 90% of copies.
# What we expect, said in advance: 200-day rules are known (Siegel 1994; Faber 2007) to have stepped aside for much of
#   1929-32 and 2000-02, so P1 will likely pass. P2 is the real question: v16 found the live bot's switch losing to a
#   coin flip in normal years (2006-07, 2010-11) because it sells after drops and buys back after rises.

import os
import pathlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
N_RAND = int(os.environ.get("BT_N", "50" if SYNTHETIC else "1000"))
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v18_results.md"))
START, END = "1927-12-01", "2005-12-31"
CW, BAND, COST, SMA_N, VOL_N, VOL_MED = 0.70, 0.10, 0.0005, 200, 20, 252
DOWN = {"1929-32 Great Depression": ("1929-01-01", "1932-12-31"),
        "1937-42 slump + war": ("1937-01-01", "1942-12-31"),
        "1966-82 flat, 1970s": ("1966-01-01", "1982-12-31"),
        "2000-02 dot-com bust": ("2000-01-01", "2002-12-31")}
SCORE_FROM = "1928-12-01"                              # the 200-day line and the volatility control are ready by then
P1, P2, P3 = 0.90, 0.75, 0.90
rng = np.random.default_rng(18)
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v18: the core rule through depressions (S&P 500, 1928-2005)"
    + (" (SYNTHETIC DATA)" if SYNTHETIC else "") + "\n" + "=" * 60)

# ---------------- prices ----------------
if SYNTHETIC:
    idx = pd.bdate_range(START, END)
    e = rng.normal(0.0002, 0.012, len(idx))
    e[(idx >= "1929-09-01") & (idx <= "1932-06-30")] -= 0.0025       # a fake depression so the code path is exercised
    Cl = pd.Series(10 * np.exp(np.cumsum(e)), index=idx)
    Op = Cl.shift(1).fillna(Cl.iloc[0]) * np.exp(rng.normal(0, 0.002, len(idx)))
else:
    import yfinance as yf
    px = yf.download("^GSPC", start=START, end="2006-01-01", auto_adjust=False, progress=False)
    if isinstance(px.columns, pd.MultiIndex):
        px = px.xs("^GSPC", axis=1, level=-1)
    Cl, Op = px["Close"].astype(float), px["Open"].astype(float)
    Op = Op.where((Op > 0) & np.isfinite(Op), Cl)           # missing/zero opens -> trade at that day's close
idx = Cl.index
n = len(idx)
oo = np.nan_to_num((Op.shift(-1) / Op - 1).to_numpy())   # day t earns open t -> open t+1 (v9's convention)
sma = Cl.rolling(SMA_N, min_periods=SMA_N).mean()
ON = ((Cl > sma) & sma.notna()).to_numpy().astype(float)
v = Cl.pct_change().rolling(VOL_N, min_periods=VOL_N).std()
m = v.rolling(VOL_MED, min_periods=VOL_MED // 2).median()
SCALE = (m / v).clip(upper=1.0).fillna(1.0).to_numpy()


def run(on, band=BAND, scale=SCALE):
    """Weights decided at close t are held from open t+1; cash earns 0. Resize only when the target moves >= band."""
    r = np.zeros(n)
    w_prev = w_dec = 0.0
    k_held = on_held = None
    for t in range(n):
        held = w_dec
        r[t] = held * oo[t] - COST * abs(held - w_prev)
        w_prev = held
        k = CW * scale[t]
        if k_held is None or on[t] != on_held or abs(k - k_held) >= band:
            k_held, on_held = k, on[t]
        w_dec = k_held * on[t]
    return r


# ---------------- self-checks ----------------
checks = {}
w = CW * ON
held = np.r_[0.0, w[:-1]]
vec = held * oo - COST * np.abs(np.diff(np.r_[0.0, held]))
checks["loop matches vector math (no band, no vol control)"] = float(np.abs(run(ON, 0.0, np.ones(n)) - vec).max()) < 1e-12
ok = True
for d in rng.choice(np.arange(400, n - 5), size=25, replace=False):
    c_ = Cl.iloc[: d + 1]
    s_ = c_.rolling(SMA_N, min_periods=SMA_N).mean()
    v_ = c_.pct_change().rolling(VOL_N, min_periods=VOL_N).std()
    m_ = v_.rolling(VOL_MED, min_periods=VOL_MED // 2).median()
    ok &= float(c_.iloc[-1] > s_.iloc[-1]) == ON[d]
    ok &= abs(float((m_ / v_).clip(upper=1.0).fillna(1.0).iloc[-1]) - SCALE[d]) < 1e-12
checks["no look-ahead (cutting the prices at a day changes nothing that day)"] = bool(ok)
dep = Cl.loc["1929-01-01":"1932-12-31"]
dep_drop = float((dep / dep.cummax() - 1).min())
if not SYNTHETIC:
    checks["data has the Depression (index fell > 80% 1929-32)"] = dep_drop < -0.80
checks["data reaches 2005"] = idx[-1] >= pd.Timestamp("2005-12-01")


def stretch_lengths(on):
    seg = np.split(on, np.flatnonzero(np.diff(on) != 0) + 1)
    return (np.array([len(s) for s in seg if s[0] > 0.5], dtype=int),
            np.array([len(s) for s in seg if s[0] <= 0.5], dtype=int))


ON_L, OFF_L = stretch_lengths(ON)


def rand_on():
    on_l, off_l, a, b = rng.permutation(ON_L), rng.permutation(OFF_L), 0, 0
    state, res, i = bool(rng.random() < ON.mean()), np.zeros(n), 0
    while i < n:
        if state:
            if a >= len(on_l):
                on_l, a = rng.permutation(ON_L), 0
            ln, a = int(on_l[a]), a + 1
        else:
            if b >= len(off_l):
                off_l, b = rng.permutation(OFF_L), 0
            ln, b = int(off_l[b]), b + 1
        res[i:i + ln] = 1.0 if state else 0.0
        i += ln
        state = not state
    return res


checks["coin flip keeps the days in the market"] = abs(np.mean([rand_on().mean() for _ in range(200)]) - ON.mean()) < 0.03

# ---------------- scoring ----------------
in_down = np.zeros(n, dtype=bool)
for a, b in DOWN.values():
    in_down |= (idx >= a) & (idx <= b)
scored = idx >= pd.Timestamp(SCORE_FROM)
MASKS = {"DOWN (4 windows)": in_down & scored, "NORMAL (other years)": ~in_down & scored, "WHOLE 1928-2005": scored}
MASKS.update({k: (idx >= a) & (idx <= b) for k, (a, b) in DOWN.items()})


def sharpe(r):
    sd = r.std(ddof=1) if len(r) > 1 else 0.0
    return float(r.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0


def st(r):
    eq = np.cumprod(1 + r)
    yrs = len(r) / 252
    return {"cagr": float(eq[-1] ** (1 / yrs) - 1) if eq[-1] > 0 else -1.0, "mdd": float((eq / np.maximum.accumulate(eq) - 1).min())}


RULE = run(ON)
HOLD = np.nan_to_num((Cl.shift(-1) / Cl - 1).to_numpy())   # buy and hold the index, close to close, no costs
real = {k: sharpe(RULE[mk]) for k, mk in MASKS.items()}
sims = {k: [] for k in MASKS}
print(f"{N_RAND} coin-flip copies...", flush=True)
for _ in range(N_RAND):
    r = run(rand_on())
    for k, mk in MASKS.items():
        sims[k].append(sharpe(r[mk]))
pct = {k: float(np.mean(np.array(sims[k]) < real[k])) for k in MASKS}
med = {k: float(np.median(sims[k])) for k in MASKS}

# ---------------- report ----------------
OK = all(checks.values())
out("self-checks: " + str({k: ("PASS" if v_ else "FAIL") for k, v_ in checks.items()}))
out(f"S&P 500 index {idx[0].date()} to {idx[-1].date()} ({n} days) | in the market {ON[scored].mean():.0%} of days, "
    f"{len(ON_L)} in-market stretches | Depression drop in the data {dep_drop:.0%} | {N_RAND} coin-flip copies")
out("price-only (no dividends, no interest) for the rule, its coin flips and buy-and-hold alike")
out("")
out(f"{'window':26s} {'rule Sharpe':>11s} {'coin flip':>10s} {'beats':>6s} | {'rule':>16s} | {'S&P held':>16s}")
for k in ["DOWN (4 windows)", "NORMAL (other years)", "WHOLE 1928-2005"] + list(DOWN):
    a, b = st(RULE[MASKS[k]]), st(HOLD[MASKS[k]])
    out(f"{k:26s} {real[k]:+11.2f} {med[k]:+10.2f} {pct[k]:6.0%} | {a['cagr']:+6.1%}/yr {a['mdd']:6.0%} | "
        f"{b['cagr']:+6.1%}/yr {b['mdd']:6.0%}")
out("  (rule / S&P held: yearly return, then worst drop; the rule holds 70% at most, the rest in cash)")
out("")
p1, p2, p3 = pct["DOWN (4 windows)"] >= P1, pct["NORMAL (other years)"] >= P2, pct["WHOLE 1928-2005"] >= P3
out(f"P1 depressions and long down markets (>= {P1:.0%}): {pct['DOWN (4 windows)']:.0%} {'PASS' if p1 else 'FAIL'}")
out(f"P2 normal years (>= {P2:.0%}): {pct['NORMAL (other years)']:.0%} {'PASS' if p2 else 'FAIL'}")
out(f"P3 whole 1928-2005 (>= {P3:.0%}): {pct['WHOLE 1928-2005']:.0%} {'PASS' if p3 else 'FAIL'}")
if not OK:
    out("VERDICT: NOT TRUSTED - a self-check failed. Don't act on these numbers.")
else:
    out("VERDICT: " + ("the core rule beat a coin flip in depressions AND in normal years." if p1 and p2 else
                       "the core rule beat a coin flip in depressions and long down markets, but not in normal years: "
                       "crash insurance that costs something the rest of the time." if p1 else
                       "the core rule beat a coin flip in normal years but not in the down markets." if p2 else
                       "the core rule did not beat a coin flip in either."))
out("NOTE: research only, and not the live bot (index not QQQ, cash not gold, no sleeves). rules/ is unchanged.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v18 core rule through depressions (S&P 500, 1928-2005), run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data {idx[0].date()} to {idx[-1].date()}.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
