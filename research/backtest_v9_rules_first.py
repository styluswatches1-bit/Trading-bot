# Backtest v9 - RULES-FIRST SYSTEM (core + sleeves), from the "ALPHA" course plan (Dec 7, 2026)
# Paste this whole file into ONE Google Colab cell and press Run. No keys needed. About 3-6 minutes.
# At the end, copy the RESULTS TO PASTE block and send it to Claude. It ends with an APPROVED JSON
# block: that is what the live rules bot (rules/approved.json) will trade. Nothing goes live without it.
#
# What it does, in order (every step prints PASS/FAIL):
#   1. Checks the BACKTESTER itself on fake prices: finds a planted +1% edge, finds nothing in pure
#      noise, and catches a signal that peeks at tomorrow (look-ahead guard).
#   2. Asset study: labels each ETF "keeps going" (momentum) and/or "snaps back" (mean reversion),
#      trend gap (uptrend vs downtrend days), calm vs volatile moves, correlation.
#   3. Core: engine = biggest trend gap; safe asset = best on the engine's downtrend days that doesn't
#      move with it. Rule: engine above its 200-day average -> hold engine, else hold the safe asset.
#      Neighbors (100/150/250-day, EMA, 50/200 cross) must also make money; double-cost test.
#   4. Sleeves: dip buys on "snaps back" ETFs, breakouts on "keeps going" ETFs, through the funnel:
#      fits asset -> profit after costs -> enough trades -> profit factor >= 1.3 -> neighbors ->
#      check years -> locked test (run ONCE). Since Dec 8, 2026 also a 20/50-day moving-average
#      CROSSOVER on "keeps going" ETFs and on AAPL (the Ray Fu video's setup), through the same funnel.
#   5. Account: core 70% + up to 3 sleeve slots of 10% (no borrowing). Adds sleeves one at a time while
#      return-per-drawdown improves; tests half-size sleeves on volatile days; then ONE locked test.
#
# Windows: TUNE 2012-2022 (every choice is made here), CHECK 2023-2024, LOCKED 2025-now.
# Honest caveat: Wyatt has looked at 2021-now data in earlier tests, so the cleanest locked test left
# is the forward paper trial. Settings below are fixed BEFORE any result is seen; don't change them
# after looking at the locked numbers.

import os, sys, json, hashlib, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")

SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
if not SYNTHETIC:
    try:
        import yfinance as yf
    except ImportError:
        os.system(f"{sys.executable} -m pip -q install yfinance")
        import yfinance as yf

# ============================================================
# 0. Settings (fixed before looking at results)
START = "2011-01-01"                  # a year of warm-up for the 200-day line
TUNE = ("2012-01-01", "2022-12-31")
CHECK = ("2023-01-01", "2024-12-31")
LOCKED = ("2025-01-01", "2100-01-01")
COST = 0.0005                         # 0.05% per buy and per sell
ENGINE_CANDS = ["SPY", "QQQ", "IWM", "DIA"]
SAFE_CANDS = ["GLD", "TLT", "IEF", "SHY"]
CASH = "BIL"                          # T-bill fund stands in for cash
SLEEVE_TICKERS = ["SPY", "QQQ", "IWM", "DIA", "XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU",
                  "XLB", "XLRE", "XLC", "SMH", "GLD", "SLV", "TLT", "IEF", "EFA", "EEM"]
CORE_W, SLEEVE_W, MAX_SLEEVES = 0.70, 0.10, 3
MIN_TRADES = {"dip": 15, "breakout": 6, "cross": 10}
CROSS_ONLY = ["AAPL"]                 # the video's stock: tested with the crossover only
MIN_PF = 1.3
MAX_CORR = 0.7
ALL = sorted(set(ENGINE_CANDS + SAFE_CANDS + [CASH] + SLEEVE_TICKERS + CROSS_ONLY))

# === SIGNALS START ===
def sma(c, n):
    return c.rolling(n, min_periods=n).mean()


def ema(c, n):
    return c.ewm(span=n, adjust=False, min_periods=n).mean()


def rsi(c, n=2):
    d = c.diff()
    up = d.clip(lower=0).rolling(n, min_periods=n).mean()
    dn = (-d.clip(upper=0)).rolling(n, min_periods=n).mean()
    out = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    return out.where(dn != 0, 100.0)


def trend_line(c, n=200, kind="sma"):
    return ema(c, n) if kind == "ema" else sma(c, n)


def core_in_engine(c, n=200, kind="sma"):
    """Core switch: True = hold the engine (e.g. QQQ), False = hold the safe asset (e.g. gold).
    kind="cross" means the 50-day average is above the n-day average."""
    if kind == "cross":
        on = sma(c, 50) > sma(c, n)
        return on & sma(c, n).notna()
    line = trend_line(c, n, kind)
    return (c > line) & line.notna()


# Core volatility control (backtest v10, Dec 8, 2026; Wyatt said go). The core holds less of its asset while that asset
# is jumpier than usual, and only resizes when the change is at least `band` of the account. Passed all 3 pre-set
# rules: worst drop 22.5% -> 16.1% (2012-22) and 11.4% -> 9.9% (2023-24) for ~1-2 points a year less return.
# Set CORE_VOL = None to turn it off (the core then always holds its full weight, as before).
CORE_VOL = {"n": 20, "median": 252, "band": 0.10}


def core_scale(c, n=20, med=252):
    """Core size multiplier between 0 and 1: the asset's typical (1-year median) 20-day volatility divided by its
    current 20-day volatility, never above 1. Uses data up to each day's close only."""
    v = c.pct_change().rolling(n, min_periods=n).std()
    m = v.rolling(med, min_periods=med // 2).median()
    return (m / v).clip(upper=1.0).fillna(1.0)


def entry_signal(kind, c, p):
    """True on days whose close says 'buy at the next open'."""
    if kind == "cross":
        # Moving-average crossover (Ray Fu video, Dec 8 2026): the fast average crosses ABOVE the slow
        # one between yesterday and today. Optional trend filter: trend=0 means none (the video's version).
        f, s = sma(c, p.get("fast", 20)), sma(c, p.get("slow", 50))
        sig = (f > s) & (f.shift(1) <= s.shift(1))
        if p.get("trend"):
            sig &= c > sma(c, p["trend"])
        return sig
    up = c > sma(c, p.get("trend", 200))
    if kind == "dip":
        return (rsi(c, p.get("rsi_n", 2)) < p.get("rsi_max", 10)) & up
    if kind == "breakout":
        return (c > c.shift(1).rolling(p.get("high_n", 50), min_periods=p.get("high_n", 50)).max()) & up
    raise ValueError(kind)


def exit_signal(kind, c, p):
    """True on days whose close says 'sell at the next open' (the stop and time limit are separate)."""
    if kind == "cross":
        # Out when the fast average is below the slow one (the cross down, or any later day if a night was missed).
        return sma(c, p.get("fast", 20)) < sma(c, p.get("slow", 50))
    if kind == "dip":
        return c > sma(c, p.get("exit_ma", 5))
    if kind == "breakout":
        low_n = p.get("low_n", 20)
        return (c < c.shift(1).rolling(low_n, min_periods=low_n).min()) | (c < sma(c, p.get("trend", 200)))
    raise ValueError(kind)


SLEEVE_DEFAULTS = {
    "dip": {"rsi_n": 2, "rsi_max": 10, "trend": 200, "exit_ma": 5, "max_days": 10, "stop": 0.08},
    "breakout": {"high_n": 50, "low_n": 20, "trend": 200, "max_days": 0, "stop": 0.08},
    "cross": {"fast": 20, "slow": 50, "trend": 0, "max_days": 0, "stop": 0.08},
}


def sleeve_params(kind, **overrides):
    p = dict(SLEEVE_DEFAULTS[kind])
    p.update(overrides)
    return p


def simulate_sleeve(O, H, L, C, kind, p, cost=0.0005):
    """One sleeve on one ticker. Returns (trades, held) where held is 1.0 on days a position is
    open at the close and trades is a list of dicts with entry/exit dates, prices and net return.
    Signal at close t -> fill at open t+1. Stop: a GTC stop held at the broker, filled at the stop
    price, or at the open if the price gaps below it."""
    ent, ex = entry_signal(kind, C, p).to_numpy(), exit_signal(kind, C, p).to_numpy()
    o, h, l, c = (x.to_numpy() for x in (O, H, L, C))
    n = len(C)
    held = np.zeros(n)
    trades = []
    pos = None          # dict(entry_i, entry_px, stop_px)
    pending = None      # "buy" or "sell" for the next open
    for i in range(n):
        if pending == "buy" and pos is None and not np.isnan(o[i]):
            pos = {"i": i, "px": o[i], "stop": o[i] * (1 - p["stop"])}
        elif pending == "sell" and pos is not None:
            trades.append(_close(pos, i, o[i], "rule", C.index, cost))
            pos = None
        pending = None
        if pos is not None and p.get("stop") and l[i] <= pos["stop"]:
            fill = min(o[i], pos["stop"]) if i > pos["i"] else pos["stop"]
            trades.append(_close(pos, i, fill, "stop", C.index, cost))
            pos = None
            continue
        if pos is not None:
            held[i] = 1.0
            days = i - pos["i"] + 1
            if ex[i] or (p.get("max_days") and days >= p["max_days"]):
                pending = "sell"
        elif ent[i]:
            pending = "buy"
    return trades, pd.Series(held, index=C.index)


def _close(pos, i, px, why, idx, cost):
    r = (px / pos["px"]) * (1 - cost) / (1 + cost) - 1
    return {"entry": idx[pos["i"]], "exit": idx[i], "entry_px": float(pos["px"]),
            "exit_px": float(px), "ret": float(r), "why": why, "days": int(i - pos["i"] + 1)}


def sleeve_daily_returns(O, C, held, trades, cost=0.0005):
    """Daily return of a sleeve slot that is 100% in the ticker while held (open-to-open style:
    a buy at open t earns C[t]/O[t]; later days earn close-to-close; the sell day earns O/C_prev)."""
    r = pd.Series(0.0, index=C.index)
    for t in trades:
        i0, i1 = C.index.get_loc(t["entry"]), C.index.get_loc(t["exit"])
        r.iloc[i0] += C.iloc[i0] / t["entry_px"] - 1 - cost
        for j in range(i0 + 1, i1):
            r.iloc[j] += C.iloc[j] / C.iloc[j - 1] - 1
        if i1 > i0:
            r.iloc[i1] += t["exit_px"] / C.iloc[i1 - 1] - 1 - cost
        else:
            r.iloc[i1] += t["exit_px"] / C.iloc[i0] - 1 - cost
    return r
# === SIGNALS END ===


# ============================================================
# 1. Prices
def synthetic_prices(tickers, start=START, end="2026-12-01", seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    out = {k: {} for k in ("Open", "High", "Low", "Close")}
    for k, t in enumerate(tickers):
        ar = [0.08, -0.15, 0.0][k % 3]          # momentum, snap-back, neither
        e = rng.normal(0.0003, 0.011, len(idx))
        r = np.zeros(len(idx))
        for i in range(1, len(idx)):
            r[i] = ar * r[i - 1] + e[i]
        gap = rng.normal(0, 0.003, len(idx))
        c = 50 * np.exp(np.cumsum(r))
        o = c / np.exp(r) * np.exp(gap)
        out["Open"][t], out["Close"][t] = o, c
        out["High"][t] = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.004, len(idx))))
        out["Low"][t] = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.004, len(idx))))
    return tuple(pd.DataFrame(out[k], index=idx) for k in ("Open", "High", "Low", "Close"))


if SYNTHETIC:
    O, H, L, C = synthetic_prices(ALL)
else:
    px = yf.download(ALL, start=START, auto_adjust=True, progress=False, threads=True)
    O, H, L, C = (px[k] for k in ("Open", "High", "Low", "Close"))
print("prices:", C.shape, C.index[0].date(), "to", C.index[-1].date(), "| synthetic" if SYNTHETIC else "")


def win(x, w):
    return x.loc[w[0]:w[1]]


# ============================================================
# 2. Backtester core: target weights decided at close t are held from open t+1 to open t+2
def oo_returns(Op):
    return Op.shift(-1) / Op - 1


def run_weights(W, Op, cost=COST):
    """W: DataFrame of target weights decided at each close. Returns daily account returns."""
    W = W.reindex(Op.index).fillna(0.0)
    held = W.shift(1).fillna(0.0)
    r = (held * oo_returns(Op[W.columns]).fillna(0.0)).sum(axis=1)
    turnover = held.diff().abs().sum(axis=1).fillna(held.abs().sum(axis=1))
    return r - turnover * cost


def stats(r):
    r = r.dropna()
    if len(r) < 2:
        return {"cagr": 0.0, "mdd": 0.0, "rdd": 0.0, "total": 0.0}
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if eq.iloc[-1] > 0 else -1.0
    mdd = float((eq / eq.cummax() - 1).min())
    return {"cagr": float(cagr), "mdd": mdd, "rdd": float(cagr / abs(mdd)) if mdd < 0 else 99.0,
            "total": float(eq.iloc[-1] - 1)}


def trade_stats(trades):
    rets = np.array([t["ret"] for t in trades])
    if len(rets) == 0:
        return {"n": 0, "avg": 0.0, "pf": 0.0, "win": 0.0, "sum": 0.0}
    gains, losses = rets[rets > 0].sum(), -rets[rets < 0].sum()
    return {"n": len(rets), "avg": float(rets.mean()), "pf": float(gains / losses) if losses > 0 else 99.0,
            "win": float((rets > 0).mean()), "sum": float(np.log1p(rets).sum())}


def in_window(trades, w):
    a, b = pd.Timestamp(w[0]), pd.Timestamp(w[1])
    return [t for t in trades if a <= t["entry"] <= b]


def lookahead_guard(fn, close, n_checks=30, seed=1):
    """Recompute the signal with data cut off at 30 random days. If any day's value changes, the
    signal was using days that hadn't happened yet -> raise."""
    full = fn(close)
    rng = np.random.default_rng(seed)
    valid = full.dropna().index
    for d in rng.choice(valid[250:-5], size=min(n_checks, len(valid) - 255), replace=False):
        cut = fn(close.loc[:d])
        a, b = full.loc[d], cut.loc[d]
        if not ((pd.isna(a) and pd.isna(b)) or a == b):
            raise AssertionError(f"look-ahead: signal on {pd.Timestamp(d).date()} changes when future data is removed")
    return True


# ============================================================
# 3. Self-checks on fake prices (pass ranges written BEFORE running)
print("\n=== STEP 1: CHECK THE BACKTESTER ===")
checks = {}
rng = np.random.default_rng(11)
idx = pd.bdate_range("2000-01-03", periods=3000)
base = rng.normal(0.0, 0.01, len(idx))
flags = pd.Series(rng.random(len(idx)) < 0.05, index=idx)
flags.iloc[-3:] = False


def fake_open(rets):
    return pd.DataFrame({"X": 100 * np.exp(np.cumsum(np.r_[0, rets[:-1]]))}, index=idx)


planted = base.copy()
fi = np.where(flags.to_numpy())[0]
planted[fi + 1] += 0.01            # the open-to-open return held after a flag gets +1%
for name, rets, lo, hi in [("planted edge", planted, 0.006, 0.012), ("pure noise", base, -0.004, 0.002)]:
    Op = fake_open(rets)
    r = run_weights(pd.DataFrame({"X": flags.astype(float)}), Op)
    per_trade = float(r.sum() / flags.sum())   # every day's P&L and cost, per trade
    ok = lo <= per_trade <= hi
    checks[name] = ok
    print(f"{name:13s}: {per_trade:+.2%} per trade after 0.1% round-trip cost (pass {lo:+.1%}..{hi:+.1%}) ->",
          "PASS" if ok else "FAIL")

cheat = lambda c: (c.shift(-1) > c).astype(float)          # buys when TOMORROW is higher
try:
    lookahead_guard(cheat, fake_open(base)["X"])
    checks["cheater caught"] = False
    print("cheating signal: NOT caught -> FAIL")
except AssertionError as e:
    checks["cheater caught"] = True
    print("cheating signal: caught by the guard ->", "PASS", f"({e})")
spy_c = C["SPY"].dropna()
real_ok = all(lookahead_guard(f, spy_c) for f in (
    lambda c: core_in_engine(c).astype(float),
    lambda c: entry_signal("dip", c, sleeve_params("dip")).astype(float),
    lambda c: entry_signal("breakout", c, sleeve_params("breakout")).astype(float),
    lambda c: exit_signal("dip", c, sleeve_params("dip")).astype(float),
    lambda c: exit_signal("breakout", c, sleeve_params("breakout")).astype(float),
    lambda c: entry_signal("cross", c, sleeve_params("cross")).astype(float),
    lambda c: exit_signal("cross", c, sleeve_params("cross")).astype(float)))
checks["real rules pass guard"] = real_ok
print("real rules (core switch, dip, breakout, cross, exits) on SPY: no look-ahead ->", "PASS" if real_ok else "FAIL")
BACKTESTER_OK = all(checks.values())
if not BACKTESTER_OK:
    print("\n!!! The backtester failed a self-check. Results below can't be trusted. Send this to Claude.")


# ============================================================
# 4. Asset study (TUNE window only)
print("\n=== STEP 2: ASSET STUDY (2012-2022) ===")
study = {}
for t in SLEEVE_TICKERS + CROSS_ONLY + [x for x in SAFE_CANDS + [CASH] if x not in SLEEVE_TICKERS]:
    c = C[t].dropna()
    if len(win(c, TUNE)) < 500:
        study[t] = None
        continue
    above = c > sma(c, 200)
    fwd20, fwd5 = c.shift(-20) / c - 1, c.shift(-5) / c - 1
    newhigh = (c > c.shift(1).rolling(50).max()) & above
    drop = (rsi(c, 2) < 10) & above
    d1 = c.pct_change()
    tw = lambda s: win(s, TUNE).dropna()
    nh, dr = tw(fwd20[newhigh]), tw(fwd5[drop])
    base20, base5 = tw(fwd20).mean(), tw(fwd5).mean()
    vol20 = d1.rolling(20).std()
    volatile = vol20 > vol20.rolling(252).median()
    s = {
        "keeps_going": bool(len(nh) >= 6 and nh.mean() > base20),
        "snaps_back": bool(len(dr) >= 12 and dr.mean() > base5),
        "trend_gap": float((tw(d1[above.shift(1, fill_value=False)]).mean() - tw(d1[~above.shift(1, fill_value=True)]).mean()) * 252),
        "calm_move": float(tw(d1.abs()[~volatile]).mean()), "wild_move": float(tw(d1.abs()[volatile]).mean()),
        "n_highs": len(nh), "n_drops": len(dr),
    }
    study[t] = s
    labels = [k for k in ("keeps_going", "snaps_back") if s[k]] or ["neither"]
    print(f"{t:5s} {','.join(labels):24s} trend gap {s['trend_gap']:+.0%}/yr  daily move calm {s['calm_move']:.2%} / volatile {s['wild_move']:.2%}")
corr = win(C[SLEEVE_TICKERS].pct_change(), TUNE).corr()


# ============================================================
# 5. Core
print("\n=== STEP 3: CORE ===")
gaps = {t: study[t]["trend_gap"] if study.get(t) else -9 for t in ENGINE_CANDS}
for t in ENGINE_CANDS:
    if not study.get(t):
        c = C[t].dropna(); above = c > sma(c, 200); d1 = c.pct_change()
        gaps[t] = float((win(d1[above.shift(1, fill_value=False)], TUNE).mean() - win(d1[~above.shift(1, fill_value=True)], TUNE).mean()) * 252)
engine = max(gaps, key=gaps.get)
print("engine trend gaps:", {k: f"{v:+.0%}" for k, v in gaps.items()}, "-> engine", engine)
ec = C[engine]
down_days = win(~(ec > sma(ec, 200)).shift(1, fill_value=True), TUNE)
down_days = down_days[down_days].index
ecr = C[engine].pct_change()
safe_scores = {}
for t in SAFE_CANDS + [CASH]:
    rr = C[t].pct_change().reindex(down_days).dropna()
    cr = float(win(C[t].pct_change(), TUNE).corr(win(ecr, TUNE)))
    safe_scores[t] = (float(rr.mean() * 252) if len(rr) else -9, cr)
    print(f"  {t:4s} on {engine} downtrend days: {safe_scores[t][0]:+.1%}/yr, correlation with {engine} {cr:+.2f}")
cash_ret = safe_scores[CASH][0]
ok_safe = {t: v for t, v in safe_scores.items() if t != CASH and v[1] < 0.5 and v[0] > cash_ret}
safe = max(ok_safe, key=lambda t: ok_safe[t][0]) if ok_safe else CASH
print("-> safe asset", safe)


def core_returns(engine, safe, n=200, kind="sma", cost=COST):
    on = core_in_engine(C[engine], n, kind).astype(float)
    W = pd.DataFrame({engine: on, safe: 1 - on})
    return run_weights(W, O, cost)


core_variants = {"sma200": (200, "sma"), "sma100": (100, "sma"), "sma150": (150, "sma"),
                 "sma250": (250, "sma"), "ema200": (200, "ema"), "cross50/200": (200, "cross")}
core_ok = True
for name, (n, kind) in core_variants.items():
    st = stats(win(core_returns(engine, safe, n, kind), TUNE))
    ok = st["cagr"] > 0
    core_ok &= ok
    print(f"  {name:11s} tune: {st['cagr']:+.1%}/yr, max drop {st['mdd']:.1%} ->", "PASS" if ok else "FAIL")
st2 = stats(win(core_returns(engine, safe, cost=2 * COST), TUNE))
core_ok &= st2["cagr"] > 0
print(f"  double cost  tune: {st2['cagr']:+.1%}/yr ->", "PASS" if st2["cagr"] > 0 else "FAIL")
CORE = core_returns(engine, safe)
switches = int(core_in_engine(C[engine]).astype(int).diff().abs().sum())
print(f"  core switches {switches} times since {C.index[0].year} (~{switches / (len(C) / 252):.1f}/yr)")


# ============================================================
# 6. Sleeves: the funnel
print("\n=== STEP 4: SLEEVE FUNNEL ===")
NEIGHBORS = {"dip": [{"rsi_max": 5}, {"rsi_max": 15}, {"exit_ma": 3}, {"exit_ma": 10}],
             "breakout": [{"high_n": 20}, {"high_n": 100}, {"low_n": 10}, {"low_n": 40}],
             "cross": [{"fast": 10}, {"fast": 30}, {"slow": 40}, {"slow": 100}]}
funnel = {"ideas": 0, "fit": 0, "profit": 0, "trades": 0, "pf": 0, "neighbors": 0, "check": 0, "locked": 0}
passed, sleeve_rows = [], []
for t in SLEEVE_TICKERS + CROSS_ONLY:
    for kind in ("dip", "breakout", "cross"):
        if t in CROSS_ONLY and kind != "cross":
            continue
        funnel["ideas"] += 1
        s = study.get(t)
        if not s or not s["snaps_back" if kind == "dip" else "keeps_going"]:
            continue
        funnel["fit"] += 1
        p = sleeve_params(kind)
        tr, held = simulate_sleeve(O[t], H[t], L[t], C[t], kind, p)
        ts = trade_stats(in_window(tr, TUNE))
        row = {"id": f"{t}-{kind}", "ticker": t, "kind": kind, "tune": ts}
        sleeve_rows.append(row)
        if ts["sum"] <= 0: continue
        funnel["profit"] += 1
        if ts["n"] < MIN_TRADES[kind]: continue
        funnel["trades"] += 1
        if ts["pf"] < MIN_PF: continue
        funnel["pf"] += 1
        nb = [trade_stats(in_window(simulate_sleeve(O[t], H[t], L[t], C[t], kind, sleeve_params(kind, **o))[0], TUNE))["sum"] for o in NEIGHBORS[kind]]
        if min(nb) <= 0: continue
        funnel["neighbors"] += 1
        cs = trade_stats(in_window(tr, CHECK))
        row["check"] = cs
        if cs["n"] > 0 and cs["sum"] <= 0: continue
        funnel["check"] += 1
        row["trades"], row["held"], row["params"] = tr, held, p
        passed.append(row)
print("ideas -> fit -> profit -> enough trades -> PF>=1.3 -> neighbors -> check years:",
      " -> ".join(str(funnel[k]) for k in ("ideas", "fit", "profit", "trades", "pf", "neighbors", "check")))

# The video's exact setup, reported for Wyatt (report only: it still has to pass the funnel above to trade)
def _video_line():
    t, p = "AAPL", sleeve_params("cross")
    tr, _ = simulate_sleeve(O[t], H[t], L[t], C[t], "cross", p)
    out = []
    for name, w in (("tune", TUNE), ("check", CHECK), ("locked", LOCKED)):
        ts, hold = trade_stats(in_window(tr, w)), win(C[t].dropna(), w)
        bh = float(hold.iloc[-1] / hold.iloc[0] - 1) if len(hold) > 1 else 0.0
        out.append(f"{name} {ts['n']} trades, win {ts['win']:.0%}, PF {ts['pf']:.2f}, {np.expm1(ts['sum']):+.0%} vs hold {bh:+.0%}")
    return " | ".join(out)
VIDEO = _video_line()
print("video setup (AAPL 20/50 cross, 8% stop):", VIDEO)
cross_ids = [r["id"] for r in sleeve_rows if r["kind"] == "cross"]
print("crossover candidates that fit:", cross_ids, "| passed to locked test:", [r["id"] for r in passed if r["kind"] == "cross"])

# Locked test for sleeves: run ONCE, report, never tweak
print("\n--- LOCKED TEST (sleeves, run once) ---")
bench = []
for row in passed:
    ls = trade_stats(in_window(row["trades"], LOCKED))
    row["locked"] = ls
    ok = ls["n"] > 0 and ls["sum"] > 0
    print(f"  {row['id']:14s} tune {row['tune']['n']:3d} trades PF {row['tune']['pf']:.2f} | locked {ls['n']:2d} trades, {np.expm1(ls['sum']):+.1%} total ->", "PASS" if ok else "FAIL")
    if ok:
        funnel["locked"] += 1
        bench.append(row)


# ============================================================
# 7. Account: core + sleeves (picked on TUNE, then one locked test)
print("\n=== STEP 5: ACCOUNT ===")
spy_vol = C["SPY"].pct_change().rolling(20).std()
volatile_day = (spy_vol > spy_vol.rolling(252).median()).shift(1, fill_value=False)


def sleeve_ret(row):
    return sleeve_daily_returns(O[row["ticker"]], C[row["ticker"]], row["held"], row["trades"])


def account(rows, half_volatile=False):
    r = CORE_W * CORE.reindex(C.index).fillna(0)
    for row in rows:
        w = pd.Series(SLEEVE_W, index=C.index)
        if half_volatile:
            w = w.where(~volatile_day, SLEEVE_W / 2)
        r = r + w * sleeve_ret(row)
    return r


picked, best = [], stats(win(account([]), TUNE))["rdd"]
steps = [("core alone", best)]
while len(picked) < MAX_SLEEVES:
    cand = None
    for row in bench:
        if row in picked or any(p["ticker"] == row["ticker"] for p in picked):
            continue
        if any(abs(win(sleeve_ret(row), TUNE).corr(win(sleeve_ret(p), TUNE))) > MAX_CORR for p in picked):
            continue
        sc = stats(win(account(picked + [row]), TUNE))["rdd"]
        if sc > best and (cand is None or sc > cand[1]):
            cand = (row, sc)
    if not cand:
        break
    picked.append(cand[0]); best = cand[1]
    steps.append(("+ " + cand[0]["id"], best))
for name, v in steps:
    print(f"  {name:22s} tune return/drawdown {v:.2f}")
half = stats(win(account(picked, True), TUNE))["rdd"] > stats(win(account(picked), TUNE))["rdd"]
print("  half-size sleeves on volatile days:", "better on tune -> ON" if half else "not better -> OFF")
FINAL = account(picked, half)

print("\n--- LOCKED TEST (account, run once) ---")
spy_bh = O["SPY"].shift(-1) / O["SPY"] - 1
for name, r in [("full account", FINAL), ("core alone", CORE), ("SPY buy & hold", spy_bh)]:
    a, b = stats(win(r, TUNE)), stats(win(r, LOCKED))
    print(f"  {name:15s} tune {a['cagr']:+.1%}/yr (max drop {a['mdd']:.1%}) | locked {b['cagr']:+.1%}/yr (max drop {b['mdd']:.1%})")
lk, lk_spy = stats(win(FINAL, LOCKED)), stats(win(spy_bh, LOCKED))


# ============================================================
# 8. Results + the APPROVED block for the live bot
approved = {
    "version": "v9", "made": pd.Timestamp.today().strftime("%Y-%m-%d"), "synthetic": SYNTHETIC,
    "backtester_ok": BACKTESTER_OK, "core_ok": bool(core_ok),
    "core": {"engine": engine, "safe": safe, "n": 200, "kind": "sma", "weight": CORE_W},
    "sleeves": [{"id": r["id"], "ticker": r["ticker"], "kind": r["kind"], "params": r["params"],
                 "weight": SLEEVE_W} for r in picked],
    "half_size_volatile": bool(half),
    "locked": {"cagr": round(lk["cagr"], 4), "max_drop": round(lk["mdd"], 4), "spy_cagr": round(lk_spy["cagr"], 4)},
}
fp = hashlib.sha1(json.dumps([engine, safe, [r["id"] for r in picked], funnel], sort_keys=True).encode()).hexdigest()[:10]
print("\n" + "=" * 60 + "\nRESULTS TO PASTE (copy from here to the end)\n" + "=" * 60)
print("v9 rules-first |", "SYNTHETIC TEST DATA" if SYNTHETIC else f"real data to {C.index[-1].date()}", "| fingerprint", fp)
print("backtester self-checks:", {k: ("PASS" if v else "FAIL") for k, v in checks.items()})
print(f"core: {engine} above 200-day else {safe}; neighbors + double cost {'PASS' if core_ok else 'FAIL'}")
print("funnel:", funnel)
print("video setup (AAPL 20/50 cross):", VIDEO)
print("bench (passed locked):", [r["id"] for r in bench])
print("picked:", [r["id"] for r in picked], "| half size on volatile days:", half)
print(f"LOCKED: account {lk['cagr']:+.1%}/yr, max drop {lk['mdd']:.1%} | SPY {lk_spy['cagr']:+.1%}/yr, max drop {lk_spy['mdd']:.1%}")
if not (BACKTESTER_OK and core_ok):
    print("NOT APPROVED: a self-check or the core failed. The live bot must not use this.")
print("APPROVED JSON:")
print(json.dumps(approved))
