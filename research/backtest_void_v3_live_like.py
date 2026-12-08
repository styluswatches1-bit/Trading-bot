# VOID backtest v3 - look for a meme coin rule that could really work, tested the way the live bot trades.
# Paste this whole file into ONE Google Colab cell and press Run. No keys needed.
# About 35 minutes the first time (it downloads 1-minute prices; GeckoTerminal's free data allows ~30
# requests a minute). Re-runs in the same Colab session reuse the saved prices and take under a minute.
# At the end, copy the RESULTS TO PASTE block back to Claude.
#
# WHY THIS TEST: the earlier backtests used 5-minute bars and said the dip rule makes about +3.5% to +3.9% a
# trade, but the live paper bot has lost money (13 dip trades, -$54.82). This test works like the live bot:
#   - 1-minute prices. It buys the FIRST minute a coin's rolling 5-minute change is in range, like the live
#     bot (which checks every 15 seconds), not only at the end of a 5-minute bar.
#   - It checks the price twice a minute (each minute's first and last trade) and sells at the price it
#     sees, so a stop loss can land below -20% like it does live. Wicks between checks are ignored, as live.
#   - It includes the live rule's falling-knife check (dip-v2), which the earlier tests could not do.
#   - It adds the coins the live bot actually traded, including ones that crashed since.
#   - LIVE CHECK: it replays the live bot's real trades at the same minutes, to show how close it is.
#
# WHAT IT TRIES: 9 ways to pick the buy x 4 ways to sell = 36 combinations (ENTRIES and EXITS below).
# HOW IT AVOIDS FOOLING ITSELF: it picks the best 3 combinations using only the first two thirds of the
# period (train), then judges them on the last third, which it never looked at (test; this includes the days
# the live bot has been running). A combination PASSES only if, on the test days, it: makes money per trade
# after fees and price impact, still makes money without its 3 best coins, beats the current bot, has at
# least 25 trades, and beats buying at random times (300 tries, p < 0.05).
#
# What it CAN'T copy: the RugCheck safety score (no history), pool sizes over time (it uses today's, or the
# size the live bot saw for coins it traded), the 4-coin limit (every signal counts as its own $50 trade),
# and coins that died before anyone listed them. So results are still probably a bit too good.

import os, time, json, warnings
from datetime import datetime
import numpy as np, requests
warnings.filterwarnings("ignore")
np.seterr(all="ignore")

DAYS = 14
TRAIN_FRAC = 2 / 3
MAX_COINS = 40                # busiest coins from GeckoTerminal's lists, plus the coins the live bot traded
N_POOL_PAGES = 4              # 20 pools per page, busiest first
N_RANDOM = 300
SEED = 11
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
CACHE = "/content/void_v3_cache" if os.path.isdir("/content") else "void_v3_cache"
os.makedirs(CACHE, exist_ok=True)
API = "https://api.geckoterminal.com/api/v2/networks/solana"
LIVE_STATE = "https://raw.githubusercontent.com/styluswatches1-bit/Trading-bot/main/void/state/state.json"
SKIP_BASE = {"So11111111111111111111111111111111111111112",          # SOL
             "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",         # USDC
             "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}         # USDT

# bot settings (void/config.py)
FEE, SIZE = 0.01, 50.0
MIN_LIQ, MIN_AGE_MIN, COOL_MIN = 30_000, 60, 60

# Ways to pick the buy. lo/hi = the 5-minute drop range in %. bounce = falling-knife check: the price must be
# at least this % above its lowest check of the last 3 minutes and not lower than on the check before.
ENTRIES = {
    "LIVE":     dict(lo=10, hi=25, bounce=1.5),              # the live bot today (dip-v2)
    "NOKNIFE":  dict(lo=10, hi=25),                          # the live bot before the knife check (dip-v1)
    "BAR5":     dict(lo=10, hi=25, bar5=True),               # only at the end of 5-minute bars, like the old tests
    "DEEP":     dict(lo=15, hi=30, bounce=1.5),              # bigger drops only
    "BOUNCE4":  dict(lo=10, hi=25, bounce=4.0),              # wait for a clearer bounce (+4%)
    "UPTREND":  dict(lo=10, hi=25, bounce=1.5, trend6h=0),   # only dips in coins that rose over the 6 hours before
    "NOTDEAD":  dict(lo=10, hi=25, bounce=1.5, min24h=-30),  # skip coins already down 30%+ in 24 hours
    "BIGPOOL":  dict(lo=10, hi=25, bounce=1.5, minliq=100_000),  # $100k+ pools only
    "VOLSPIKE": dict(lo=10, hi=25, bounce=1.5, volx=3.0),    # the drop came on 3x the usual trading
}
# Ways to sell (value = what the coins would sell for after the 1% fee, compared with the $50 paid).
EXITS = {
    "NOW":   dict(tp=40, sl=20, hold=120),                   # the live bot today
    "SCALP": dict(tp=15, sl=10, hold=60),                    # small quick wins, small losses
    "TRAIL": dict(tp=None, sl=20, hold=240, trail_on=15, trail=10),  # once up 15%, sell if it falls 10% off its high
    "LONG":  dict(tp=40, sl=20, hold=240),                   # same as now, but hold up to 4 hours
}


# ============================================================
# 1. Which coins and prices

_last = [0.0]
def get(path, params=None):
    """GeckoTerminal GET with a polite pace (~28 calls a minute) and retries."""
    for attempt in range(6):
        wait = 2.2 - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            r = requests.get(API + path, params=params, timeout=30,
                             headers={"Accept": "application/json;version=20230302"})
            if r.status_code == 429:
                time.sleep(20 * (attempt + 1)); continue
            if r.status_code in (400, 404, 422):
                return None
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    return None


def _tok(rel, key):
    return ((rel.get(key) or {}).get("data") or {}).get("id", "").replace("solana_", "")


def pick_pools():
    seen, pools = set(), []
    lists = [("/pools", {"page": p, "sort": "h24_volume_usd_desc"}) for p in range(1, N_POOL_PAGES + 1)]
    lists += [("/trending_pools", {"page": p}) for p in (1, 2, 3)]
    for path, params in lists:
        for d in (get(path, params) or {}).get("data", []):
            a, rel = d.get("attributes", {}), d.get("relationships", {})
            base, liq = _tok(rel, "base_token"), float(a.get("reserve_in_usd") or 0)
            if not base or base in SKIP_BASE or base in seen or liq < MIN_LIQ:
                continue
            seen.add(base)
            pools.append({"pool": a["address"], "base": base, "name": a.get("name", "?").split(" / ")[0],
                          "liq": liq, "created": a.get("pool_created_at"), "side": "base"})
    return pools[:MAX_COINS]


def pool_for_token(addr, sym):
    """The busiest pool of a coin the live bot traded."""
    for d in (get(f"/tokens/{addr}/pools", {"page": 1}) or {}).get("data", []):
        a, rel = d.get("attributes", {}), d.get("relationships", {})
        base, quote = _tok(rel, "base_token"), _tok(rel, "quote_token")
        if addr in (base, quote):
            return {"pool": a["address"], "base": addr, "name": sym, "liq": float(a.get("reserve_in_usd") or 0),
                    "created": a.get("pool_created_at"), "side": "base" if base == addr else "quote"}
    return None


def live_trades():
    """The live bot's closed dip trades, from its state file on GitHub."""
    try:
        s = requests.get(LIVE_STATE, timeout=30).json()
    except Exception as e:
        print("  (could not read the live bot's trades:", e, ")")
        return []
    buys, out = {}, []
    for t in reversed(s.get("log", [])):                 # the log is newest first
        if t.get("side") == "BUY" and t.get("a"):
            buys.setdefault(t["a"], []).append(t)
        elif t.get("side") == "SELL" and t.get("rule") in ("dip-v1", "dip-v2") and t.get("a") and t.get("cost"):
            b = [x for x in buys.get(t["a"], []) if x["t"] < t["t"]]
            if b:
                out.append({"a": t["a"], "sym": (t.get("sym") or "?").strip(), "rule": t["rule"],
                            "t_buy": b[-1]["t"] / 1000, "pnl": t["pnl"] / t["cost"] * 100,
                            "why": t.get("why", ""), "liq": (t.get("f") or {}).get("liq")})
    return out


def bars_for(pool, side="base"):
    """~DAYS of 1-minute bars, oldest first: rows of [ts, open, high, low, close, volume]."""
    f = os.path.join(CACHE, f"{pool}_{side}_{DAYS}d.json")
    if os.path.exists(f):
        return json.load(open(f))
    out, before = [], int(time.time())
    stop_at = before - DAYS * 86400
    params = {"aggregate": 1, "limit": 1000, "currency": "usd"}
    if side == "quote":
        params["token"] = "quote"
    while before > stop_at:
        js = get(f"/pools/{pool}/ohlcv/minute", dict(params, before_timestamp=before))
        rows = ((js or {}).get("data", {}).get("attributes", {}) or {}).get("ohlcv_list") or []
        if not rows:
            break
        out += [r[:6] for r in rows]
        before = int(min(r[0] for r in rows)) - 1
        if len(rows) < 1000:
            break
    out = sorted({int(r[0]): r for r in out if r[0] >= stop_at and r[4]}.values())
    json.dump(out, open(f, "w"))
    return out


def densify(rows):
    """One entry per minute. A minute with no trades opens and closes at the last price."""
    r = np.array(rows, float)
    t0 = int(r[0, 0])
    n = (int(r[-1, 0]) - t0) // 60 + 1
    idx = ((r[:, 0] - t0) // 60).astype(int)
    c, o, v = np.full(n, np.nan), np.full(n, np.nan), np.zeros(n)
    c[idx], o[idx], v[idx] = r[:, 4], r[:, 1], r[:, 5]
    has = ~np.isnan(c)
    c = c[np.maximum.accumulate(np.where(has, np.arange(n), 0))]
    o = np.where(has, o, c)
    return {"ts": t0 + 60 * np.arange(n), "o": o, "c": c, "v": v}


def parse_time(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None
    except ValueError:
        return None


def synthetic_coins(n=24, seed=5):
    """Fake prices with sudden drops and bounces, only to test this script."""
    rng = np.random.default_rng(seed)
    t0, m = (int(time.time()) // 60) * 60 - DAYS * 86400, DAYS * 1440
    coins = []
    for k in range(n):
        lr = rng.normal(0, 0.006, m)
        for s in np.flatnonzero(rng.random(m) < 0.0012):
            lr[s:s + 3] -= rng.uniform(0.04, 0.07)
            lr[s + 3:s + 8] += rng.uniform(-0.01, 0.025)
        c = np.exp(np.cumsum(lr))
        o = np.concatenate(([1.0], c[:-1])) * (1 + rng.normal(0, 0.002, m))
        keep = rng.random(m) < 0.75
        rows = [[t0 + 60 * i, o[i], max(o[i], c[i]), min(o[i], c[i]), c[i], float(rng.lognormal(6, 1))]
                for i in np.flatnonzero(keep)]
        coins.append({"pool": f"syn{k}", "base": f"syn{k}", "name": f"SYN{k}", "liq": 80_000,
                      "created": None, "side": "base", "rows": rows})
    return coins


# ============================================================
# 2. Signals and trades

def shift(x, k):
    out = np.full(len(x), np.nan)
    if k < len(x):
        out[k:] = x[:len(x) - k]
    return out


def signals(d, liq, created_ts, E):
    """True for each minute (at its close) where the entry rule E would buy."""
    c, o, v, ts = d["c"], d["o"], d["v"], d["ts"]
    n = len(c)
    if liq < E.get("minliq", MIN_LIQ):
        return np.zeros(n, bool)
    m5 = (c / shift(c, 5) - 1) * 100
    ok = (m5 <= -E["lo"]) & (m5 >= -E["hi"])
    if created_ts:
        ok &= ts - created_ts >= MIN_AGE_MIN * 60
    if E.get("bar5"):
        ok &= (ts // 60) % 5 == 4                           # the minute that ends a 5-minute bar
    if "bounce" in E:                                       # the live falling-knife check
        low3 = np.fmin.reduce(np.vstack([o, c, shift(o, 1), shift(c, 1), shift(o, 2), shift(c, 2)]), axis=0)
        ok &= ((c / low3 - 1) * 100 >= E["bounce"]) & (c >= o)
    if "trend6h" in E:
        ok &= (shift(c, 5) / shift(c, 365) - 1) * 100 > E["trend6h"]
    if "min24h" in E:
        ok &= (c / shift(c, 1440) - 1) * 100 > E["min24h"]
    if "volx" in E:
        cs, i = np.concatenate(([0.0], np.cumsum(v))), np.arange(n)
        vol5 = cs[i + 1] - cs[np.maximum(i - 4, 0)]
        usual = (cs[np.maximum(i - 4, 0)] - cs[np.maximum(i - 64, 0)]) / 12
        ok &= (i >= 64) & (usual > 0) & (vol5 >= E["volx"] * usual)
    ok[:6] = False
    ok[-1] = False
    return ok


def impact(amount, liq):
    return min(0.5, amount / (liq / 2) if liq else 0.5)


def sim_trade(d, i, liq, X):
    """Buy $50 at the end of minute i. Then check every later minute's first and last price, like the live
    bot, and sell at the price seen. Returns (profit $, exit minute, reason) or None."""
    c, o = d["c"], d["o"]
    n = len(c)
    if i + 1 >= n:
        return None
    eff = c[i] * (1 + impact(SIZE, liq))
    tokens = SIZE * (1 - FEE) / eff
    k = tokens * (1 - FEE) / SIZE                           # value change = k * price - 1 (as void/engine.py)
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


def trades_for(co, ename, X):
    """Every trade one coin gets with entry rule ename and exits X (60-minute re-buy wait after a sell)."""
    d, out, free = co["d"], [], -1
    for i in co["sig"][ename]:
        if i < free:
            continue
        r = sim_trade(d, int(i), co["liq"], X)
        if r is None:
            break
        out.append({"a": co["base"], "t": float(d["ts"][i]), "pnl": r[0], "why": r[2]})
        free = r[1] + COOL_MIN
    return out


def stats(trades):
    if not trades:
        return {"n": 0, "avg": None, "win": None, "no3": None, "usd": 0.0}
    pnl = np.array([t["pnl"] for t in trades])
    by = {}
    for t in trades:
        by[t["a"]] = by.get(t["a"], 0) + t["pnl"]
    top3 = set(sorted(by, key=by.get, reverse=True)[:3])
    rest = [t["pnl"] for t in trades if t["a"] not in top3]
    return {"n": len(pnl), "avg": round(float(pnl.mean()) / SIZE * 100, 2), "win": round(float((pnl > 0).mean()) * 100),
            "no3": round(float(np.mean(rest)) / SIZE * 100, 2) if rest else None, "usd": round(float(pnl.sum()), 2)}


def random_p(coins, X, test_trades, t_split, cand_avg, rng):
    """Share of 300 runs where buying at random minutes (same coins, same number of trades, same exits)
    did at least as well on the test days."""
    per = {}
    for t in test_trades:
        per[t["a"]] = per.get(t["a"], 0) + 1
    pools = []
    for co in coins:
        if not per.get(co["base"]):
            continue
        ts, n = co["d"]["ts"], len(co["d"]["ts"])
        ok = (ts >= t_split) & (np.arange(n) >= 6) & (np.arange(n) < n - 1)
        if co.get("created_ts"):
            ok &= ts - co["created_ts"] >= MIN_AGE_MIN * 60
        idx = np.flatnonzero(ok)
        if len(idx):
            pools.append((co, per[co["base"]], idx))
    better = 0
    for _ in range(N_RANDOM):
        res = [r[0] for co, kc, idx in pools for i in rng.choice(idx, kc)
               if (r := sim_trade(co["d"], int(i), co["liq"], X))]
        if res and np.mean(res) / SIZE * 100 >= cand_avg:
            better += 1
    return (better + 1) / (N_RANDOM + 1)


def live_check(coins, live):
    """Replay each live dip trade at the same minute with the live exits."""
    byaddr = {co["base"]: co for co in coins}
    rows, pairs, fires = [], [], 0
    for t in live:
        co = byaddr.get(t["a"])
        d = co["d"] if co else None
        i = int(np.searchsorted(d["ts"], t["t_buy"] - 60, side="right")) - 1 if d else -1
        if not d or i < 6 or i >= len(d["ts"]) - 1:
            rows.append(f"{t['sym'][:10]} live {t['pnl']:+.1f}% / no price data")
            continue
        r = sim_trade(d, i, co["liq"], EXITS["NOW"])
        sim = r[0] / SIZE * 100
        pairs.append((t["pnl"], sim))
        sig = co["sig"]["LIVE" if t["rule"] == "dip-v2" else "NOKNIFE"]
        fired = bool(len(sig) and np.min(np.abs(sig - i)) <= 3)
        fires += fired
        rows.append(f"{t['sym'][:10]} live {t['pnl']:+.1f}% / test {sim:+.1f}%{'' if fired else ' (rule did not fire)'}")
    return rows, pairs, fires


# ============================================================
# 3. Run

t_begin = time.time()
rng = np.random.default_rng(SEED)
live, n_live_added = [], 0
if SYNTHETIC:
    coins = synthetic_coins()
else:
    print("Reading the live bot's trades from GitHub...")
    live = live_trades()
    print(f"  {len(live)} closed dip trades")
    print("Finding busy Solana coins with $30k+ pools...")
    coins = pick_pools()
    have = {co["base"] for co in coins}
    for t in live:
        if t["a"] not in have and (p := pool_for_token(t["a"], t["sym"])):
            coins.append(p); have.add(t["a"]); n_live_added += 1
    print(f"{len(coins)} coins ({n_live_added} added because the live bot traded them). "
          f"Downloading {DAYS} days of 1-minute prices (saved for re-runs)...")
    for k, co in enumerate(coins, 1):
        co["rows"] = bars_for(co["pool"], co["side"])
        if k % 5 == 0 or k == len(coins):
            el = (time.time() - t_begin) / 60
            print(f"  {k}/{len(coins)} coins ({el:.0f} min so far, about {el / k * (len(coins) - k):.0f} min left)")

# coins the live bot traded use the pool size it saw then (their pools may have shrunk since)
seen_liq = {}
for t in live:
    if t.get("liq"):
        seen_liq.setdefault(t["a"], []).append(t["liq"])
coins = [co for co in coins if len(co.get("rows") or []) >= 600]
for co in coins:
    co["d"] = densify(co["rows"])
    co["created_ts"] = parse_time(co.get("created"))
    if co["base"] in seen_liq:
        co["liq"] = float(np.mean(seen_liq[co["base"]]))
    co["sig"] = {en: np.flatnonzero(signals(co["d"], co["liq"], co["created_ts"], E)) for en, E in ENTRIES.items()}

if SYNTHETIC:                                   # fake "live" trades, to test the live check
    for co in coins[:4]:
        if len(co["sig"]["LIVE"]):
            i = int(co["sig"]["LIVE"][0])
            live.append({"a": co["base"], "sym": co["name"], "rule": "dip-v2", "t_buy": float(co["d"]["ts"][i]) + 75,
                         "pnl": sim_trade(co["d"], i, co["liq"], EXITS["NOW"])[0] / SIZE * 100, "why": "Stop loss"})

t_first = min(co["d"]["ts"][0] for co in coins)
t_last = max(co["d"]["ts"][-1] for co in coins)
t_split = t_first + TRAIN_FRAC * (t_last - t_first)

res = {}
for en in ENTRIES:
    for xn, X in EXITS.items():
        tr = [t for co in coins for t in trades_for(co, en, X)]
        test = [t for t in tr if t["t"] >= t_split]
        res[(en, xn)] = {"train": stats([t for t in tr if t["t"] < t_split]), "test": stats(test),
                         "test_trades": test, "all": tr}

base = res[("LIVE", "NOW")]["test"]
ranked = sorted([k for k, r in res.items() if r["train"]["n"] >= 30 and r["train"]["avg"] > 0],
                key=lambda k: res[k]["train"]["avg"], reverse=True)
verdicts = []
for k in ranked[:3]:
    te = res[k]["test"]
    p = random_p(coins, EXITS[k[1]], res[k]["test_trades"], t_split, te["avg"], rng) if te["n"] else 1.0
    why = []
    if te["n"] < 25: why.append("under 25 test trades")
    if te["avg"] is None or te["avg"] <= 0: why.append("lost money on test days")
    if te["no3"] is None or te["no3"] <= 0: why.append("needs its top 3 coins")
    if te["avg"] is not None and base["avg"] is not None and te["avg"] <= base["avg"]: why.append("not better than the current bot")
    if p >= 0.05: why.append("not better than random buys")
    verdicts.append((k, te, p, "PASS" if not why else "FAIL: " + ", ".join(why)))

pct = lambda x: "n/a" if x is None else f"{x:+.2f}%"
day = lambda t: time.strftime("%b %d", time.gmtime(t))
check_rows, pairs, fires = live_check(coins, live) if live else ([], [], 0)
live_stops = [t["pnl"] for t in live if "stop" in t["why"].lower()]
sim_stops = [t["pnl"] / SIZE * 100 for t in res[("LIVE", "NOW")]["all"] + res[("NOKNIFE", "NOW")]["all"] if t["why"] == "stop"]

print("\n==================== RESULTS TO PASTE ====================")
print(f"VOID backtest v3 (live-like, 1-minute prices){' [SYNTHETIC TEST DATA]' if SYNTHETIC else ''}")
print(f"{len(coins)} coins ({n_live_added} added from the live bot) | {day(t_first)} - {day(t_last)} "
      f"({(t_last - t_first) / 86400:.1f} days) | train to {day(t_split)} {time.strftime('%H:%M', time.gmtime(t_split))} UTC, test after")
if pairs:
    lv, sm = np.mean([a for a, b in pairs]), np.mean([b for a, b in pairs])
    print(f"LIVE CHECK: {len(pairs)} live dip trades replayed at the same minutes with the live exits: "
          f"live {lv:+.2f}%/trade, this test {sm:+.2f}%/trade. Its rule fired within 3 min on {fires} of {len(pairs)}.")
    print("  " + " | ".join(check_rows))
if live_stops or sim_stops:
    print(f"Stop losses: live avg {pct(np.mean(live_stops) if live_stops else None)}, "
          f"this test avg {pct(np.mean(sim_stops) if sim_stops else None)}")
for label, k in (("CURRENT BOT", ("LIVE", "NOW")), ("OLD-TEST TIMING", ("BAR5", "NOW"))):
    r = res[k]
    print(f"{label} ({k[0]}+{k[1]}): train {r['train']['n']} trades {pct(r['train']['avg'])} | "
          f"test {r['test']['n']} trades {pct(r['test']['avg'])}, win {r['test']['win']}%, w/o top 3 {pct(r['test']['no3'])}")
print("BEST 3 ON TRAIN, judged on test:" if verdicts else "BEST ON TRAIN: none made money on the train days (30+ trades).")
for n, (k, te, p, v) in enumerate(verdicts, 1):
    tr = res[k]["train"]
    print(f" {n}. {k[0]}+{k[1]}: train {tr['n']} {pct(tr['avg'])} | test {te['n']} trades {pct(te['avg'])}, "
          f"win {te['win']}%, w/o top 3 {pct(te['no3'])}, total ${te['usd']}, random p={p:.2f} -> {v}")
passed = [f"{k[0]}+{k[1]}" for k, te, p, v in verdicts if v == "PASS"]
print("RESULT: " + ("PASS -> " + ", ".join(passed) if passed else "nothing passed"))
print("ALL (train avg / test avg, trades): reference only, not used to pick")
for en in ENTRIES:
    print(f"  {en}: " + " | ".join(
        f"{xn} {pct(res[(en, xn)]['train']['avg'])} / {pct(res[(en, xn)]['test']['avg'])} "
        f"({res[(en, xn)]['train']['n']}/{res[(en, xn)]['test']['n']})" for xn in EXITS))
print("avg = profit per $50 trade after fees and price impact; w/o top 3 = without the 3 best coins")
print(f"==========================================================  ({(time.time() - t_begin) / 60:.0f} min)")
