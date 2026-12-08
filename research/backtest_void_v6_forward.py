# VOID forward test v6 - the meme coin rules on NEW days only (after 2026-12-08 06:00 UTC), re-run each week.
# Same live-like simulator as v4 (it matched the bot's 13 live trades within 0.3 points), same point-in-time coins
# (only minutes when the live bot watched a coin while RugCheck-clean and 1+ day old, incl. coins that die later).
# Runs on GitHub Actions every Friday 4:17 PM Central, or by hand (.github/workflows/void-forward-v6.yml). Results:
# research/results/void_v6_results.md (latest), research/results/void_forward_log.md (one line per run), VOID Discord.
#
# WHY: v4 and v5 used every meme coin minute up to Dec 8, and nothing passed. New days are the only honest test left.
# WRITTEN DOWN IN ADVANCE (void/BACKTEST.md, Dec 8, before any of these days existed): DEEP+WIDE and DEEP+LONG
#   (5-minute drop of 15-35% plus the falling-knife check; sell at +80%/-30%/4h or +40%/-20%/4h).
#   PASS = 25+ trades, profit per trade after costs, better than random buys (p < 0.05), and (added Dec 8 before
#   the first run, to stop one hot week from making a false winner) profit in at least 2 separate weeks with 8+
#   trades each. Until then the verdict is "waiting". Each run also logs each week's market mood. Every other combination is shown for reference only (not used to pick).
# Limits as v4. Paper only; no bot rule changes without Wyatt.

import os, sys, time, json, subprocess, warnings, collections, traceback
from datetime import datetime, timezone
import numpy as np, requests
from numpy.lib.stride_tricks import sliding_window_view
warnings.filterwarnings("ignore")
np.seterr(all="ignore")

REPO_URL = "https://github.com/styluswatches1-bit/Trading-bot.git"
STATE_PATH = "void/state/state.json"
API = "https://api.geckoterminal.com/api/v2/networks/solana"
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
BUDGET_MIN = float(os.environ.get("BT_BUDGET_MIN", "270"))   # stop downloading after this many minutes
CACHE = os.environ.get("BT_CACHE") or ("/content/void_v6_cache" if os.path.isdir("/content") else ".cache_void_v6")
OUT_MD = os.environ.get("BT_OUT", "research/results/void_v6_results.md")
LOG_MD = os.environ.get("BT_LOG", "research/results/void_forward_log.md")
T0 = datetime(2026, 12, 8, 6, 0, tzinfo=timezone.utc).timestamp()   # new days start here (v4/v5 data ended before)
TESTED = [("DEEP", "WIDE"), ("DEEP", "LONG")]                         # written down on Dec 8, before these days
MIN_WEEKS, WEEK_TRADES = 2, 8   # stricter (Dec 8, before the first run): profit in 2+ separate weeks of 8+ trades
WEBHOOK = os.environ.get("VOID_DISCORD_WEBHOOK_URL", "").strip()

FEE, SIZE = 0.01, 50.0
COOL_MIN = 60
WATCH_MIN = 35             # a RugCheck answer counts for 35 minutes (the bot re-checks watched coins every 30)
MIN_AGE_DAYS = 1           # the bot's safety score needs a 1+ day old pool to reach 78 (void/engine.py score_coin)
LOOKBACK_MIN = 6 * 60      # price history before the first eligible minute (for 1-6 hour features)
HOLD_MAX = 240
BUSY_6H_USD = 50_000       # ALL list: $50k+ traded in the 6 hours before
ALIVE_LIQ = 50_000         # ALIVE list: pool still holds $50k+ today
IMPACT_LIQ_MIN = 50_000    # price impact uses at least this pool size (unknown at the time for coins that died)
MIN_PICK, MIN_JUDGE = 25, 25
N_RANDOM, N_RANDOM_TABLE = 300, 100
SEED = 7
SKIP = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
        "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}

# Ways to pick the buy, checked at the end of each minute. m5 / h1 = price change (%) over 5 / 60 minutes.
# knife = the live falling-knife check: at least this % above the lowest price of the last 3 minutes, and not
# lower than on the check before.
ENTRIES = {
    "LIVE":     dict(m5=(-25, -10), knife=1.5),                   # the live bot today (dip-v2)
    "NOKNIFE":  dict(m5=(-25, -10)),                              # the live bot before the knife check (dip-v1)
    "BOUNCE4":  dict(m5=(-25, -10), knife=4.0),                   # wait for a clearer bounce
    "DEEP":     dict(m5=(-35, -15), knife=1.5),                   # bigger drops only
    "SHALLOW":  dict(m5=(-10, -5), knife=1.5),                    # small drops
    "OLDCOIN":  dict(m5=(-25, -10), knife=1.5, min_age_days=7),   # only coins at least a week old
    "BUSY":     dict(m5=(-25, -10), knife=1.5, min_vol6h=500_000),  # only coins with $500k+ traded in 6 hours
    "VOLDIP":   dict(m5=(-25, -10), knife=1.5, volx=3.0),         # the drop came on 3x the usual trading
    "PULLBACK": dict(m5=(-15, -5), knife=1.5, pump1h=15),         # a dip right after a +15% hour
    "JUMP":     dict(m5=(6, 25)),                                 # the old momentum rule (price only)
    "BREAKOUT": dict(breakout=2.0, volx=3.0, max1h=50),           # new 1-hour high on 3x trading
    "TREND":    dict(h1=(10, 40), m5=(0, 25), above_avg=True),    # rising hour, above its 1-hour average
}
# Ways to sell (value = what the coins would sell for after the 1% fee, compared with the $50 paid).
EXITS = {
    "NOW":    dict(tp=40, sl=20, hold=120),                       # the live bot today
    "LONG":   dict(tp=40, sl=20, hold=240),
    "WIDE":   dict(tp=80, sl=30, hold=240),                       # let big winners run
    "TRAIL":  dict(tp=None, sl=20, hold=240, trail_on=15, trail=10),   # once +15%, sell 10% below the high
    "QTRAIL": dict(tp=None, sl=10, hold=90, trail_on=8, trail=7),      # quick: -10% stop, trail 7% after +8%
}
CURRENT = ("LIVE", "NOW")

T_BEGIN = time.time()
def minutes():
    return (time.time() - T_BEGIN) / 60

def log(*a):
    print(f"[{minutes():5.1f} min]", *a, flush=True)


# ============================================================
# 1. The bot's history

def ensure_repo():
    if os.path.exists(STATE_PATH) and os.path.isdir(".git"):
        return
    d = "/content/Trading-bot" if os.path.isdir("/content") else "Trading-bot"
    if not os.path.isdir(d):
        subprocess.run(["git", "clone", "-q", REPO_URL, d], check=True)
    else:
        subprocess.run(["git", "-C", d, "pull", "-q"], check=False)
    os.chdir(d)


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True).stdout


def rug_clean(r):
    """RugCheck answer the bot could buy on: no mint/freeze authority, holders spread, no 'danger' risk."""
    if not isinstance(r, dict) or r.get("err"):
        return False
    risks = r.get("risks") or []
    names = [str(x.get("name") or "").lower() for x in risks]
    if any(k in n for n in names for k in ("mint authority", "freeze authority", "top 10", "single holder", "high ownership")):
        return False
    return not any(x.get("level") == "danger" for x in risks)


def load_history():
    checks = collections.defaultdict(dict)            # coin -> {check time (s): clean?}
    shas = [l.split()[0] for l in git("log", "--format=%H", "--", STATE_PATH).splitlines() if l.strip()]
    for sha in shas:
        try:
            s = json.loads(git("show", f"{sha}:{STATE_PATH}"))
        except ValueError:
            continue
        for a, r in (s.get("rug") or {}).items():
            if isinstance(r, dict) and r.get("at") and a not in SKIP and float(r["at"]) / 1000 >= T0:
                checks[a][float(r["at"]) / 1000] = rug_clean(r)
    return checks, len(shas), json.load(open(STATE_PATH))


def live_trades(state):
    buys, out = {}, []
    for t in reversed(state.get("log", [])):           # the log is newest first
        if t.get("side") == "BUY" and t.get("a"):
            buys.setdefault(t["a"], []).append(t)
        elif t.get("side") == "SELL" and t.get("rule") in ("dip-v1", "dip-v2") and t.get("a") and t.get("cost"):
            b = [x for x in buys.get(t["a"], []) if x["t"] < t["t"]]
            if b:
                out.append({"a": t["a"], "sym": (t.get("sym") or "?").strip(), "rule": t["rule"],
                            "t_buy": b[-1]["t"] / 1000, "pnl": t["pnl"] / t["cost"] * 100,
                            "why": t.get("why", ""), "liq": (t.get("f") or {}).get("liq")})
    return out


# ============================================================
# 2. GeckoTerminal

_last = [0.0]
def get(path, params=None):
    """GeckoTerminal GET with a polite pace (~27 calls a minute) and retries."""
    if SYNTHETIC:
        return None
    for attempt in range(6):
        wait = 2.2 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            r = requests.get(API + path, params=params, timeout=30,
                             headers={"Accept": "application/json;version=20230302"})
            if r.status_code == 429:
                time.sleep(15 * (attempt + 1)); continue
            if r.status_code in (400, 404, 422):
                return None
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    return None


def _tok(rel, key):
    return (((rel or {}).get(key) or {}).get("data") or {}).get("id", "").replace("solana_", "")


def busy_today():
    """Coins on today's busiest / trending lists (to show the survivor effect)."""
    out = set()
    lists = [("/pools", {"page": p, "sort": "h24_volume_usd_desc"}) for p in range(1, 5)]
    lists += [("/trending_pools", {"page": p}) for p in (1, 2, 3)]
    for path, params in lists:
        for d in (get(path, params) or {}).get("data", []) or []:
            out.add(_tok(d.get("relationships"), "base_token"))
    return out


def _pool_rec(attrs, rel, addr):
    base, quote = _tok(rel, "base_token"), _tok(rel, "quote_token")
    if addr not in (base, quote) or not attrs.get("address"):
        return None
    return {"pool": attrs["address"], "side": "base" if base == addr else "quote",
            "liq": float(attrs.get("reserve_in_usd") or 0), "created": attrs.get("pool_created_at")}


def lookup_pools(addrs):
    """The pool with the most liquidity for each coin, 30 coins per call; one call per coin if that fails."""
    out = {}
    for k in range(0, len(addrs), 30):
        chunk = addrs[k:k + 30]
        js = get(f"/tokens/multi/{','.join(chunk)}", {"include": "top_pools"}) or {}
        pools = {}
        for it in js.get("included") or []:
            if it.get("type") == "pool":
                pools[str(it.get("id", "")).replace("solana_", "")] = it
        for d in js.get("data") or []:
            addr = (d.get("attributes") or {}).get("address")
            best = None
            for ref in (((d.get("relationships") or {}).get("top_pools") or {}).get("data") or []):
                it = pools.get(str(ref.get("id", "")).replace("solana_", ""))
                p = _pool_rec(it.get("attributes") or {}, it.get("relationships"), addr) if it else None
                if p and (best is None or p["liq"] > best["liq"]):
                    best = p
            if addr and best:
                out[addr] = best
        if k == 0:
            log(f"  pool lookup: first batch of 30 found {len(out)} pools")
    missing = [a for a in addrs if a not in out]
    if missing:
        log(f"  looking up {len(missing)} coins one by one")
    for n, a in enumerate(missing, 1):
        if minutes() > BUDGET_MIN * 0.4:
            log("  stopped one-by-one lookups (time budget)")
            break
        best = None
        for d in (get(f"/tokens/{a}/pools", {"page": 1}) or {}).get("data", []) or []:
            p = _pool_rec(d.get("attributes") or {}, d.get("relationships"), a)
            if p and (best is None or p["liq"] > best["liq"]):
                best = p
        if best:
            out[a] = best
        if n % 100 == 0:
            log(f"  {n}/{len(missing)} looked up one by one")
    return out


def bars_range(pool, side, t0, t1):
    """1-minute bars [ts, open, high, low, close, usd volume] between t0 and t1, oldest first."""
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, f"{pool}_{side}_{int(t0) // 3600}_{int(t1) // 3600}.json")   # end too: for re-runs
    if os.path.exists(f):
        return json.load(open(f))
    out, before = [], int(t1)
    params = {"aggregate": 1, "limit": 1000, "currency": "usd"}
    if side == "quote":
        params["token"] = "quote"
    while before > t0:
        js = get(f"/pools/{pool}/ohlcv/minute", dict(params, before_timestamp=before))
        rows = (((js or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
        if not rows:
            break
        out += rows
        before = int(min(r[0] for r in rows)) - 1
        if len(rows) < 1000:
            break
    rows = sorted({int(r[0]): [float(x) for x in r[:6]] for r in out if t0 <= r[0] <= t1 and r[4]}.values())
    json.dump(rows, open(f, "w"))
    return rows


def synthetic_bars(t0, t1, rng):
    """Fake prices with sudden drops, bounces and pumps, only to test this script."""
    t0, t1 = int(t0) // 60 * 60, int(t1) // 60 * 60
    m = max(2, (t1 - t0) // 60)
    lr = rng.normal(0, 0.006, m)
    for s in np.flatnonzero(rng.random(m) < 0.002):
        lr[s:s + 3] -= rng.uniform(0.04, 0.07)
        lr[s + 3:s + 8] += rng.uniform(-0.01, 0.025)
    for s in np.flatnonzero(rng.random(m) < 0.001):
        lr[s:s + 10] += rng.uniform(0.01, 0.03)
    c = np.exp(np.cumsum(lr))
    o = np.concatenate(([1.0], c[:-1])) * (1 + rng.normal(0, 0.002, m))
    keep = np.flatnonzero(rng.random(m) < 0.8)
    return [[t0 + 60 * i, o[i], max(o[i], c[i]), min(o[i], c[i]), c[i], float(rng.lognormal(7, 1))] for i in keep]


# ============================================================
# 3. Per-coin arrays and signals

def shift(x, k):
    out = np.full(len(x), np.nan)
    if k < len(x):
        out[k:] = x[:len(x) - k]
    return out


def densify(rows):
    """One entry per minute. A minute with no trades opens and closes at the last price."""
    r = np.array(rows, float)
    t0 = int(r[0, 0]) // 60 * 60
    n = (int(r[-1, 0]) - t0) // 60 + 1
    idx = ((r[:, 0] - t0) // 60).astype(int)
    c, o, v = np.full(n, np.nan), np.full(n, np.nan), np.zeros(n)
    c[idx], o[idx], v[idx] = r[:, 4], r[:, 1], r[:, 5]
    has = ~np.isnan(c)
    c = c[np.maximum.accumulate(np.where(has, np.arange(n), 0))]
    o = np.where(has, o, c)
    cs = np.concatenate(([0.0], np.cumsum(v)))
    i = np.arange(n)
    return {"ts": t0 + 60 * i, "o": o, "c": c, "v": v, "cs": cs,
            "vol6h": cs[i + 1] - cs[np.maximum(i - 359, 0)]}


def eligible(co):
    """Minutes (at their close) when the live bot was watching the coin, its latest RugCheck answer was
    clean, and the pool was 1+ day old."""
    d = co["d"]
    t = d["ts"] + 60
    j = np.searchsorted(co["chk_at"], t, side="right") - 1
    jj = np.clip(j, 0, None)
    ok = (j >= 0) & (t - co["chk_at"][jj] < WATCH_MIN * 60) & co["chk_clean"][jj]
    ok &= (t - co["created_ts"]) >= MIN_AGE_DAYS * 86400
    return ok


def entry_signal(co, E):
    d = co["d"]
    c, o = d["c"], d["o"]
    n = len(c)
    i = np.arange(n)
    ok = np.ones(n, bool)
    if "m5" in E:
        m5 = (c / shift(c, 5) - 1) * 100
        ok &= (m5 >= E["m5"][0]) & (m5 <= E["m5"][1])
    if "knife" in E:
        low3 = np.fmin.reduce(np.vstack([o, c, shift(o, 1), shift(c, 1), shift(o, 2), shift(c, 2)]), axis=0)
        ok &= ((c / low3 - 1) * 100 >= E["knife"]) & (c >= o)
    if "volx" in E:
        cs = d["cs"]
        vol5 = cs[i + 1] - cs[np.maximum(i - 4, 0)]
        usual = (cs[np.maximum(i - 4, 0)] - cs[np.maximum(i - 64, 0)]) / 12
        ok &= (usual > 0) & (vol5 >= E["volx"] * usual)
    if "min_vol6h" in E:
        ok &= d["vol6h"] >= E["min_vol6h"]
    if "min_age_days" in E:
        ok &= (d["ts"] + 60 - co["created_ts"]) >= E["min_age_days"] * 86400
    if "pump1h" in E:
        ok &= (shift(c, 5) / shift(c, 65) - 1) * 100 >= E["pump1h"]
    h1 = (c / shift(c, 60) - 1) * 100
    if "h1" in E:
        ok &= (h1 >= E["h1"][0]) & (h1 <= E["h1"][1])
    if "max1h" in E:
        ok &= h1 <= E["max1h"]
    if E.get("above_avg"):
        cc = np.concatenate(([0.0], np.cumsum(c)))
        ok &= c > (cc[i + 1] - cc[np.maximum(i - 59, 0)]) / np.minimum(i + 1, 60)
    if "breakout" in E:
        pm = np.full(n, np.nan)
        if n > 60:
            pm[60:] = sliding_window_view(c, 60).max(axis=1)[:n - 60]
        ok &= c >= pm * (1 + E["breakout"] / 100)
    ok[:66] = False
    ok[-1] = False
    return ok


# ============================================================
# 4. Trades

def impact(amount, liq):
    return min(0.5, amount / (liq / 2) if liq else 0.5)


def sim_trade(d, i, liq, X):
    """Buy $50 at the end of minute i. Then check every later minute's first and last price, like the live
    bot, and sell at the price seen. Returns (profit $, exit minute, reason) or None. Same math as v3."""
    c, o = d["c"], d["o"]
    n = len(c)
    if i + 1 >= n:
        return None
    eff = c[i] * (1 + impact(SIZE, liq))
    tokens = SIZE * (1 - FEE) / eff
    k = tokens * (1 - FEE) / SIZE                      # value change = k * price - 1 (as void/engine.py)
    last = min(n - 1, i + X["hold"])
    samp = np.column_stack([o[i + 1:last + 1], c[i + 1:last + 1]]).ravel()
    base_stop = (1 - X["sl"] / 100) / k
    stop = np.full(len(samp), base_stop)
    if X.get("trail_on"):
        peak = np.maximum.accumulate(np.concatenate(([c[i]], samp[:-1])))
        stop = np.where(peak >= (1 + X["trail_on"] / 100) / k, np.maximum(stop, peak * (1 - X["trail"] / 100)), stop)
    tp_px = (1 + X["tp"] / 100) / k if X.get("tp") else np.inf
    hit = (samp <= stop) | (samp >= tp_px)
    if hit.any():
        j = int(np.argmax(hit))
        why = "take profit" if samp[j] >= tp_px else ("trail" if stop[j] > base_stop else "stop")
    else:
        j = len(samp) - 1
        why = "max hold" if last == i + X["hold"] else "end of data"
    gross = tokens * samp[j]
    out = gross * (1 - impact(gross, liq)) * (1 - FEE)
    return out - SIZE, i + 1 + j // 2, why


def trades_for(co, mask, X):
    """Every trade one coin gets (60-minute re-buy wait after a sell)."""
    d, out, free = co["d"], [], -1
    for i in np.flatnonzero(mask):
        if i < free:
            continue
        r = sim_trade(d, int(i), co["imp_liq"], X)
        if r is None:
            break
        out.append({"a": co["a"], "t": float(d["ts"][i]) + 60, "t_out": float(d["ts"][min(r[1], len(d["ts"]) - 1)]) + 60,
                    "pnl": r[0], "why": r[2]})
        free = r[1] + COOL_MIN
    return out


def stats(trades):
    if not trades:
        return {"n": 0, "avg": None, "win": None, "no3": None, "usd": 0.0}
    pnl = np.array([t["pnl"] for t in trades])
    by = collections.Counter()
    for t in trades:
        by[t["a"]] += t["pnl"]
    top3 = {a for a, _ in by.most_common(3)}
    rest = [t["pnl"] for t in trades if t["a"] not in top3]
    return {"n": int(len(pnl)), "avg": round(float(pnl.mean()) / SIZE * 100, 2),
            "win": int(round(float((pnl > 0).mean()) * 100)),
            "no3": round(float(np.mean(rest)) / SIZE * 100, 2) if rest else None, "usd": round(float(pnl.sum()), 2)}


def random_p(coins, X, trades, cand_avg, lst, t_lo, t_hi, rng, runs):
    """Share of runs where buying at random eligible minutes (same coins, same number of trades, same exits)
    did at least as well."""
    per = collections.Counter(t["a"] for t in trades)
    pools = []
    for co in coins:
        if per.get(co["a"]):
            t = co["d"]["ts"] + 60
            idx = np.flatnonzero(co["mask"][lst] & (t >= t_lo) & (t < t_hi))
            idx = idx[idx < len(t) - 1]
            if len(idx):
                pools.append((co, per[co["a"]], idx))
    if not pools or cand_avg is None:
        return None
    better = 0
    for _ in range(runs):
        res = []
        for co, kc, idx in pools:
            for i in rng.choice(idx, kc):
                r = sim_trade(co["d"], int(i), co["imp_liq"], X)
                if r:
                    res.append(r[0])
        if res and np.mean(res) / SIZE * 100 >= cand_avg:
            better += 1
    return (better + 1) / (runs + 1)


def wallet(trades, slots=4, start=1000.0):
    """$1,000, $50 a coin, at most `slots` coins at once (first come first served). End value, max drop."""
    open_until, cash_curve, eq, taken = [], [], start, 0
    peak, worst = start, 0.0
    for t in sorted(trades, key=lambda x: x["t"]):
        open_until = [x for x in open_until if x > t["t"]]
        if len(open_until) >= slots:
            continue
        open_until.append(t["t_out"])
        eq += t["pnl"]
        taken += 1
        peak = max(peak, eq)
        worst = min(worst, eq - peak)
    return round(eq, 2), round(worst, 2), taken


# ============================================================
# 5. Run

def main():
    lines, discord = [], []
    def out(s="", to_discord=False):
        lines.append(s)
        print(s, flush=True)
        if to_discord:
            discord.append(s)

    ensure_repo()
    rng = np.random.default_rng(SEED)
    log("Reading the bot's saved states from the git history...")
    checks, n_snap, state = load_history()
    live = [t for t in live_trades(state) if t["t_buy"] >= T0]
    clean_coins = [a for a, cs in checks.items() if any(cs.values())]
    log(f"  {n_snap} saved states, {len(checks)} coins watched, {len(clean_coins)} RugCheck-clean at some point, "
        f"{len(live)} closed live dip trades")

    log("Today's busy lists (to show the survivor effect)...")
    busy = busy_today()

    log(f"Finding each coin's main pool ({len(clean_coins)} coins)...")
    if SYNTHETIC:
        srng = np.random.default_rng(3)
        pools = {a: {"pool": "syn" + a[:8], "side": "base", "liq": float(srng.lognormal(11, 1.3)),
                     "created": datetime.fromtimestamp(time.time() - srng.choice([0.5, 3, 30, 90]) * 86400,
                                                       timezone.utc).isoformat()} for a in clean_coins}
        busy = {a for a in clean_coins if srng.random() < 0.3}
    else:
        pools = lookup_pools(clean_coins)
    log(f"  {len(pools)} pools found")

    now = time.time()
    coins = []
    for a, p in pools.items():
        try:
            created = datetime.fromisoformat(str(p["created"]).replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
        at = np.array(sorted(checks[a]), float)
        cl = np.array([checks[a][x] for x in at], bool)
        ok_at = at[cl & (at + WATCH_MIN * 60 - created >= MIN_AGE_DAYS * 86400)]
        if not len(ok_at):
            continue
        t0 = ok_at.min() - LOOKBACK_MIN * 60
        t1 = min(now, ok_at.max() + (WATCH_MIN + HOLD_MAX + 5) * 60)
        coins.append({"a": a, "sym": a[:6], "pool": p["pool"], "side": p["side"], "liq_now": p["liq"],
                      "created_ts": created, "chk_at": at, "chk_clean": cl, "t0": t0, "t1": t1,
                      "prio": len(ok_at), "busy": a in busy})
    live_addrs = {t["a"] for t in live}
    coins.sort(key=lambda co: (co["a"] not in live_addrs, -co["prio"]))
    log(f"{len(coins)} coins were clean while 1+ day old. Downloading 1-minute prices (live-traded coins first, "
        f"then the most-watched; stops after {BUDGET_MIN:.0f} min)...")
    got = []
    for k, co in enumerate(coins, 1):
        if minutes() > BUDGET_MIN:
            log(f"  time budget reached: {len(got)} of {len(coins)} coins downloaded")
            break
        rows = synthetic_bars(co["t0"], co["t1"], rng) if SYNTHETIC else bars_range(co["pool"], co["side"], co["t0"], co["t1"])
        if len(rows) >= 120:
            co["d"] = densify(rows)
            got.append(co)
        if k % 25 == 0:
            log(f"  {k}/{len(coins)} coins ({len(got)} with prices)")
    coins = got
    for t in live:                                    # symbols for the live check
        for co in coins:
            if co["a"] == t["a"]:
                co["sym"] = t["sym"]

    seen_liq = collections.defaultdict(list)
    for t in live:
        if t.get("liq"):
            seen_liq[t["a"]].append(t["liq"])
    for co in coins:
        co["imp_liq"] = float(np.mean(seen_liq[co["a"]])) if co["a"] in seen_liq else max(co["liq_now"], IMPACT_LIQ_MIN)
        el = eligible(co)
        co["mask"] = {"ALL": el & (co["d"]["vol6h"] >= BUSY_6H_USD)}
        co["mask"]["ALIVE"] = co["mask"]["ALL"] & (co["liq_now"] >= ALIVE_LIQ)
        co["sig"] = {en: entry_signal(co, E) for en, E in ENTRIES.items()}

    if not any(co["mask"]["ALL"].any() for co in coins):
        out("# VOID forward test v6: meme coin rules on new days (after Dec 8)", True)
        out(f"Not enough new data yet: {len(coins)} coins with prices, none tradable under the safety gate since "
            f"{datetime.fromtimestamp(T0, timezone.utc):%b %d %H:%M} UTC. Next run: Friday.", True)
        return lines, discord
    tt = np.concatenate([co["d"]["ts"][co["mask"]["ALL"]] + 60 for co in coins if co["mask"]["ALL"].any()])
    t_start, t_end = float(tt.min()), float(tt.max())
    t_mid = (t_start + t_end) / 2
    halves = {"H1": (t_start, t_mid), "H2": (t_mid, t_end + 1)}
    day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%b %d %H:%M")
    n_alive = sum(co["mask"]["ALIVE"].any() for co in coins)
    elig_hours = sum(co["mask"]["ALL"].sum() for co in coins) / 60
    log(f"Simulating {len(ENTRIES) * len(EXITS)} combinations on {len(coins)} coins...")

    R = {}
    for lst in ("ALL", "ALIVE"):
        for en in ENTRIES:
            for xn, X in EXITS.items():
                tr = [t for co in coins for t in trades_for(co, co["sig"][en] & co["mask"][lst], X)]
                R[(lst, en, xn)] = {"trades": tr, "all": stats(tr),
                                    **{h: stats([t for t in tr if lo <= t["t"] < hi]) for h, (lo, hi) in halves.items()}}
    pct = lambda x: "n/a" if x is None else f"{x:+.2f}%"
    fp = lambda p: "n/a" if p is None else ("<0.01" if p < 0.01 else f"{p:.2f}")

    out("# VOID forward test v6: meme coin rules on new days (after Dec 8)", True)
    out(f"Run {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC{' [SYNTHETIC TEST DATA]' if SYNTHETIC else ''}. "
        f"{n_snap} saved bot states. {len(coins)} coins were watched while RugCheck-clean and 1+ day old "
        f"(incl. coins that died since; {n_alive} still have $50k+ pools). {day(t_start)} - {day(t_end)} UTC "
        f"({(t_end - t_start) / 86400:.1f} days, {elig_hours:,.0f} coin-hours to trade). Halves split {day(t_mid)}.", True)

    # live check
    try:
        byaddr = {co["a"]: co for co in coins}
        pairs, rows, fires = [], [], 0
        for t in live:
            co = byaddr.get(t["a"])
            d = co["d"] if co else None
            i = int(np.searchsorted(d["ts"], t["t_buy"] - 60, side="right")) - 1 if d else -1
            if not d or i < 6 or i >= len(d["ts"]) - 1:
                rows.append(f"{t['sym'][:10]} live {t['pnl']:+.1f}% / no data")
                continue
            r = sim_trade(d, i, co["imp_liq"], EXITS["NOW"])
            pairs.append((t["pnl"], r[0] / SIZE * 100))
            m = co["sig"]["LIVE" if t["rule"] == "dip-v2" else "NOKNIFE"] & co["mask"]["ALL"]
            near = np.flatnonzero(m)
            fired = bool(len(near) and np.min(np.abs(near - i)) <= 3)
            fires += fired
            rows.append(f"{t['sym'][:10]} live {t['pnl']:+.1f}% / test {r[0] / SIZE * 100:+.1f}%{'' if fired else ' (no signal)'}")
        if pairs:
            out(f"**Live check:** {len(pairs)} live dip trades replayed at the same minutes: live "
                f"{np.mean([a for a, b in pairs]):+.2f}%/trade, this test {np.mean([b for a, b in pairs]):+.2f}%/trade. "
                f"This test's rule + safety gate also fired within 3 min on {fires} of {len(pairs)}.", True)
            out("  " + " | ".join(rows))
    except Exception:
        out("Live check failed: " + traceback.format_exc(limit=1).strip().splitlines()[-1])

    # current bot, survivors
    cur = R[("ALL",) + CURRENT]
    p_cur = random_p(coins, EXITS["NOW"], cur["trades"], cur["all"]["avg"], "ALL", t_start, t_end + 1, rng, N_RANDOM)
    alive_cur = R[("ALIVE",) + CURRENT]["all"]
    out(f"**Current bot (dip-v2, +40%/-20%/2h):** ALL list {cur['all']['n']} trades {pct(cur['all']['avg'])}/trade "
        f"(1st half {pct(cur['H1']['avg'])}, 2nd half {pct(cur['H2']['avg'])}), win {cur['all']['win']}%, "
        f"w/o top 3 {pct(cur['all']['no3'])}, vs random buys p={fp(p_cur)}. "
        f"ALIVE list {alive_cur['n']} trades {pct(alive_cur['avg'])}/trade.", True)
    try:
        sv = {}
        for key in (("ALL", "LIVE", "NOW"), ("ALL", "NOKNIFE", "NOW")):
            for t in R[key]["trades"]:
                sv.setdefault(byaddr[t["a"]]["busy"], []).append(t)
        yes, no = stats(sv.get(True, [])), stats(sv.get(False, []))
        out(f"**Survivor effect** (dip rules, current exits): coins still on today's busy lists {pct(yes['avg'])}/trade "
            f"({yes['n']}), coins not on them {pct(no['avg'])}/trade ({no['n']}).", True)
    except Exception:
        out("Survivor split failed: " + traceback.format_exc(limit=1).strip().splitlines()[-1])
    w_end, w_dd, w_n = wallet(cur["trades"])
    out(f"**Wallet** ($1,000, $50 a coin, 4 coins max) with the current bot: ${w_end:,.2f} after {w_n} trades "
        f"(biggest drop ${w_dd:,.2f}).", True)

    # the test written down in advance (made stricter on Dec 8, before the first run: 2 separate profitable weeks)
    def week(t):
        y, w, _ = datetime.fromtimestamp(t, timezone.utc).isocalendar()
        return f"{y}-W{w:02d}"
    mood = {}
    for wk in sorted({week(t) for co in coins for t in co["d"]["ts"]}):
        moves = []
        for co in coins:
            m = np.array([week(t) == wk for t in co["d"]["ts"]])
            if m.sum() >= 24 * 60:                          # a full day of prices in that week
                cw = co["d"]["c"][m]
                moves.append(cw[-1] / cw[0] - 1)
        if moves:
            med = float(np.median(moves)) * 100
            mood[wk] = (med, "hot" if med > 10 else "cold" if med < -10 else "flat", len(moves))
    out("**Market mood by week** (median watched coin): " + (", ".join(
        f"{wk} {lab} ({med:+.0f}%, {n} coins)" for wk, (med, lab, n) in mood.items()) or "no full week yet"), True)
    passes, log_parts = [], []
    out(f"**Written down in advance (Dec 8):** DEEP+WIDE and DEEP+LONG need {MIN_JUDGE}+ trades, profit per trade, "
        f"better-than-random buys (p < 0.05), AND profit in at least {MIN_WEEKS} separate weeks with {WEEK_TRADES}+ "
        f"trades each (so one hot week can't make a false winner).", True)
    for en, xn in TESTED:
        r = R[("ALL", en, xn)]
        a = r["all"]
        p = random_p(coins, EXITS[xn], r["trades"], a["avg"], "ALL", t_start, t_end + 1, rng, N_RANDOM) if a["n"] else None
        by_week = {}
        for t in r["trades"]:
            by_week.setdefault(week(t["t"]), []).append(t["pnl"] / SIZE * 100)
        full = {wk: float(np.mean(v)) for wk, v in by_week.items() if len(v) >= WEEK_TRADES}
        good = [wk for wk, avg in full.items() if avg > 0]
        if a["n"] < MIN_JUDGE or len(full) < MIN_WEEKS:
            v = f"WAITING ({a['n']} of {MIN_JUDGE} trades, {len(full)} of {MIN_WEEKS} weeks with {WEEK_TRADES}+ trades)"
        elif a["avg"] > 0 and p is not None and p < 0.05 and len(good) >= MIN_WEEKS:
            v = "PASS"
            passes.append(f"{en}+{xn}")
        else:
            v = "FAIL: " + ", ".join(x for x in (
                "lost money" if a["avg"] <= 0 else "",
                "not better than random buys" if (p is None or p >= 0.05) else "",
                f"profitable in only {len(good)} of {len(full)} full weeks" if len(good) < MIN_WEEKS else "") if x)
        weeks_txt = ", ".join(f"{wk} {len(v_)} trades {np.mean(v_):+.1f}%" for wk, v_ in sorted(by_week.items()))
        out(f" - {en}+{xn}: {a['n']} trades, {pct(a['avg'])}/trade, win {a['win']}%, w/o top 3 {pct(a['no3'])}, "
            f"random p={fp(p)}, ALIVE {pct(R[('ALIVE', en, xn)]['all']['avg'])}; by week: {weeks_txt or 'none'} -> {v}", True)
        log_parts.append(f"{en}+{xn} {a['n']} trades {pct(a['avg'])} p={fp(p)} weeks [{weeks_txt}] {v.split(' ')[0]}")
    out("**RESULT:** " + ("PASS -> " + ", ".join(passes) if passes else "no pass yet"), True)
    try:
        os.makedirs(os.path.dirname(LOG_MD) or ".", exist_ok=True)
        new = not os.path.exists(LOG_MD)
        with open(LOG_MD, "a") as f:
            if new:
                f.write("# VOID forward test log (v6, new days after Dec 8 06:00 UTC)\n\n")
            f.write(f"- {datetime.now(timezone.utc).strftime('%Y-%m-%d')}: {day(t_start)} - {day(t_end)} UTC, "
                    f"{len(coins)} coins; mood " + (", ".join(f"{wk} {lab} {med:+.0f}%" for wk, (med, lab, n) in mood.items()) or "n/a")
                    + f"; current rule {cur['all']['n']} trades {pct(cur['all']['avg'])}; " + "; ".join(log_parts) + "\n")
    except OSError:
        pass

    # reference tables
    try:
        grid = []
        for tp in (15, 25, 40, 80, None):
            for sl in (10, 20, 30):
                for hold in (60, 120, 240):
                    X = {"tp": tp, "sl": sl, "hold": hold}
                    tr = [t for co in coins for t in trades_for(co, co["sig"]["LIVE"] & co["mask"]["ALL"], X)]
                    s = stats(tr)
                    if s["n"] >= 30:
                        grid.append((s["avg"], f"TP {tp or 'none'}/SL {sl}/{hold}m", s["n"]))
        grid.sort(reverse=True)
        out("Exit grid for the current entry (ALL list, all days; reference only): " +
            " | ".join(f"{g[1]} {g[0]:+.2f}% ({g[2]})" for g in grid[:3]) +
            f" | ... worst {grid[-1][1]} {grid[-1][0]:+.2f}%" if grid else "Exit grid: too few trades")
    except Exception:
        out("Exit grid failed: " + traceback.format_exc(limit=1).strip().splitlines()[-1])
    out("")
    out("All combinations, ALL list (reference only, NOT used to pick): 1st half / 2nd half / all days (trades), "
        "random p all days, ALIVE all days")
    for en in ENTRIES:
        parts = []
        for xn in EXITS:
            r = R[("ALL", en, xn)]
            p = random_p(coins, EXITS[xn], r["trades"], r["all"]["avg"], "ALL", t_start, t_end + 1, rng, N_RANDOM_TABLE) \
                if r["all"]["n"] >= 10 else None
            parts.append(f"{xn} {pct(r['H1']['avg'])} / {pct(r['H2']['avg'])} / {pct(r['all']['avg'])} ({r['all']['n']}) "
                         f"p={fp(p)} ALIVE {pct(R[('ALIVE', en, xn)]['all']['avg'])}")
        out(f"- {en}: " + " | ".join(parts))
    out("")
    out(f"avg = profit per $50 trade after fees and price impact. w/o top 3 = without the 3 best coins. "
        f"p = share of random-time buys that did as well (small is good). Took {minutes():.0f} min.")
    discord.append("Full results: research/results/void_v6_results.md")
    return lines, discord


def post_discord(msgs):
    if not WEBHOOK or SYNTHETIC:
        return
    chunk = ""
    for m in msgs + [""]:
        if len(chunk) + len(m) + 1 > 1900 or m == "":
            if chunk.strip():
                try:
                    requests.post(WEBHOOK, json={"content": chunk}, timeout=20)
                    time.sleep(1)
                except requests.RequestException:
                    pass
            chunk = ""
        chunk += m[:1900] + "\n"


if __name__ == "__main__":
    try:
        lines, discord = main()
    except Exception:
        err = traceback.format_exc()
        print(err, flush=True)
        lines, discord = ["# VOID forward test v6", "Stopped with an error:", "```", err[-3000:], "```"], \
            ["VOID forward test v6 stopped with an error (details in research/results/void_v6_results.md)."]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")
    post_discord(discord)
