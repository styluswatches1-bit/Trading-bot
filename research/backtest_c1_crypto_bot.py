# Crypto backtest c1 - the crypto bot's buy and sell rules on ~3 months of real Solana prices.
# Paste this whole file into ONE Google Colab cell and press Run. No keys needed.
# About 25-40 minutes the first time (GeckoTerminal's free data allows ~30 requests a minute);
# re-runs in the same Colab session reuse the saved prices. At the end, copy the RESULTS TO PASTE block.
#
# Two groups of coins, tested separately:
#   BIG:  pools with $1M+ in them and 60+ days old (SOL, JUP, BONK, WIF and similar)
#   SMALL: everything else that trades a lot on Solana right now (mostly memecoins)
# The bot's rules, copied from crypto/config.py and crypto/signals.py (with 15-minute price bars):
#   BUY (checked every 30 min): 1h rise between +1% and +80%, 24h rise under +300%, last bar not falling
#     more than 3%, $10k+ volume in the last hour, coin at least 2 hours old. Highest score first.
#   SELL: stop-loss -15%, trailing stop 12% once up 20%, take profit +60%, sell after 48 hours.
#   Wallet: $20, $2 per coin, at most 3 coins, no rebuying a coin for 24h, no buys after losing $5 in a day,
#     stop for good under $10. Costs: 1.5% per buy and per sell (pool fee + slippage + the $0.02 network fee,
#     which alone is 1% of a $2 trade).
#   Stops are tested two ways: checked only every 30 minutes (the old bot) and checked all the time
#     (today's 30-second watch), to show what the fix is worth.
# Coin flip: the same trades on the same coins at RANDOM times (1,000 runs). Pass = profit after costs
# AND better than 95% of the random runs.
# What it CAN'T copy: the buyers-vs-sellers count, the pool-size and rug checks, and DexScreener's
# trending list (only today's busy coins can be looked up). Coins that died and vanished are missing, so
# results are probably TOO GOOD, especially for SMALL. If it fails anyway, that is a strong "no".

!pip -q install requests
import os, time, json, math, warnings
import numpy as np, pandas as pd, requests
warnings.filterwarnings("ignore")

DAYS = 90
BAR_MIN = 15
N_POOL_PAGES = 5              # 20 pools per page, busiest first
COST = 0.015                  # per side
SEED, N_FLIPS = 9, 1000
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
CACHE = "/content/c1_cache" if os.path.isdir("/content") else "c1_cache"
os.makedirs(CACHE, exist_ok=True)
API = "https://api.geckoterminal.com/api/v2/networks/solana"
SKIP_BASE = {"EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",      # USDC
             "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}      # USDT
WATCHLIST = ["DezXAZ8z7PeRBVQDeSLQs1GPWAHZqTKoPSnZq7hp9oM1",      # BONK
             "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",       # JUP
             "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",      # WIF
             "So11111111111111111111111111111111111111112"]       # SOL (the bot skips it; here as a yardstick)

# bot settings (crypto/config.py)
STOP, TRAIL_START, TRAIL, TAKE, MAX_HOLD_H = 0.15, 0.20, 0.12, 0.60, 48
MIN_VOL_H1, MIN_H1, MAX_H1, MAX_H24, MIN_M5 = 10_000, 0.01, 0.80, 3.00, -0.03
START, SIZE, MAX_OPEN, DAILY_LOSS, KILL, COOLDOWN_H, MIN_AGE_H = 20.0, 2.0, 3, 5.0, 10.0, 24, 2
BARS_H = 60 // BAR_MIN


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
            r = requests.get(API + path, params=params, timeout=30, headers={"Accept": "application/json"})
        except requests.RequestException:
            time.sleep(5)
            continue
        if r.status_code == 429:
            time.sleep(30)
            continue
        if r.status_code != 200:
            return None
        return r.json()
    return None


def pool_row(p, group_hint=None):
    a = p["attributes"]
    base = p["relationships"]["base_token"]["data"]["id"].replace("solana_", "")
    created = pd.to_datetime(a.get("pool_created_at"), utc=True, errors="coerce")
    liq = float(a.get("reserve_in_usd") or 0)
    age_d = (pd.Timestamp.now(tz="UTC") - created).days if pd.notna(created) else 0
    return {"pool": a["address"], "name": a.get("name", "?"), "base": base, "liq": liq, "created": created,
            "group": group_hint or ("BIG" if liq >= 1_000_000 and age_d >= 60 else "SMALL")}


def list_pools():
    path = f"{CACHE}/pools.csv"
    if os.path.exists(path):
        return pd.read_csv(path, parse_dates=["created"])
    rows = []
    for page in range(1, N_POOL_PAGES + 1):
        j = get("/pools", {"page": page, "sort": "h24_volume_usd_desc"})
        rows += [pool_row(p) for p in (j or {}).get("data", [])]
    for page in (1, 2):
        j = get("/trending_pools", {"page": page})
        rows += [pool_row(p) for p in (j or {}).get("data", [])]
    for mint in WATCHLIST:
        j = get(f"/tokens/{mint}/pools", {"page": 1})
        ps = [pool_row(p) for p in (j or {}).get("data", [])]
        ps = [r for r in ps if r["base"] == mint]
        if ps:
            best = max(ps, key=lambda r: r["liq"])
            best["group"] = "BIG"
            rows.append(best)
    df = pd.DataFrame(rows)
    df = df[~df.base.isin(SKIP_BASE)]
    df = df.sort_values("liq", ascending=False).drop_duplicates("base")   # one pool per coin: the deepest
    df.to_csv(path, index=False)
    return df


# ============================================================
# 2. Prices: 15-minute bars for the last DAYS days

def bars(pool):
    path = f"{CACHE}/{pool}.csv"
    if os.path.exists(path):
        return pd.read_csv(path, parse_dates=["t"])
    out, before = [], None
    oldest = time.time() - DAYS * 86400
    for _ in range(DAYS * 24 * 60 // BAR_MIN // 1000 + 2):     # never more pages than 90 days can need
        params = {"aggregate": BAR_MIN, "limit": 1000, "currency": "usd", "token": "base"}
        if before:
            params["before_timestamp"] = int(before)
        j = get(f"/pools/{pool}/ohlcv/minute", params)
        rows = (((j or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
        if not rows:
            break
        out += rows
        new_before = min(r[0] for r in rows)
        if (before is not None and new_before >= before) or new_before <= oldest or len(rows) < 1000:
            break                                                # no older data, or the site repeated itself
        before = new_before
    df = pd.DataFrame(out, columns=["ts", "o", "h", "l", "c", "v"]).drop_duplicates("ts")
    df = df[df.ts >= oldest].sort_values("ts")
    df["t"] = pd.to_datetime(df.ts, unit="s", utc=True)
    df = df[["t", "o", "h", "l", "c", "v"]]
    df.to_csv(path, index=False)
    return df


def synthetic_universe():
    rng = np.random.default_rng(4)
    idx = pd.date_range(pd.Timestamp.now(tz="UTC").floor("D") - pd.Timedelta(days=DAYS), periods=DAYS * 96, freq="15min")
    pools, data = [], {}
    for i in range(60):
        big = i < 15
        vol = 0.006 if big else 0.03
        r = rng.normal(0, vol, len(idx))
        if not big and rng.random() < 0.4:                         # some small coins die
            k = rng.integers(len(idx) // 4, len(idx))
            r[k] = -0.9
            r[k + 1:] = rng.normal(-0.002, vol / 3, len(idx) - k - 1)
        c = 1.0 * np.exp(np.cumsum(r))
        o = np.r_[c[0], c[:-1]]
        h = np.maximum(o, c) * (1 + abs(rng.normal(0, vol / 2, len(idx))))
        l = np.minimum(o, c) * (1 - abs(rng.normal(0, vol / 2, len(idx))))
        v = abs(rng.normal(8000 if big else 4000, 3000, len(idx)))
        name = f"P{i:02d}"
        pools.append({"pool": name, "name": name, "base": name, "liq": 5e6 if big else 1e5,
                      "created": idx[0], "group": "BIG" if big else "SMALL"})
        data[name] = pd.DataFrame({"t": idx, "o": o, "h": h, "l": l, "c": c, "v": v})
    return pd.DataFrame(pools), data


# ============================================================
# 3. Signals (same rules as crypto/signals.py, on 15-minute bars)

def signals(df, created):
    c, v = df.c.to_numpy(), df.v.to_numpy()
    n = len(c)
    h1 = np.full(n, np.nan); h24 = np.full(n, np.nan); m5 = np.full(n, np.nan); vol = np.full(n, np.nan)
    h1[BARS_H:] = c[BARS_H:] / c[:-BARS_H] - 1
    k = 24 * BARS_H
    h24[k:] = c[k:] / c[:-k] - 1
    m5 = c / df.o.to_numpy() - 1
    vol[BARS_H - 1:] = np.convolve(v, np.ones(BARS_H), "valid")
    t = df.t
    on_run = ((t + pd.Timedelta(minutes=BAR_MIN)).dt.minute % 30 == 0).to_numpy()  # bar closes at :00 or :30
    first = t.iloc[0] if pd.isna(created) else max(t.iloc[0], created)
    old_enough = (t >= first + pd.Timedelta(hours=MIN_AGE_H)).to_numpy()
    h24_ok = np.where(np.isnan(h24), True, h24 <= MAX_H24)
    with np.errstate(invalid="ignore"):
        sig = (on_run & old_enough & (vol >= MIN_VOL_H1) & (h1 >= MIN_H1) & (h1 <= MAX_H1) & h24_ok & (m5 >= MIN_M5))
    score = np.minimum(np.nan_to_num(h1) * 100, 40) + 5 * np.log10(np.maximum(np.nan_to_num(vol), 1))
    return sig, score, on_run


# ============================================================
# 4. One trade: enter at the next bar's open, exit by the bot's rules

ARR, MEMO = {}, {}

def arrays(pool):
    if pool not in ARR:
        df = data[pool]
        ARR[pool] = (df.o.to_numpy(float), df.h.to_numpy(float), df.l.to_numpy(float), df.c.to_numpy(float),
                     ((df.t + pd.Timedelta(minutes=BAR_MIN)).dt.minute % 30 == 0).to_numpy())
    return ARR[pool]


def trade(pool, i, fast):
    """Buy at bar i+1 open. fast=True: stops are hit inside a bar (30-second watching).
    fast=False: exits only checked at :00/:30 bar closes (old bot). Returns (exit bar, return after costs)."""
    key = (pool, i, fast)
    if key not in MEMO:
        MEMO[key] = _trade(pool, i, fast)
    return MEMO[key]


def _trade(pool, i, fast):
    o, h, l, c, run_close = arrays(pool)
    e = i + 1
    if e >= len(o) or not o[e] > 0:
        return None
    entry, peak = o[e], o[e]
    max_bars = MAX_HOLD_H * BARS_H
    for j in range(e, min(len(o), e + max_bars + 1)):
        if fast:
            level = entry * (1 - STOP)
            if peak >= entry * (1 + TRAIL_START):
                level = max(level, peak * (1 - TRAIL))
            if o[j] <= level and j > e:
                px = o[j]
            elif l[j] <= level:
                px = level
            elif h[j] >= entry * (1 + TAKE):
                px = max(entry * (1 + TAKE), o[j]) if j > e else entry * (1 + TAKE)
            else:
                peak = max(peak, h[j])
                if j == e + max_bars or j == len(o) - 1:
                    px = c[j]
                else:
                    continue
        else:
            if not run_close[j] and j < len(o) - 1 and j < e + max_bars:
                continue
            peak = max(peak, c[j])
            pct = c[j] / entry - 1
            if not (pct <= -STOP or pct >= TAKE or (peak >= entry * (1 + TRAIL_START) and c[j] <= peak * (1 - TRAIL))
                    or j >= e + max_bars or j == len(o) - 1):
                continue
            px = c[j]
        return j, px * (1 - COST) / (entry * (1 + COST)) - 1
    return None


# ============================================================
# 5. The $20 wallet with the bot's money rules, and the coin flip

def wallet(events, data, fast):
    """events: list of (time, pool, bar i, score). Plays them in time order with the wallet rules."""
    cash, open_, trades, halted = START, [], [], False
    cool, day, day_loss = {}, None, 0.0
    for tm, pool, i, sc in sorted(events, key=lambda e: (e[0], -e[3])):
        if tm.date() != day:
            day, day_loss = tm.date(), 0.0
        for p in [p for p in open_ if p["exit_t"] <= tm]:                 # settle exits up to now
            open_.remove(p)
            cash += SIZE * (1 + p["ret"])
            trades.append(p["ret"])
            cool[p["pool"]] = p["exit_t"] + pd.Timedelta(hours=COOLDOWN_H)
            if p["exit_t"].date() == day:
                day_loss += -min(0.0, SIZE * p["ret"])
        equity = cash + SIZE * len(open_)
        halted = halted or equity < KILL
        if halted or day_loss >= DAILY_LOSS or len(open_) >= MAX_OPEN or cash < SIZE:
            continue
        if any(p["pool"] == pool for p in open_) or cool.get(pool, tm) > tm:
            continue
        r = trade(pool, i, fast)
        if r is None:
            continue
        j, ret = r
        cash -= SIZE
        open_.append({"pool": pool, "ret": ret, "exit_t": data[pool].t.iloc[j]})
    for p in open_:
        cash += SIZE * (1 + p["ret"])
        trades.append(p["ret"])
    return cash, np.array(trades)


def one_at_a_time(events, fast):
    """Per coin, the signals the bot could really take: one trade at a time, then a 24h cooldown."""
    taken, free_at = [], {}
    for tm, p, i, sc in sorted(events, key=lambda e: e[0]):
        if i < free_at.get(p, -1):
            continue
        r = trade(p, i, fast)
        if r is None:
            continue
        taken.append((p, r[1]))
        free_at[p] = r[0] + COOLDOWN_H * BARS_H
    return taken


def coin_flip(events, on_runs, data, fast, rng):
    """Each coin's real trades vs the same number of trades at random :00/:30 times on that coin."""
    taken = one_at_a_time(events, fast)
    real = np.array([r for _, r in taken])
    if len(real) < 20:
        return real, np.nan, np.nan
    per_pool = {}
    for p, _ in taken:
        per_pool[p] = per_pool.get(p, 0) + 1
    pools_ret = {p: np.array([r[1] for r in (trade(p, i, fast) for i in on_runs[p]) if r]) for p in per_pool}
    sims = np.zeros(N_FLIPS)
    for p, k in per_pool.items():
        pool = pools_ret[p]
        if len(pool) == 0:
            continue
        sims += rng.choice(pool, size=(N_FLIPS, k), replace=True).sum(axis=1)
    sims /= len(real)
    return real, sims.mean(), (sims >= real.mean()).mean()


# ============================================================
# 6. Run

if SYNTHETIC:
    pools, data = synthetic_universe()
else:
    print("Finding coins...")
    pools = list_pools()
    print(len(pools), "coins:", (pools.group == "BIG").sum(), "BIG,", (pools.group == "SMALL").sum(), "SMALL")
    print("Downloading 15-minute prices (slow: free data is limited to ~30 requests a minute)...")
    data = {}
    for k, r in enumerate(pools.itertuples()):
        try:
            df = bars(r.pool)
        except Exception as e:
            print("  skip", r.name, e)
            continue
        if len(df) > 200:
            data[r.pool] = df.reset_index(drop=True)
        print(f"  {k + 1}/{len(pools)} {r.name}: {len(df)} price bars", flush=True)
pools = pools[pools.pool.isin(data)]

rng = np.random.default_rng(SEED)
results = {}
for group in ("BIG", "SMALL"):
    g = pools[pools.group == group]
    events, on_runs = [], {}
    for r in g.itertuples():
        df = data[r.pool]
        sig, score, on_run = signals(df, r.created)
        on_runs[r.pool] = list(np.where(on_run)[0])
        events += [(df.t.iloc[i], r.pool, i, score[i]) for i in np.where(sig)[0]]
    out = {"coins": len(g), "signals": len(events)}
    for mode, fast in (("30-sec watch (bot now)", True), ("30-min checks (old)", False)):
        real, coin_avg, p = coin_flip(events, on_runs, data, fast, rng)
        cash, wt = wallet(events, data, fast)
        out[mode] = dict(n=len(real), avg=real.mean() if len(real) else np.nan,
                         win=(real > 0).mean() if len(real) else np.nan,
                         worst=real.min() if len(real) else np.nan, coin=coin_avg, p=p,
                         wallet=cash, wallet_trades=len(wt))
    # buy-and-hold yardstick: equal money in every coin of the group for the whole period
    bh = [data[p].c.iloc[-1] / data[p].c.iloc[0] - 1 for p in g.pool]
    out["hold"] = float(np.median(bh)) if bh else np.nan
    results[group] = out
    print("done:", group)

print()
print("===== RESULTS TO PASTE (crypto c1) =====")
span = pd.concat([d.t for d in data.values()])
print(f"{span.min().date()} to {span.max().date()}, 15-min bars, costs {COST*100:.1f}%/side, $20 wallet, $2/coin."
      + ("  [SYNTHETIC SELF-TEST DATA]" if SYNTHETIC else ""))
for group, out in results.items():
    print(f"\n{group}: {out['coins']} coins, {out['signals']} buy signals | buy-and-hold median coin {out['hold']*100:+.0f}%")
    for mode in ("30-sec watch (bot now)", "30-min checks (old)"):
        s = out[mode]
        if s["n"] < 20:
            print(f"  {mode}: too few trades ({s['n']})")
            continue
        verdict = "PASS" if (s["avg"] > 0 and s["p"] < 0.05) else "fail"
        print(f"  {mode}: {verdict} | {s['n']} trades, avg {s['avg']*100:+.2f}%/trade, win {s['win']*100:.0f}%, "
              f"worst {s['worst']*100:.0f}% | coin flip {s['coin']*100:+.2f}%, p={s['p']:.3f} | "
              f"$20 wallet -> ${s['wallet']:.2f} ({s['wallet_trades']} trades)")
print("===== END =====")
