"""Homemade options-flow rules (the "Flow Bot" idea, Dec 8, 2026). Pure functions: no network, no keys.

Shared by research/backtest_f1_options_flow.py and, ONLY if that backtest passes and Wyatt says go, a future
paper bot, so the test and the bot always use exactly the same rules (like rules/signals.py).

The idea comes from @realkevjames' "Flow Bot" TikTok: big, unusual call buying can come before a stock moves.
His bot follows paid Bullflow alerts and grades each one with machine-learning models that, by his own comments,
he built on the same 18 months his video replays. Ours is free, and it's tested the honest way:
  1. SCANNER  finds unusual call buying in Alpaca's daily option bars: one contract trading 5x its usual volume,
              $250k+ of premium, the option up on the day, 7-60 days to expiry, strike 0-15% above the stock.
  2. GRADER   gives each alert a 0-1 grade from 7 facts about it. Which way each fact counts is learned ONLY
              from the tune window; the check and locked windows never touch it.
  3. FILTER   only while SPY is above its 200-day average (the stock bot's market filter); one trade per stock
              at a time; at most 8 trades open.
  4. SIZER    $2,500 of premium per trade (the video's size).
  5. EXECUTOR buys the call at the next morning's open and pays 3% extra for the spread.
  6. EXIT MGR -40% stop, +100% profit cap, a give-back exit once it has closed up 50%+, a 10-day limit, and out
              5 days before expiry. Every sell also pays 3% for the spread.
Every setting below was fixed on 2026-12-08 BEFORE any result was seen. Don't change them after looking.
"""
import datetime as dt
import math

import numpy as np

SCAN = dict(dte_min=7, dte_max=60, otm_min=0.0, otm_max=0.15, min_price=0.50, min_vol=500,
            min_premium=250_000.0, vol_mult=5.0, avg_days=10, min_avg=20.0, min_hist=3, repeat_days=5)
EXITS = dict(stop=0.40, cap=1.00, trail_start=0.50, giveback=0.50, max_days=10, exit_dte=5, cost=0.03)
BUDGET = 2500.0
MAX_OPEN = 8
START_EQUITY = 100_000.0
MARKET_SMA = 200
TREND_SMA = 20
FEATURES = ("premium", "vol_mult", "repeat", "otm", "dte", "trend", "opt_move")
FEATURE_NAMES = {"premium": "premium size", "vol_mult": "volume vs normal", "repeat": "repeat alerts",
                 "otm": "how far out of the money", "dte": "days to expiry", "trend": "stock vs 20-day average",
                 "opt_move": "option's move that day"}


# ---------------------------------------------------------------- contracts
def occ_parse(sym):
    """'NVDA250117C00150000' -> ('NVDA', date(2025,1,17), 'C', 150.0). Raises ValueError if malformed."""
    if len(sym) < 16 or sym[-9] not in "CP":
        raise ValueError(f"not an OCC option symbol: {sym}")
    root, ymd, cp, k = sym[:-15], sym[-15:-9], sym[-9], sym[-8:]
    return root, dt.date(2000 + int(ymd[:2]), int(ymd[2:4]), int(ymd[4:])), cp, int(k) / 1000.0


def occ_symbol(root, expiry, strike, cp="C"):
    return f"{root}{expiry:%y%m%d}{cp}{int(round(strike * 1000)):08d}"


def dense(cal, days, o, h, l, c, v, vw=None):
    """One contract's bars -> arrays on the trading calendar from its first to its last bar.
    cal: sorted np.datetime64[D] trading days. days: the bars' dates. Days it didn't trade have v=0 and NaN prices.
    Returns dict(p0=first calendar position, o,h,l,c,v,vw) or None if no bar is on the calendar."""
    days = np.asarray(days, dtype="datetime64[D]")
    pos = np.searchsorted(cal, days)
    ok = (pos < len(cal)) & (cal[np.minimum(pos, len(cal) - 1)] == days)
    if not ok.any():
        return None
    pos = pos[ok]
    p0, n = int(pos.min()), int(pos.max() - pos.min() + 1)
    out = {"p0": p0}
    for name, arr in (("o", o), ("h", h), ("l", l), ("c", c), ("vw", vw if vw is not None else c)):
        a = np.full(n, np.nan)
        a[pos - p0] = np.asarray(arr, dtype=float)[ok]
        out[name] = a
    vv = np.zeros(n)
    vv[pos - p0] = np.nan_to_num(np.asarray(v, dtype=float)[ok])
    out["v"] = vv
    return out


def ffill(a):
    """Forward-fill NaNs (leading NaNs stay NaN)."""
    a = np.asarray(a, dtype=float)
    idx = np.where(~np.isnan(a), np.arange(len(a)), 0)
    np.maximum.accumulate(idx, out=idx)
    out = a[idx]
    out[: np.argmax(~np.isnan(a)) if (~np.isnan(a)).any() else len(a)] = np.nan
    return out


# ---------------------------------------------------------------- 1. scanner
def scan_contract(D, cal, expiry, strike, stock_raw, s=SCAN):
    """Alert days for ONE call contract. D: dense() arrays. stock_raw: the stock's unadjusted close on the full
    calendar (strikes are in unadjusted dollars). Each day uses only that day and earlier days.
    Returns a list of dicts (one per alert day) with the raw facts the grader uses."""
    n = len(D["v"])
    if n == 0:
        return []
    p0 = D["p0"]
    v, c = D["v"], D["c"]
    i = np.arange(n)
    cs = np.concatenate([[0.0], np.cumsum(v)])
    lo = np.maximum(0, i - s["avg_days"])
    cnt = i - lo
    with np.errstate(invalid="ignore", divide="ignore"):
        avg = (cs[i] - cs[lo]) / np.where(cnt > 0, cnt, np.nan)       # volume on the 10 days BEFORE today
    avg[cnt < s["min_hist"]] = np.nan
    prev = np.concatenate([[np.nan], ffill(c)[:-1]])                   # last traded close before today
    days = cal[p0:p0 + n]
    dte = (np.datetime64(expiry, "D") - days).astype(int)
    spot = stock_raw[p0:p0 + n]
    with np.errstate(invalid="ignore", divide="ignore"):
        otm = strike / spot - 1
        base = np.maximum(avg, s["min_avg"])
        mult = v / base
        move = c / prev - 1
    vw = np.where(np.isnan(D["vw"]), c, D["vw"])
    prem = v * vw * 100
    ok = ((dte >= s["dte_min"]) & (dte <= s["dte_max"]) & (otm >= s["otm_min"]) & (otm <= s["otm_max"])
          & (c >= s["min_price"]) & (v >= s["min_vol"]) & (prem >= s["min_premium"]) & (mult >= s["vol_mult"])
          & (move > 0))
    ok &= ~np.isnan(avg) & ~np.isnan(otm)
    return [{"pos": int(p0 + k), "close": float(c[k]), "vol": float(v[k]), "avg_vol": float(avg[k]),
             "premium": float(prem[k]), "vol_mult": float(mult[k]), "otm": float(otm[k]), "dte": int(dte[k]),
             "opt_move": float(move[k])} for k in np.flatnonzero(ok)]


def sma(a, n):
    """Simple moving average over the last n values (NaN until n values exist), on a 1-D array."""
    a = np.asarray(a, dtype=float)
    out = np.full(len(a), np.nan)
    if len(a) >= n:
        cs = np.concatenate([[0.0], np.cumsum(np.nan_to_num(a))])
        nn = np.concatenate([[0], np.cumsum(np.isnan(a))])
        win = cs[n:] - cs[:-n]
        bad = (nn[n:] - nn[:-n]) > 0
        out[n - 1:] = np.where(bad, np.nan, win / n)
    return out


def add_context(alerts, stock_adj, spy_adj, s=SCAN):
    """Adds 'repeat' (days this stock alerted under scan s in the last 5 trading days, today included), 'trend'
    (stock vs its 20-day average) and 'market_ok' (SPY above its 200-day average) to one stock's alerts, in place.
    Uses only data up to each alert day."""
    trend_ma = sma(stock_adj, TREND_SMA)
    spy_ma = sma(spy_adj, MARKET_SMA)
    alert_days = sorted({a["pos"] for a in alerts if passes(a, s)})
    for a in alerts:
        p = a["pos"]
        a["repeat"] = sum(1 for d in alert_days if p - s["repeat_days"] < d <= p)
        a["trend"] = float(stock_adj[p] / trend_ma[p] - 1) if not np.isnan(trend_ma[p]) else 0.0
        a["market_ok"] = bool(spy_adj[p] > spy_ma[p]) if not np.isnan(spy_ma[p]) else False
    return alerts


def passes(a, s):
    """Does a (loosely scanned) alert pass a stricter scan setting?"""
    return a["premium"] >= s["min_premium"] and a["vol_mult"] >= s["vol_mult"]


# ---------------------------------------------------------------- 6. exit manager (and 5. executor)
def simulate(D, cal, entry_pos, expiry, e=EXITS):
    """One trade in one contract, on daily bars. Buys at the open on calendar day entry_pos (the trading day after
    the alert); no trade in the contract that morning = no fill (returns None).
    Each day: gap through the stop/cap -> sell at the open; else low hits the stop -> sell at the stop; else high
    hits the cap -> sell at the cap (if both, the stop is assumed first); else close-based give-back, 10-day limit,
    5-days-to-expiry exit. A contract that stops trading is sold at its last close ("DATA").
    Returns dict(entry_pos, exit_pos, buy, sell, ret, why, marks) where marks = [(pos, value change vs buy)]."""
    p0, n = D["p0"], len(D["v"])
    k0 = entry_pos - p0
    if k0 < 0 or k0 >= n or np.isnan(D["o"][k0]) or D["o"][k0] <= 0:
        return None
    cost = e["cost"]
    buy = D["o"][k0] * (1 + cost)
    stop_px, cap_px = buy * (1 - e["stop"]), buy * (1 + e["cap"])
    peak, last_k, marks = None, None, []
    exp = np.datetime64(expiry, "D")
    for k in range(k0, n):
        o, h, l, c = D["o"][k], D["h"][k], D["l"][k], D["c"][k]
        held = k - k0 + 1                                       # trading days held, entry day = 1
        if np.isnan(c):
            continue
        last_k = k
        sell = why = None
        if k > k0 and not np.isnan(o) and o <= stop_px:
            sell, why = o, "STOP"
        elif k > k0 and not np.isnan(o) and o >= cap_px:
            sell, why = o, "CAP"
        elif not np.isnan(l) and l <= stop_px:
            sell, why = stop_px, "STOP"
        elif not np.isnan(h) and h >= cap_px:
            sell, why = cap_px, "CAP"
        else:
            peak = c if peak is None else max(peak, c)
            best, now = peak / buy - 1, c / buy - 1
            if best >= e["trail_start"] and now <= best * (1 - e["giveback"]):
                sell, why = c, "GIVEBK"
            elif held >= e["max_days"]:
                sell, why = c, "TIME"
            elif int((exp - cal[p0 + k]).astype(int)) <= e["exit_dte"]:
                sell, why = c, "EXPIRY"
        if sell is not None:
            fill = sell * (1 - cost)
            marks.append((p0 + k, fill / buy - 1))
            return {"entry_pos": int(entry_pos), "exit_pos": int(p0 + k), "buy": float(buy), "sell": float(fill),
                    "ret": float(fill / buy - 1), "why": why, "marks": marks}
        marks.append((p0 + k, float(c / buy - 1)))
    if last_k is None:
        return None
    fill = D["c"][last_k] * (1 - cost)
    return {"entry_pos": int(entry_pos), "exit_pos": int(p0 + last_k), "buy": float(buy), "sell": float(fill),
            "ret": float(fill / buy - 1), "why": "DATA", "marks": marks[:-1] + [(p0 + last_k, fill / buy - 1)]}


# ---------------------------------------------------------------- 2. grader
def _spearman(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 10 or np.std(x) == 0 or np.std(y) == 0:
        return 0.0
    rx = np.argsort(np.argsort(x)).astype(float)
    ry = np.argsort(np.argsort(y)).astype(float)
    r = np.corrcoef(rx, ry)[0, 1]
    return 0.0 if np.isnan(r) else float(r)


def fit_grader(tune_alerts, min_abs=0.02):
    """Learns, from TUNE-window alerts only, which way each fact counts (does more premium go with better trades?).
    tune_alerts: dicts with the FEATURES and 'ret' (the trade's result with the default exits).
    Returns {feature: {"ref": sorted tune values, "sign": +1/-1/0, "rho": correlation}}."""
    model = {}
    rets = [a["ret"] for a in tune_alerts]
    for f in FEATURES:
        vals = [a[f] for a in tune_alerts]
        rho = _spearman(vals, rets)
        model[f] = {"ref": np.sort(np.asarray(vals, float)), "sign": 0 if abs(rho) < min_abs else (1 if rho > 0 else -1),
                    "rho": round(rho, 3)}
    return model


def grade(a, model):
    """0-1 grade: the average of the alert's tune-window percentile on each fact that counts, flipped for facts
    where lower was better. 0.5 if no fact counts."""
    parts = []
    for f, m in model.items():
        if not m["sign"] or len(m["ref"]) == 0:
            continue
        pct = np.searchsorted(m["ref"], a[f], side="right") / len(m["ref"])
        parts.append(pct if m["sign"] > 0 else 1 - pct)
    return float(np.mean(parts)) if parts else 0.5


# ---------------------------------------------------------------- 3./4. filter + sizer: the account
def run_account(cands, cal, budget=BUDGET, max_open=MAX_OPEN, start=START_EQUITY, key="grade", log=None,
                equity=True):
    """Walks the alert days in order. Each evening it takes that day's candidates best-first (by key) while a slot is
    free and the stock has no open trade. cands: dicts with 'ticker', 'pos' (alert day), key, and 'trade' (a
    simulate() result or None = no fill). Returns (taken, skipped_full, equity) where equity is a daily array on
    cal (mark-to-market, starting at `start`; None if equity=False) and each taken dict gets 'pnl' = budget x ret.
    log: optional list that gets (candidate's 'alert' or the candidate, "BUY" / "HOLDING" / "FULL")."""
    by_day = {}
    for c in cands:
        if c.get("trade"):
            by_day.setdefault(c["pos"], []).append(c)
    taken, skipped, open_ = [], 0, []
    for p in sorted(by_day):
        open_ = [t for t in open_ if t["trade"]["exit_pos"] > p]          # trades that closed by tonight are gone
        held = {t["ticker"] for t in open_}
        for c in sorted(by_day[p], key=lambda c: -c[key]):
            status = "BUY"
            if c["ticker"] in held:
                status = "HOLDING"
            elif len(open_) >= max_open:
                status = "FULL"
                skipped += 1
            if log is not None:
                log.append((c.get("alert", c), status))
            if status != "BUY":
                continue
            c = dict(c, pnl=budget * c["trade"]["ret"])
            taken.append(c)
            open_.append(c)
            held.add(c["ticker"])
    eq = equity_curve(taken, len(cal), budget, start) if equity else None
    return taken, skipped, eq


def equity_curve(taken, n, budget=BUDGET, start=START_EQUITY):
    """Daily account value: start + closed trades' P&L + open trades marked at their last traded close."""
    delta = np.zeros(n)
    for t in taken:
        prev = 0.0
        for pos, val in t["trade"]["marks"]:
            if pos < n:
                delta[pos] += budget * (val - prev)
            prev = val
    return start + np.cumsum(delta)


# ---------------------------------------------------------------- scoring
def trade_stats(rets, budget=BUDGET):
    rets = np.asarray(rets, float)
    if len(rets) == 0:
        return {"n": 0, "wins": 0, "losses": 0, "win": 0.0, "avg": 0.0, "pf": 0.0, "total": 0.0}
    g, b = rets[rets > 0].sum(), -rets[rets <= 0].sum()
    return {"n": int(len(rets)), "wins": int((rets > 0).sum()), "losses": int((rets <= 0).sum()),
            "win": float((rets > 0).mean()), "avg": float(rets.mean()),
            "pf": float(g / b) if b > 0 else (math.inf if g > 0 else 0.0), "total": float(budget * rets.sum())}


def max_drop(eq):
    eq = np.asarray(eq, float)
    if len(eq) == 0:
        return 0.0
    return float((eq / np.maximum.accumulate(eq) - 1).min())
