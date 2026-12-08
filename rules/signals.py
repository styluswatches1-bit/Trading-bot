"""The rules file: every strategy's rules are written ONCE here.

The backtest (research/backtest_v9_rules_first.py) carries an exact copy of the block between the
SIGNALS markers, and tests/test_rules.py fails if the two ever differ. So the backtest and the live
bot always trade the same rules.

Every function only uses data up to and including each day's close (no look-ahead). Orders that a
signal asks for are filled at the NEXT day's open.
"""
import numpy as np
import pandas as pd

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
