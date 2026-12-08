# VOID backtest v2 - does selling HALF a winner early beat the bot's current exits?
# Paste this whole file into ONE Google Colab cell and press Run. No keys needed.
# About 15-25 minutes the first time (GeckoTerminal's free data allows ~30 requests a minute);
# re-runs in the same Colab session reuse the saved prices. At the end, copy the RESULTS TO PASTE block
# back to Claude.
#
# Idea from a YouTube video (Handsome Finance, "I Asked Claude to Build Me a Meme Coin Bot"): take profit in
# stages instead of all at once. The live bot's winners so far rose a little, then faded and sold at the
# 2-hour limit; none reached +40%. Selling half early might keep some of those gains.
#
# ENTRY (the same for every exit tested, copied from void/config.py, dip-v1):
#   5-minute price change between -10% and -25%, pool $30k+, pool at least 60 minutes old,
#   no re-buy of the same coin for 60 minutes after the last buy or sell. $50 per trade.
# EXITS TESTED (value = what the coins would sell for after the 1% fee, compared with the $50 paid):
#   NOW       the live bot: +40% take profit, -20% stop loss, sell after 120 minutes
#   HALF15    sell HALF at +15%, the rest keeps the NOW exits
#   HALF15_BE sell HALF at +15%, then the rest's stop moves up to break-even (0%)
#   HALF10    sell HALF at +10%, the rest keeps the NOW exits
#   VIDEO     the video's numbers: +50% take profit, -25% stop loss, 120 minutes
# Costs: 1% fee on every buy and sell plus the bot's price-impact charge (trade size / half the pool).
# PASS for a new exit: profit per trade above 0 AND above NOW after costs, in BOTH halves of the period, AND still
# ahead with the 3 best coins removed (so one lucky coin can't carry it).
#
# What it CAN'T copy: the RugCheck safety score (no history for it), the falling-knife check (needs
# 15-second prices; this has 5-minute bars), and the 4-coin limit (every signal is counted as its own
# $50 trade). Inside one 5-minute bar it can't see whether the high or the low came first, so it assumes
# the WORST (stop first). Coins that died and vanished can't be looked up, so all results are probably
# too good. Same entries for every exit, so the comparison between exits is still fair.

import os, time, json, math, warnings
import numpy as np, requests
warnings.filterwarnings("ignore")

DAYS = 21
BAR_MIN = 5
N_POOL_PAGES = 4              # 20 pools per page, busiest first
MAX_COINS = 70
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
CACHE = "/content/void_v2_cache" if os.path.isdir("/content") else "void_v2_cache"
os.makedirs(CACHE, exist_ok=True)
API = "https://api.geckoterminal.com/api/v2/networks/solana"
SKIP_BASE = {"So11111111111111111111111111111111111111112",          # SOL
             "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",         # USDC
             "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}         # USDT

# bot settings (void/config.py)
FEE, SIZE = 0.01, 50.0
MIN_DIP, MAX_DIP, MIN_LIQ, MIN_AGE_MIN, COOL_MIN = 10, 25, 30_000, 60, 60
EXITS = {
    "NOW":       dict(tp=40, sl=20, hold=120, half_at=None, be=False),
    "HALF15":    dict(tp=40, sl=20, hold=120, half_at=15,   be=False),
    "HALF15_BE": dict(tp=40, sl=20, hold=120, half_at=15,   be=True),
    "HALF10":    dict(tp=40, sl=20, hold=120, half_at=10,   be=False),
    "VIDEO":     dict(tp=50, sl=25, hold=120, half_at=None, be=False),
}


# ============================================================
# 1. Which coins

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
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
    return None


def pick_pools():
    seen, pools = set(), []
    lists = [("/pools", {"page": p, "sort": "h24_volume_usd_desc"}) for p in range(1, N_POOL_PAGES + 1)]
    lists += [("/trending_pools", {"page": p}) for p in (1, 2)]
    for path, params in lists:
        js = get(path, params) or {}
        for d in js.get("data", []):
            a, rel = d.get("attributes", {}), d.get("relationships", {})
            base = (rel.get("base_token", {}).get("data", {}).get("id") or "").replace("solana_", "")
            liq = float(a.get("reserve_in_usd") or 0)
            if not base or base in SKIP_BASE or base in seen or liq < MIN_LIQ:
                continue
            seen.add(base)
            pools.append({"pool": a["address"], "base": base, "name": a.get("name", "?"), "liq": liq,
                          "created": a.get("pool_created_at")})
    return pools[:MAX_COINS]


def bars_for(pool):
    """~DAYS of 5-minute bars, oldest first: rows of [ts, open, high, low, close]."""
    f = os.path.join(CACHE, pool + ".json")
    if os.path.exists(f):
        return json.load(open(f))
    out, before = [], int(time.time())
    stop_at = before - DAYS * 86400
    while before > stop_at:
        js = get(f"/pools/{pool}/ohlcv/minute",
                 {"aggregate": 5, "limit": 1000, "before_timestamp": before, "currency": "usd"})
        rows = ((js or {}).get("data", {}).get("attributes", {}) or {}).get("ohlcv_list") or []
        if not rows:
            break
        out += [r[:5] for r in rows]
        before = int(min(r[0] for r in rows)) - 1
        if len(rows) < 1000:
            break
    out = sorted({int(r[0]): r for r in out if r[0] >= stop_at}.values())
    json.dump(out, open(f, "w"))
    return out


def synthetic_coins(n=40, seed=3):
    rng = np.random.default_rng(seed)
    coins = []
    for i in range(n):
        p, rows, t0 = 1.0, [], int(time.time()) - DAYS * 86400
        for k in range(DAYS * 288):
            o = p
            jump = rng.choice([0, -0.15, 0.12], p=[0.995, 0.003, 0.002])
            c = max(1e-9, o * (1 + rng.normal(0, 0.02) + jump))
            h, l = max(o, c) * (1 + abs(rng.normal(0, 0.02))), min(o, c) * (1 - abs(rng.normal(0, 0.02)))
            rows.append([t0 + k * 300, o, h, l, c]); p = c
        coins.append({"pool": f"syn{i}", "base": f"syn{i}", "name": f"SYN{i}", "liq": 80_000,
                      "created": None, "bars": rows})
    return coins


# ============================================================
# 2. The trades

def impact(amount, liq):
    return min(0.5, amount / (liq / 2) if liq else 0.5)


def entries(bars, liq, created_ts):
    """Bar indexes where the dip rule buys (before cooldowns)."""
    out = []
    for i in range(1, len(bars)):
        prev, c = bars[i - 1][4], bars[i][4]
        if prev <= 0:
            continue
        ch = (c / prev - 1) * 100
        if -MAX_DIP <= ch <= -MIN_DIP and liq >= MIN_LIQ and \
                (created_ts is None or bars[i][0] - created_ts >= MIN_AGE_MIN * 60):
            out.append(i)
    return out


def run_trade(bars, i, liq, x):
    """Buy at bar i's close, walk forward bar by bar. Returns (profit $, exit bar index, reason)."""
    eff = bars[i][4] * (1 + impact(SIZE, liq))
    tokens = SIZE * (1 - FEE) / eff
    cost_left, cash, half_done, sl = SIZE, 0.0, False, x["sl"]

    def val_pct(price, tok, cost):           # what the bot checks: value after the fee vs what was paid
        return (tok * price * (1 - FEE) / cost - 1) * 100

    def price_at(pct, tok, cost):            # the price where value hits pct
        return (1 + pct / 100) * cost / (tok * (1 - FEE))

    def sell(price, tok):
        gross = tok * price
        return gross * (1 - impact(gross, liq)) * (1 - FEE)

    last = min(len(bars) - 1, i + x["hold"] // BAR_MIN)
    for j in range(i + 1, last + 1):
        _, o, h, l, c = bars[j]
        # stop first (worst case); if the bar opened below the stop, sell at the open (a gap)
        if val_pct(l, tokens, cost_left) <= -sl:
            px = min(o, price_at(-sl, tokens, cost_left))
            return cash + sell(px, tokens) - SIZE, j, "stop"
        if x["half_at"] and not half_done and val_pct(h, tokens, cost_left) >= x["half_at"]:
            px = max(o, price_at(x["half_at"], tokens, cost_left))
            cash += sell(px, tokens / 2)
            tokens, cost_left, half_done = tokens / 2, cost_left / 2, True
            if x["be"]:
                sl = 0
        if val_pct(h, tokens, cost_left) >= x["tp"]:
            px = max(o, price_at(x["tp"], tokens, cost_left))
            return cash + sell(px, tokens) - SIZE, j, "take profit"
    return cash + sell(bars[last][4], tokens) - SIZE, last, "max hold"


def all_trades(coins, x):
    trades = []
    for coin in coins:
        bars, liq = coin["bars"], coin["liq"]
        free_at = -1
        for i in entries(bars, liq, coin.get("created_ts")):
            if i <= free_at:
                continue
            pnl, j, why = run_trade(bars, i, liq, x)
            trades.append({"coin": coin["name"], "t": bars[i][0], "pnl": pnl, "why": why})
            free_at = j + COOL_MIN // BAR_MIN       # cooldown counts from the sell
    return trades


def summary(trades, mid_t):
    if not trades:
        return {"n": 0}
    pnl = np.array([t["pnl"] for t in trades])
    by_coin = {}
    for t in trades:
        by_coin[t["coin"]] = by_coin.get(t["coin"], 0) + t["pnl"]
    top3 = set(sorted(by_coin, key=by_coin.get, reverse=True)[:3])
    rest = [t["pnl"] for t in trades if t["coin"] not in top3]
    h1 = [t["pnl"] for t in trades if t["t"] < mid_t]
    h2 = [t["pnl"] for t in trades if t["t"] >= mid_t]
    pct = lambda a: round(float(np.mean(a)) / SIZE * 100, 2) if len(a) else None
    whys = {}
    for t in trades:
        whys[t["why"]] = whys.get(t["why"], 0) + 1
    return {"n": len(trades), "avg%": pct(pnl), "win%": round(float((pnl > 0).mean()) * 100),
            "total$": round(float(pnl.sum()), 2), "half1_avg%": pct(h1), "half2_avg%": pct(h2),
            "no_top3_avg%": pct(rest), "worst$": round(float(pnl.min()), 2), "exits": whys}


# ============================================================
# 3. Run

if SYNTHETIC:
    coins = synthetic_coins()
else:
    print("Finding busy Solana coins with $30k+ pools...")
    coins = pick_pools()
    print(f"{len(coins)} coins. Downloading {DAYS} days of 5-minute prices (saved for re-runs)...")
    for k, c in enumerate(coins, 1):
        c["bars"] = bars_for(c["pool"])
        try:
            c["created_ts"] = int(np.datetime64(c["created"].replace("Z", "")).astype("datetime64[s]").astype(int)) \
                if c.get("created") else None
        except Exception:
            c["created_ts"] = None
        if k % 10 == 0:
            print(f"  {k}/{len(coins)}")
    coins = [c for c in coins if len(c["bars"]) > 300]

t_all = [b[0] for c in coins for b in c["bars"]]
first, last_t = min(t_all), max(t_all)
mid_t = (first + last_t) / 2
results = {name: summary(all_trades(coins, x), mid_t) for name, x in EXITS.items()}

base = results["NOW"]
verdicts = {}
for name, r in results.items():
    if name == "NOW" or not r.get("n") or not base.get("n"):
        continue
    ok = (r["avg%"] > 0 and r["avg%"] > base["avg%"] and (r["half1_avg%"] or -99) > (base["half1_avg%"] or -99)
          and (r["half2_avg%"] or -99) > (base["half2_avg%"] or -99)
          and (r["no_top3_avg%"] or -99) > (base["no_top3_avg%"] or -99))
    verdicts[name] = "PASS" if ok else "FAIL"

print("\n==================== RESULTS TO PASTE ====================")
print(f"VOID backtest v2 (partial take profit){' [SYNTHETIC TEST DATA]' if SYNTHETIC else ''}")
print(f"{len(coins)} coins, {time.strftime('%b %d', time.gmtime(first))} - "
      f"{time.strftime('%b %d %Y', time.gmtime(last_t))}, 5-minute bars, dip -10% to -25% entries, $50 trades")
for name, r in results.items():
    print(f"{name:10s} {json.dumps(r)}  {verdicts.get(name, 'baseline')}")
print("avg% = profit per trade after fees and price impact; no_top3 = without the 3 best coins")
print("==========================================================")
