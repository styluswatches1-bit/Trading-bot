# Backtest f1 - HOMEMADE OPTIONS FLOW (the "Flow Bot" TikTok idea), Dec 8, 2026
# Runs on GitHub (Actions -> flow-backtest-f1). RESEARCH ONLY: it never trades. It only READS data from Alpaca
# (free plan) with the repo's ALPACA_API_KEY / ALPACA_SECRET_KEY secrets; every request is a GET.
# Offline run on fake data (for testing the code):  BT_SYNTHETIC=1 python research/backtest_f1_options_flow.py
#
# The rules live in flow/signals.py (scanner, grader, filter, sizer, executor, exit manager), so a future paper bot
# would use exactly the same code. What this script does, in order (every step prints PASS/FAIL):
#   1. Checks the BACKTESTER on fake option prices: finds a planted edge, finds nothing in pure noise (just the
#      costs), catches a scanner that peeks at tomorrow, and the real scanner passes the same look-ahead guard.
#   2. Data: 30 big stocks + SPY. Daily stock bars since 2023, daily option bars since Feb 2024 (all Alpaca has).
#   3. Scanner -> alerts. Grader learned on TUNE only. Candidates: every alert, or grade >= 0.5 / 0.6 / 0.7.
#   4. Funnel (bars fixed before running): TUNE profit after costs, 30+ trades, profit factor >= 1.3 -> beats
#      RANDOM calls (same stock, similar strike and expiry, random day, same exits) -> neighbors -> double costs ->
#      CHECK window -> ONE locked test, only if everything before it passed.
#   5. Writes research/results/flow_f1_replay.json for the Flow screen (docs/flow.html).
#
# Windows: TUNE Mar 2024-Mar 2025 (every choice is made here), CHECK Apr-Dec 2025, LOCKED Jan 2026-now.
# Universe: 30 big stocks that were already among the most traded (stock and options) in early 2024, picked by
# size and trading, not by how they did later. Honest caveat: a list written in Dec 2026 can't fully escape
# hindsight, and Alpaca's option data starts in Feb 2024, so this is under 3 years in one mostly-rising market.

import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from flow import signals as fs  # noqa: E402

SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
OUT_JSON = (pathlib.Path(os.environ.get("FLOW_REPLAY_OUT", "/tmp/flow_f1_replay_synthetic.json")) if SYNTHETIC
            else ROOT / "research" / "results" / "flow_f1_replay.json")   # fake-data runs never touch the real file

# ============================================================
# 0. Settings (fixed 2026-12-08, before any result was seen)
TICKERS = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "TSLA", "AMD", "NFLX", "AVGO",
           "INTC", "MU", "PLTR", "COIN", "BA", "DIS", "JPM", "BAC", "XOM", "UBER",
           "PYPL", "CRM", "ORCL", "QCOM", "BABA", "SHOP", "SOFI", "NIO", "WMT", "MARA"]
STOCK_START = "2023-01-01"            # a year of warm-up for SPY's 200-day average
OPT_START = dt.date(2024, 2, 1)       # Alpaca has option data since Feb 2024
TUNE = (dt.date(2024, 3, 1), dt.date(2025, 3, 31))
CHECK = (dt.date(2025, 4, 1), dt.date(2025, 12, 31))
LOCKED = (dt.date(2026, 1, 1), dt.date(2100, 1, 1))
LOOSE = dict(fs.SCAN, vol_mult=3.0, min_premium=100_000.0)       # widest scan, so neighbors can be tested
EXIT_VARIANTS = {"base": fs.EXITS,
                 "stop30": dict(fs.EXITS, stop=0.30), "stop50": dict(fs.EXITS, stop=0.50),
                 "cap75": dict(fs.EXITS, cap=0.75), "cap150": dict(fs.EXITS, cap=1.50),
                 "days5": dict(fs.EXITS, max_days=5), "days15": dict(fs.EXITS, max_days=15),
                 "cost6": dict(fs.EXITS, cost=0.06)}
SCAN_SETTINGS = [fs.SCAN, dict(fs.SCAN, vol_mult=3.0), dict(fs.SCAN, vol_mult=8.0),
                 dict(fs.SCAN, min_premium=100_000.0), dict(fs.SCAN, min_premium=500_000.0)]
CANDIDATES = [("every alert", None), ("grade >= 0.5", 0.5), ("grade >= 0.6", 0.6), ("grade >= 0.7", 0.7)]
MIN_TUNE_TRADES, MIN_CHECK_TRADES = 30, 15
MIN_PF_TUNE, MIN_PF_LATER = 1.3, 1.2
NEIGHBOR_SHARE = 0.75
SEED = 8
SETTINGS_FP = hashlib.sha1(json.dumps([TICKERS, fs.SCAN, fs.EXITS, fs.BUDGET, fs.MAX_OPEN, [str(d) for d in TUNE + CHECK + LOCKED],
                                       CANDIDATES, MIN_PF_TUNE, MIN_PF_LATER], sort_keys=True, default=str).encode()).hexdigest()[:10]


def window_of(day):
    for name, (a, b) in (("tune", TUNE), ("check", CHECK), ("locked", LOCKED)):
        if a <= day <= b:
            return name
    return None


def pct(x):
    return f"{x:+.1%}"


# ============================================================
# 1. Data (Alpaca, GET only)
DATA_URL = "https://data.alpaca.markets"
PAPER_URL = "https://paper-api.alpaca.markets"


class Alpaca:
    MIN_GAP = 60 / 180                 # stay under the free plan's 200 requests a minute

    def __init__(self):
        import requests
        key, sec = os.environ.get("ALPACA_API_KEY", ""), os.environ.get("ALPACA_SECRET_KEY", "")
        if not (key and sec):
            raise SystemExit("missing ALPACA_API_KEY / ALPACA_SECRET_KEY (repo secrets) - nothing to do")
        self.s = requests.Session()
        self.s.headers.update({"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec})
        self.calls, self.t = 0, 0.0
        self.stock_feed, self.opt_feed = "sip", None

    def get(self, url, params):
        assert url.startswith(DATA_URL) or url.startswith(PAPER_URL), "Alpaca data/paper only"
        for attempt in range(7):
            wait = self.MIN_GAP - (time.time() - self.t)
            if wait > 0:
                time.sleep(wait)
            try:
                r = self.s.get(url, params=params, timeout=60)
            except Exception as e:  # noqa: BLE001 - network hiccup: retry
                time.sleep(2 ** attempt)
                last = str(e)
                continue
            self.t = time.time()
            self.calls += 1
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 ** attempt + 1)
                last = f"{r.status_code}"
                continue
            if r.status_code >= 400:
                raise RuntimeError(f"{r.status_code} {url.split('.markets')[1]}: {r.text[:200]}")
            return r.json()
        raise RuntimeError(f"gave up after retries ({last})")

    def pages(self, url, params):
        token = None
        while True:
            p = dict(params, page_token=token) if token else params
            j = self.get(url, p)
            yield j
            token = j.get("next_page_token")
            if not token:
                return

    def stock_closes(self, symbols, start, end, adjustment):
        out = {s: {} for s in symbols}
        params = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start, "end": end,
                  "adjustment": adjustment, "feed": self.stock_feed, "limit": 10000}
        try:
            pages = list(self.pages(f"{DATA_URL}/v2/stocks/bars", params))
        except RuntimeError as e:
            if self.stock_feed == "sip" and ("403" in str(e) or "subscription" in str(e).lower()):
                self.stock_feed = "iex"
                return self.stock_closes(symbols, start, end, adjustment)
            raise
        for j in pages:
            for sym, bars in (j.get("bars") or {}).items():
                for b in bars:
                    out[sym][b["t"][:10]] = float(b["c"])
        return out

    def contracts(self, ticker, exp_gte, exp_lte, k_lo, k_hi, status):
        params = {"underlying_symbols": ticker, "type": "call", "status": status,
                  "expiration_date_gte": exp_gte.isoformat(), "expiration_date_lte": exp_lte.isoformat(),
                  "strike_price_gte": f"{k_lo:.2f}", "strike_price_lte": f"{k_hi:.2f}", "limit": 10000}
        out = []
        for j in self.pages(f"{PAPER_URL}/v2/options/contracts", params):
            for c in j.get("option_contracts") or []:
                out.append(c["symbol"])
        return out

    def option_bars(self, symbols, start, end):
        params = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start.isoformat(),
                  "end": end.isoformat(), "limit": 10000, "sort": "asc"}
        if self.opt_feed:
            params["feed"] = self.opt_feed
        out = {}
        try:
            for j in self.pages(f"{DATA_URL}/v1beta1/options/bars", params):
                for sym, bars in (j.get("bars") or {}).items():
                    out.setdefault(sym, []).extend(bars)
        except RuntimeError as e:
            if not self.opt_feed and ("403" in str(e) or "subscription" in str(e).lower() or "feed" in str(e).lower()):
                self.opt_feed = "indicative"
                print("  option bars: full feed not allowed on this plan -> using Alpaca's free 'indicative' feed")
                return self.option_bars(symbols, start, end)
            raise
        return out


def quarters(start, end):
    q = dt.date(start.year, 3 * ((start.month - 1) // 3) + 1, 1)
    while q <= end:
        nxt = dt.date(q.year + (q.month + 2) // 12, (q.month + 2) % 12 + 1, 1)
        yield max(q, start), nxt - dt.timedelta(days=1)
        q = nxt


def grid_symbols(ticker, cal, q0, q1, lo, hi):
    """Fallback when Alpaca won't list a quarter's expired contracts: build symbols for every Friday (Thursday when
    Friday is a holiday) and a strike grid. Ones that never existed simply return no bars."""
    days = set(cal.astype("datetime64[D]").astype(object))
    out, d = [], q0
    while d <= q1:
        if d.weekday() == 4:
            e = d if d in days else d - dt.timedelta(days=1)
            mid = (lo + hi) / 2
            steps = [0.5, 1.0] if mid < 25 else [1.0, 2.5] if mid < 300 else [5.0]
            ks = sorted({round(k * st, 2) for st in steps for k in range(int(lo / st), int(hi / st) + 2)})
            out += [fs.occ_symbol(ticker, e, k) for k in ks if lo <= k <= hi]
        d += dt.timedelta(days=1)
    return out


def load_ticker(api, ticker, cal, raw, today):
    """All call contracts that could ever alert, and their daily bars -> {symbol: dense arrays}."""
    syms, fallback_q = set(), 0
    for q0, q1 in quarters(OPT_START, today + dt.timedelta(days=fs.SCAN["dte_max"] + 7)):
        a = np.searchsorted(cal, np.datetime64(q0 - dt.timedelta(days=65), "D"))
        b = np.searchsorted(cal, np.datetime64(min(q1, today), "D"), side="right")
        win = raw[a:b] if b > a else raw[-20:]
        win = win[~np.isnan(win)]
        if len(win) == 0:
            continue
        lo, hi = 0.97 * float(win.min()), 1.18 * float(win.max())
        got = set()
        for status in ("inactive", "active"):
            if status == "inactive" and q0 > today:
                continue
            if status == "active" and q1 < today:
                continue
            got |= {s for s in api.contracts(ticker, q0, q1, lo, hi, status) if fs.occ_parse(s)[0] == ticker}
        if not got and q1 < today:
            got = set(grid_symbols(ticker, cal, q0, q1, lo, hi))
            fallback_q += 1
        syms |= got
    syms = sorted(syms, key=lambda s: (fs.occ_parse(s)[1], s))
    Ds, nbars, errors = {}, 0, 0
    for i in range(0, len(syms), 100):
        chunk = syms[i:i + 100]
        exps = [fs.occ_parse(s)[1] for s in chunk]
        start = max(OPT_START, min(exps) - dt.timedelta(days=fs.SCAN["dte_max"] + 15))
        end = min(max(exps), today)
        if start > end:
            continue
        try:
            got = api.option_bars(chunk, start, end)
        except RuntimeError as e:
            errors += 1
            if errors <= 3:
                print(f"    {ticker}: option bars request failed, skipped 100 contracts: {str(e)[:140]}")
            continue
        for sym, bl in got.items():
            nbars += len(bl)
            D = fs.dense(cal, [b["t"][:10] for b in bl], [b["o"] for b in bl], [b["h"] for b in bl],
                         [b["l"] for b in bl], [b["c"] for b in bl], [b["v"] for b in bl],
                         [b.get("vw", b["c"]) for b in bl])
            if D:
                Ds[sym] = D
    return Ds, {"listed": len(syms), "with_bars": len(Ds), "bars": nbars, "grid_quarters": fallback_q,
                "failed_requests": errors}


# ============================================================
# 2. Fake data (self-checks, and the whole pipeline with BT_SYNTHETIC=1)
def fake_market(seed, tickers, drift=0.0004):
    rng = np.random.default_rng(seed)
    days = np.arange(np.datetime64("2023-01-02"), np.datetime64("2026-12-05"))
    days = days[np.is_busday(days)]
    closes = {}
    for t in list(tickers) + ["SPY"]:
        closes[t] = 100 * np.exp(np.cumsum(rng.normal(drift, 0.018, len(days))))
    return days, closes


def fake_contracts(rng, cal, spot, ticker, edge, n_contracts=160, plant_rate=0.04):
    """Call prices that are a fair coin flip (a random walk whose average price stays flat), with ordinary volume.
    Planted days are picked among days the option happened to close up, and get 12x volume.
    edge=True: after a planted day the option rises ~5% a day for 5 days. edge=False: the spike means nothing."""
    Ds = {}
    first = int(np.searchsorted(cal, np.datetime64(OPT_START, "D")))
    sig = 0.07
    for j in range(n_contracts):
        p_list = int(rng.integers(first, len(cal) - 70))
        life = int(rng.integers(35, 70))
        p_exp = min(len(cal) - 1, p_list + life)
        expiry = cal[p_exp].astype(object)
        k = float(spot[p_list] * rng.uniform(1.0, 1.12))
        n = p_exp - p_list + 1
        logp = np.log(rng.uniform(1.0, 4.0)) + np.cumsum(rng.normal(-sig ** 2 / 2, sig, n))
        vol = rng.lognormal(math.log(150), 0.4, n)
        up = np.r_[False, np.diff(logp) > 0]
        plant = (rng.random(n) < 2 * plant_rate) & up
        plant[:12] = False
        plant[-8:] = False
        for i in np.flatnonzero(plant):
            vol[i] = vol[max(0, i - 10):i].mean() * 12 + 2000
            if edge:
                for d in range(1, 6):
                    if i + d < n:
                        logp[i + d:] += 0.05
        c = np.exp(logp)
        o = c * np.exp(rng.normal(0, 0.02, n))
        h = np.maximum(o, c) * np.exp(np.abs(rng.normal(0, 0.03, n)))
        l = np.minimum(o, c) * np.exp(-np.abs(rng.normal(0, 0.03, n)))
        sym = fs.occ_symbol(ticker, expiry, round(k, 1))
        Ds[sym] = fs.dense(cal, cal[p_list:p_exp + 1], o, h, l, c, vol, c)
    return Ds


def scan_all(Ds, cal, raw, ticker, s):
    out = []
    for sym, D in Ds.items():
        _, exp, _, k = fs.occ_parse(sym)
        for a in fs.scan_contract(D, cal, exp, k, raw, s):
            a.update(ticker=ticker, sym=sym, expiry=exp, strike=k)
            out.append(a)
    return out


def lookahead_guard(scan_fn, Ds, cal, raw, n_checks=40, seed=1):
    """Re-scan contracts with every day after a random cut-off removed. If any alert on the cut-off day appears or
    disappears, the scanner used days that hadn't happened yet -> raise."""
    rng = np.random.default_rng(seed)
    syms = list(Ds)
    for _ in range(n_checks):
        sym = syms[int(rng.integers(len(syms)))]
        D = Ds[sym]
        n = len(D["v"])
        if n < 3:
            continue
        k = int(rng.integers(1, n - 1))
        cut = {key: (val[:k + 1] if key != "p0" else val) for key, val in D.items()}
        full = {a["pos"] for a in scan_fn(D, sym) if a["pos"] == D["p0"] + k}
        part = {a["pos"] for a in scan_fn(cut, sym) if a["pos"] == D["p0"] + k}
        if full != part:
            raise AssertionError(f"look-ahead: {sym} on {cal[D['p0'] + k]} changes when later days are removed")
    return True


def cheat_scan(D, cal, expiry, strike, raw, s=fs.SCAN):
    """A cheater: the same scanner, but it only alerts if TOMORROW's close is higher. Must be caught."""
    hits = fs.scan_contract(D, cal, expiry, strike, raw, s)
    c = D["c"]
    return [a for a in hits if a["pos"] - D["p0"] + 1 < len(c) and c[a["pos"] - D["p0"] + 1] > c[a["pos"] - D["p0"]]]


print("=" * 60 + f"\nBacktest f1: homemade options flow   (settings {SETTINGS_FP}{', SYNTHETIC DATA' if SYNTHETIC else ''})\n" + "=" * 60)
print("\n=== STEP 1: CHECK THE BACKTESTER (fake option prices) ===")
checks = {}
fcal, fcl = fake_market(3, ["ZZZ"])
for name, edge, lo, hi in [("planted edge", True, 0.05, 0.60), ("pure noise", False, -0.12, -0.01)]:
    rets = []
    for seed in range(8):
        Ds = fake_contracts(np.random.default_rng(100 + seed), fcal, fcl["ZZZ"], "ZZZ", edge)
        for a in scan_all(Ds, fcal, fcl["ZZZ"], "ZZZ", fs.SCAN):
            t = fs.simulate(Ds[a["sym"]], fcal, a["pos"] + 1, a["expiry"])
            if t:
                rets.append(t["ret"])
    avg = float(np.mean(rets)) if rets else float("nan")
    ok = len(rets) >= 100 and lo <= avg <= hi
    checks[name] = ok
    print(f"{name:13s}: {len(rets)} trades, {pct(avg)} per trade after 3%+3% costs (pass {pct(lo)}..{pct(hi)}) ->", "PASS" if ok else "FAIL")
Ds = fake_contracts(np.random.default_rng(7), fcal, fcl["ZZZ"], "ZZZ", False)
real = lambda D, sym: fs.scan_contract(D, fcal, fs.occ_parse(sym)[1], fs.occ_parse(sym)[3], fcl["ZZZ"])  # noqa: E731
cheat = lambda D, sym: cheat_scan(D, fcal, fs.occ_parse(sym)[1], fs.occ_parse(sym)[3], fcl["ZZZ"])      # noqa: E731
try:
    lookahead_guard(cheat, Ds, fcal, fcl["ZZZ"], n_checks=400)
    checks["cheater caught"] = False
    print("cheating scanner: NOT caught -> FAIL")
except AssertionError as e:
    checks["cheater caught"] = True
    print("cheating scanner: caught by the guard -> PASS", f"({e})")
try:
    checks["real scanner passes guard (fake data)"] = lookahead_guard(real, Ds, fcal, fcl["ZZZ"], n_checks=400)
    print("real scanner on fake data: no look-ahead -> PASS")
except AssertionError as e:
    checks["real scanner passes guard (fake data)"] = False
    print("real scanner on fake data: LOOK-AHEAD FOUND -> FAIL", f"({e})")
# exit manager by hand: a buy at 1.00 (+3% cost) that drops 50% next morning must sell at the open, not the stop
cal5 = np.arange(np.datetime64("2025-01-06"), np.datetime64("2025-01-31"))
cal5 = cal5[np.is_busday(cal5)]
D5 = fs.dense(cal5, cal5[:4], [1.0, 0.5, 0.5, 0.5], [1.0, 0.5, 0.5, 0.5], [1.0, 0.5, 0.5, 0.5], [1.0, 0.5, 0.5, 0.5], [900] * 4)
t5 = fs.simulate(D5, cal5, 0, dt.date(2025, 3, 21))
checks["gap through stop sells at the open"] = bool(t5 and t5["why"] == "STOP" and abs(t5["sell"] - 0.5 * 0.97) < 1e-9)
print("gap through the stop sells at the open ->", "PASS" if checks["gap through stop sells at the open"] else "FAIL")
BACKTESTER_OK = all(checks.values())
if not BACKTESTER_OK:
    print("\n!!! The backtester failed a self-check. Results below can't be trusted.")

# ============================================================
# 3. Data + scan + simulate, one stock at a time
print("\n=== STEP 2: DATA (Alpaca, read-only) ===" if not SYNTHETIC else "\n=== STEP 2: DATA (SYNTHETIC) ===")
rng = np.random.default_rng(SEED)
today = dt.date.today() - dt.timedelta(days=1)
if SYNTHETIC:
    tickers = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
    cal, raw_cl = fake_market(SEED, tickers, drift=0.0006)
    adj_cl = raw_cl
    today = cal[-1].astype(object)
    api = None
else:
    tickers = TICKERS
    api = Alpaca()
    raw_d = api.stock_closes(tickers + ["SPY"], STOCK_START, today.isoformat(), "raw")
    adj_d = api.stock_closes(tickers + ["SPY"], STOCK_START, today.isoformat(), "split")
    cal = np.array(sorted(np.datetime64(d, "D") for d in raw_d["SPY"]))
    print(f"stock bars ({api.stock_feed} feed): {len(cal)} trading days {cal[0]} .. {cal[-1]}")

    def on_cal(d):
        a = np.array([d.get(str(x), np.nan) for x in cal.astype(str)], dtype=float)
        return fs.ffill(a)
    raw_cl = {t: on_cal(raw_d[t]) for t in tickers + ["SPY"]}
    adj_cl = {t: on_cal(adj_d[t]) for t in tickers + ["SPY"]}
cal_dates = cal.astype(object)
win_of_pos = [window_of(d) for d in cal_dates]

ALERTS, COVER = [], {}
for T in tickers:
    t0 = time.time()
    if SYNTHETIC:
        Ds = fake_contracts(rng, cal, raw_cl[T], T, edge=(T in ("AAA", "BBB")), n_contracts=220)
        cov = {"listed": len(Ds), "with_bars": len(Ds), "bars": int(sum(np.count_nonzero(D["v"]) for D in Ds.values())), "grid_quarters": 0}
    else:
        try:
            Ds, cov = load_ticker(api, T, cal, raw_cl[T], today)
        except Exception as e:  # noqa: BLE001 - one stock's data failing shouldn't kill the test
            print(f"  {T}: data error, skipped: {str(e)[:160]}")
            COVER[T] = {"error": str(e)[:160]}
            continue
    if T == tickers[0] and Ds:
        g = lambda D, sym: fs.scan_contract(D, cal, fs.occ_parse(sym)[1], fs.occ_parse(sym)[3], raw_cl[T])  # noqa: E731
        try:
            checks["real scanner passes guard (real data)"] = lookahead_guard(g, Ds, cal, raw_cl[T], n_checks=300)
        except AssertionError as e:
            checks["real scanner passes guard (real data)"] = False
            print(f"  LOOK-AHEAD FOUND on real data -> FAIL ({e})")
    alerts = fs.add_context(scan_all(Ds, cal, raw_cl[T], T, LOOSE), adj_cl[T], adj_cl["SPY"])
    # keep, per day, only the contracts some scan setting would pick (biggest premium that passes it)
    by_day, keep_ids = {}, set()
    for a in alerts:
        by_day.setdefault(a["pos"], []).append(a)
    for lst in by_day.values():
        for s in SCAN_SETTINGS:
            ok = [a for a in lst if fs.passes(a, s)]
            if ok:
                keep_ids.add(id(max(ok, key=lambda a: a["premium"])))
    alerts = [a for a in alerts if id(a) in keep_ids]
    # random-call pool: every (day, contract) that traded and fits the scanner's strike/expiry/price limits
    pool_days = {}
    for sym, D in Ds.items():
        _, exp, _, k = fs.occ_parse(sym)
        pos = D["p0"] + np.arange(len(D["v"]))
        dte = (np.datetime64(exp, "D") - cal[pos]).astype(int)
        with np.errstate(invalid="ignore", divide="ignore"):
            otm = k / raw_cl[T][pos] - 1
        ok = (D["v"] > 0) & (D["c"] >= fs.SCAN["min_price"]) & (dte >= fs.SCAN["dte_min"]) & (dte <= fs.SCAN["dte_max"]) \
            & (otm >= fs.SCAN["otm_min"]) & (otm <= fs.SCAN["otm_max"])
        for p, d_, o_ in zip(pos[ok], dte[ok], otm[ok]):
            pool_days.setdefault(int(p), []).append((sym, int(d_), float(o_)))
    win_days = {}
    for p in sorted(pool_days):
        win_days.setdefault(win_of_pos[p], []).append(p)
    keep = []
    for a in alerts:
        a["window"] = win_of_pos[a["pos"]]
        if a["window"] is None or a["pos"] + 1 >= len(cal):
            continue
        D = Ds[a["sym"]]
        a["trades"] = {}
        for name, ev in EXIT_VARIANTS.items():
            tr = fs.simulate(D, cal, a["pos"] + 1, a["expiry"], ev)
            if tr and name != "base":
                tr.pop("marks")                      # only the base exits need a day-by-day account curve
            a["trades"][name] = tr
        a["twin"] = None
        days = win_days.get(a["window"], [])
        if fs.passes(a, fs.SCAN) and days:
            for _ in range(25):
                p = days[int(rng.integers(len(days)))]
                if abs(p - a["pos"]) <= 5:
                    continue
                best = min(pool_days[p], key=lambda x: abs(x[1] - a["dte"]) / 30 + abs(x[2] - a["otm"]) / 0.05)
                tw = fs.simulate(Ds[best[0]], cal, p + 1, fs.occ_parse(best[0])[1])
                if tw:
                    a["twin"] = {"ret": tw["ret"], "sym": best[0], "pos": p}
                    break
        keep.append(a)
    ALERTS += keep
    cov["alerts"] = sum(1 for a in keep if fs.passes(a, fs.SCAN))
    COVER[T] = cov
    first = min((D["p0"] for D in Ds.values()), default=None)
    print(f"  {T:5s}: {cov['listed']:5d} contracts, {cov['with_bars']:5d} with bars, {cov['bars']:7d} bars"
          f"{', first ' + str(cal[first]) if first is not None else ''}"
          f"{', ' + str(cov['grid_quarters']) + ' quarters from the symbol grid' if cov['grid_quarters'] else ''}"
          f" -> {cov['alerts']} alerts ({time.time() - t0:.0f}s)")
    del Ds, pool_days, win_days

total_bars = sum(c.get("bars", 0) for c in COVER.values())
DATA_OK = total_bars > 10_000 and sum(c.get("alerts", 0) for c in COVER.values()) >= 50
print(f"option bars: {total_bars:,}; alerts (default scan): {sum(c.get('alerts', 0) for c in COVER.values()):,}"
      + (f"; Alpaca requests: {api.calls:,}" if api else "") + (" -> PASS" if DATA_OK else " -> FAIL (not enough data)"))
if "real scanner passes guard (real data)" in checks:
    print("real scanner on real data: no look-ahead -> PASS")
BACKTESTER_OK = all(checks.values())

# ============================================================
# 4. Grader (TUNE only) + candidates + funnel
print("\n=== STEP 3: GRADER (learned on the TUNE window only) ===")


def dedupe(alerts):
    best = {}
    for a in alerts:
        k = (a["ticker"], a["pos"])
        if k not in best or a["premium"] > best[k]["premium"]:
            best[k] = a
    return list(best.values())


tune_fit = [dict(a, ret=a["trades"]["base"]["ret"]) for a in dedupe(
    [a for a in ALERTS if a["window"] == "tune" and fs.passes(a, fs.SCAN) and a["market_ok"] and a["trades"]["base"]])]
MODEL = fs.fit_grader(tune_fit)
for f, m in MODEL.items():
    way = {1: "higher = better", -1: "lower = better", 0: "ignored (no link)"}[m["sign"]]
    print(f"  {fs.FEATURE_NAMES[f]:26s} correlation with the trade's result {m['rho']:+.3f} -> {way}")
for a in ALERTS:
    a["grade"] = fs.grade(a, MODEL)
print(f"  learned from {len(tune_fit)} tune alerts")


def evaluate(g=None, scan=fs.SCAN, ev="base", market=True, upto=CHECK[1], log=None):
    """Runs the account on alerts up to `upto` (the LOCKED window stays unseen unless upto is past it)."""
    cands = []
    for a in dedupe([a for a in ALERTS if fs.passes(a, scan) and cal_dates[a["pos"]] <= upto]):
        why = None
        if market and not a["market_ok"]:
            why = "MARKET"
        elif g is not None and a["grade"] < g:
            why = "LOW GRADE"
        elif not a["trades"][ev]:
            why = "NO FILL"
        if why:
            if log is not None:
                log.append((a, why))
            continue
        cands.append({"ticker": a["ticker"], "pos": a["pos"], "grade": a["grade"] if g is not None else a["premium"],
                      "trade": a["trades"][ev], "alert": a})
    taken, skipped, eq = fs.run_account(cands, cal, key="grade", log=log, equity=(ev == "base"))
    out = {"taken": taken, "eq": eq, "skipped_full": skipped}
    for w, (a0, a1) in (("tune", TUNE), ("check", CHECK), ("locked", LOCKED)):
        tw = [t for t in taken if t["alert"]["window"] == w]
        st = fs.trade_stats([t["trade"]["ret"] for t in tw])
        p0 = int(np.searchsorted(cal, np.datetime64(a0, "D")))
        p1 = int(np.searchsorted(cal, np.datetime64(min(a1, upto), "D"), side="right"))
        st["max_drop"] = fs.max_drop(eq[max(p0 - 1, 0):p1]) if eq is not None and p1 > p0 else None
        st["weeks"] = max((p1 - p0) / 5, 1e-9)
        st["per_week"] = st["total"] / st["weeks"] if p1 > p0 else 0.0
        st["twin"] = fs.trade_stats([t["alert"]["twin"]["ret"] for t in tw if t["alert"].get("twin")])
        st["why"] = {}
        for t in tw:
            st["why"][t["trade"]["why"]] = st["why"].get(t["trade"]["why"], 0) + 1
        out[w] = st
    return out


def line(name, st):
    if not st["n"]:
        return f"  {name:16s}   0 trades"
    pf = "inf" if math.isinf(st["pf"]) else f"{st['pf']:.2f}"
    drop = f", worst account drop {st['max_drop']:.1%}" if st.get("max_drop") is not None else ""
    return (f"  {name:16s} {st['n']:4d} trades, win {st['win']:.0%}, avg {pct(st['avg'])}, PF {pf}, "
            f"${st['total']:+,.0f} (${st['per_week']:+,.0f}/week){drop} | "
            f"random calls: avg {pct(st['twin']['avg'])}, PF {st['twin']['pf']:.2f} ({st['twin']['n']})")


print("\n=== STEP 4: FUNNEL ===")
results = {name: evaluate(g) for name, g in CANDIDATES}
print("TUNE window (Mar 2024 - Mar 2025), every candidate:")
for name, _ in CANDIDATES:
    print(line(name, results[name]["tune"]))
eligible = [(name, g) for name, g in CANDIDATES if results[name]["tune"]["n"] >= MIN_TUNE_TRADES]
pick_name, pick_g = max(eligible, key=lambda x: results[x[0]]["tune"]["pf"]) if eligible else CANDIDATES[0]
R = results[pick_name]
print(f"picked: {pick_name} (best TUNE profit factor with {MIN_TUNE_TRADES}+ trades)")

gates = []


def gate(name, ok, detail):
    gates.append({"gate": name, "ok": bool(ok), "detail": detail})
    print(f"  {name:34s} {detail} ->", "PASS" if ok else "FAIL")
    return ok


tu = R["tune"]
gate("0. backtester self-checks", BACKTESTER_OK, ", ".join(k for k, v in checks.items() if not v) or "all passed")
gate("0. enough data", DATA_OK, f"{total_bars:,} option bars")
gate("1. tune: profit after costs", tu["total"] > 0, f"${tu['total']:+,.0f}")
gate("1. tune: enough trades", tu["n"] >= MIN_TUNE_TRADES, f"{tu['n']} (need {MIN_TUNE_TRADES})")
gate("1. tune: profit factor", tu["pf"] >= MIN_PF_TUNE, f"{tu['pf']:.2f} (need {MIN_PF_TUNE})")
gate("2. beats random calls (tune)", tu["twin"]["n"] > 0 and tu["avg"] > tu["twin"]["avg"] and tu["pf"] > tu["twin"]["pf"],
     f"avg {pct(tu['avg'])} vs {pct(tu['twin']['avg'])}, PF {tu['pf']:.2f} vs {tu['twin']['pf']:.2f}")
neigh = {f"exit {k}": evaluate(pick_g, ev=k)["tune"] for k in ("stop30", "stop50", "cap75", "cap150", "days5", "days15")}
neigh.update({"volume 3x": evaluate(pick_g, scan=dict(fs.SCAN, vol_mult=3.0))["tune"],
              "volume 8x": evaluate(pick_g, scan=dict(fs.SCAN, vol_mult=8.0))["tune"],
              "premium $100k": evaluate(pick_g, scan=dict(fs.SCAN, min_premium=100_000.0))["tune"],
              "premium $500k": evaluate(pick_g, scan=dict(fs.SCAN, min_premium=500_000.0))["tune"],
              "no market filter": evaluate(pick_g, market=False)["tune"]})
if pick_g is not None:
    for gg in (round(pick_g - 0.1, 2), round(pick_g + 0.1, 2)):
        neigh[f"grade >= {gg}"] = evaluate(gg)["tune"]
good = sum(1 for st in neigh.values() if st["total"] > 0 and st["n"] > 0)
for k, st in neigh.items():
    print("     " + line(k, st).strip())
gate("3. neighbors make money (tune)", good >= NEIGHBOR_SHARE * len(neigh), f"{good} of {len(neigh)} (need {NEIGHBOR_SHARE:.0%})")
dc = evaluate(pick_g, ev="cost6")["tune"]
gate("4. double costs (6% a side, tune)", dc["total"] > 0, f"${dc['total']:+,.0f}")
ch = R["check"]
gate("5. check window (Apr-Dec 2025)", ch["n"] >= MIN_CHECK_TRADES and ch["total"] > 0 and ch["pf"] >= MIN_PF_LATER,
     f"{ch['n']} trades, ${ch['total']:+,.0f}, PF {ch['pf']:.2f}")
earlier_ok = all(g_["ok"] for g_ in gates)
locked_run = False
if earlier_ok:
    locked_run = True
    R = evaluate(pick_g, upto=LOCKED[1])
    lk = R["locked"]
    gate("6. LOCKED (run once, 2026)", lk["n"] >= 10 and lk["total"] > 0 and lk["pf"] >= MIN_PF_LATER and lk["avg"] > lk["twin"]["avg"],
         f"{lk['n']} trades, ${lk['total']:+,.0f}, PF {lk['pf']:.2f}, avg {pct(lk['avg'])} vs random {pct(lk['twin']['avg'])}")
else:
    print("  6. LOCKED (2026)                   not run: an earlier gate failed, so 2026 stays unseen")
PASSED = locked_run and all(g_["ok"] for g_ in gates)

# ============================================================
# 5. Replay file for the Flow screen
log = []
RR = evaluate(pick_g, upto=LOCKED[1] if locked_run else CHECK[1], log=log)


def short(sym):
    root, exp, _, k = fs.occ_parse(sym)
    return f"{root} {k:g}C {exp.month}/{exp.day}/{exp:%y}"


trades = []
for t in sorted(RR["taken"], key=lambda t: t["pos"]):
    a, tr = t["alert"], t["trade"]
    trades.append({"d": str(cal[a["pos"]]), "in": str(cal[tr["entry_pos"]]), "out": str(cal[tr["exit_pos"]]),
                   "t": a["ticker"], "k": short(a["sym"]), "g": round(a["grade"], 2), "ret": round(tr["ret"], 4),
                   "pnl": round(t["pnl"], 2), "why": tr["why"], "w": a["window"], "prem": round(a["premium"]),
                   "mult": round(a["vol_mult"], 1), "rep": a["repeat"], "dte": a["dte"], "otm": round(a["otm"], 3)})
decisions = [{"d": str(cal[a["pos"]]), "t": a["ticker"], "g": round(a["grade"], 2), "s": why,
              "prem": round(a["premium"])} for a, why in log]
buys = [x for x in decisions if x["s"] == "BUY"]
rest = [x for x in decisions if x["s"] != "BUY"]
if len(rest) > 6000:                                   # keep the file small: an even sample of the passes
    rest = [rest[i] for i in np.linspace(0, len(rest) - 1, 6000).astype(int)]
decisions = sorted(buys + rest, key=lambda x: x["d"])
last_pos = int(np.searchsorted(cal, np.datetime64(LOCKED[1] if locked_run else CHECK[1], "D"), side="right")) - 1
first_pos = int(np.searchsorted(cal, np.datetime64(TUNE[0], "D")))
eq = RR["eq"]
equity = [[str(cal[p]), round(float(eq[p]), 2)] for p in range(first_pos, last_pos + 1)]
verdict = ("PASS: every gate passed, including the locked 2026 test. Next step (only with Wyatt's OK): a paper bot."
           if PASSED else "FAIL at " + next((g_["gate"] for g_ in gates if not g_["ok"]), "?") + ". No bot gets built from this.")
replay = {
    "meta": {"test": "f1 homemade options flow", "settings": SETTINGS_FP, "synthetic": SYNTHETIC,
             "run_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
             "note": "BACKTEST REPLAY of past data, not live trades. Paper research only.",
             "pick": pick_name, "grade_min": pick_g, "windows": {"tune": [str(x) for x in TUNE], "check": [str(x) for x in CHECK],
                                                                 "locked": [str(LOCKED[0]), str(cal[-1])]},
             "locked_run": locked_run, "verdict": verdict, "passed": PASSED, "gates": gates,
             "universe": tickers, "budget": fs.BUDGET, "max_open": fs.MAX_OPEN, "start_equity": fs.START_EQUITY,
             "exits": fs.EXITS, "scan": fs.SCAN,
             "grader": {f: {"name": fs.FEATURE_NAMES[f], "rho": m["rho"], "sign": m["sign"]} for f, m in MODEL.items()},
             "stats": {w: {k: v for k, v in RR[w].items()} for w in ("tune", "check", "locked") if w != "locked" or locked_run},
             "coverage": COVER},
    "trades": trades, "decisions": decisions, "equity": equity,
}


def clean(o):
    """JSON the browser can read: no Infinity/NaN, no numpy or date objects."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items() if k not in ("taken", "eq")}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return float(o) if math.isfinite(o) else None
    if isinstance(o, (bool, int, str)) or o is None:
        return o
    return str(o)


OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
OUT_JSON.write_text(json.dumps(clean(replay), separators=(",", ":")))
print(f"\nreplay file for the Flow screen: {OUT_JSON} ({len(trades)} trades, {len(decisions)} decisions)")

# ============================================================
print("\n" + "=" * 60 + "\nRESULTS TO PASTE (copy from here to the end)\n" + "=" * 60)
print(f"f1 homemade options flow, settings {SETTINGS_FP}{' (SYNTHETIC DATA - not real)' if SYNTHETIC else ''}")
print("backtester self-checks:", {k: ("PASS" if v else "FAIL") for k, v in checks.items()})
print(f"data: {len(tickers)} stocks, {total_bars:,} option bars, {sum(c.get('alerts', 0) for c in COVER.values()):,} alerts")
print(f"picked: {pick_name}")
for w in ("tune", "check") + (("locked",) if locked_run else ()):
    print(line(w.upper(), RR[w]))
    print(f"     exits: {RR[w]['why']}")
print("gates: " + " | ".join(f"{g_['gate']}: {'PASS' if g_['ok'] else 'FAIL'}" for g_ in gates))
print(("LOCKED: " + ("PASS" if PASSED else "FAIL")) if locked_run else "LOCKED: not run (an earlier gate failed)")
print("VERDICT: " + verdict)
