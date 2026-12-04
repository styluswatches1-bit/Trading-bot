# Backtest v5 - DAY TRADING vs A COIN FLIP.
# Paste this whole file into ONE Google Colab cell and press Run.
#
# Part A (always runs, ~3-5 min): 20 years of DAILY prices from Yahoo. Tests trades that open and close
#   on the same day (buy at the open, sell at the close) plus a few one-night holds.
# Part B (optional, ~10-20 min): ~10 years of 5-MINUTE prices from Alpaca (2016-now). Tests opening-range
#   breakouts, the most-studied real day-trading setup. It asks for your Alpaca PAPER keys; press Enter
#   with nothing typed to skip it. The keys are only used in this Colab session; nothing is saved or printed.
# At the end, copy the RESULTS TO PASTE block and send it to Claude.
#
# What "beats a coin flip" means here:
#   For every strategy, the "coin flip" makes the SAME kind of trade (same stock, same entry time, same stop,
#   same exit) on RANDOM days instead of the days the strategy picks, 1,000 times over. If the strategy's
#   average trade is better than at least 95% of those 1,000 random versions, the timing really adds
#   something (p < 0.05). It must do that in BOTH the training years and the test years, make money after
#   trading costs in both, and then stay positive on a final exam (the most recent years) that is only
#   looked at for strategies that passed. Win rate (% of trades that made money) is shown too.
#   Long trades only (the bot never shorts). Costs: 0.03% per buy and per sell.

!pip -q install yfinance
import os, time, warnings, getpass
import numpy as np, pandas as pd, requests
warnings.filterwarnings("ignore")

SEED = 7
N_FLIPS = 1000
COST = 0.0003                  # per side; a round trip costs 0.06%
P_PASS = 0.05                  # must beat 95% of coin-flip runs
P_EXAM = 0.10                  # final exam: stay positive and beat 90% of coin-flip runs
DOLLARS_PER_TRADE = 10_000     # only used to turn % into $ per week

A_SYMS = ["SPY", "QQQ", "IWM", "DIA", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "JPM"]
A_START = "2004-01-01"
A_PERIODS = {"train 2005-2014": ("2005-01-01", "2014-12-31"), "test 2015-2022": ("2015-01-01", "2022-12-31")}
A_EXAM = ("2023-01-01", "2100-01-01")

B_SYMS = ["SPY", "QQQ", "AAPL", "MSFT", "NVDA", "TSLA"]
B_START = "2016-01-01"
B_PERIODS = {"train 2016-2020": ("2016-01-01", "2020-12-31"), "test 2021-2023": ("2021-01-01", "2023-12-31")}
B_EXAM = ("2024-01-01", "2100-01-01")

CACHE_DIR = "/content" if os.path.isdir("/content") else "."
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))   # self-test with fake prices (not for real use)


# ============================================================
# Shared test: strategy vs coin flip

def coin_flip_test(table, rng):
    """table: rows of one strategy = sym, date, base (the same trade on that day), sig (strategy picks the day),
    ret (the strategy's trade return when sig). Coin flip = the base trade on the same NUMBER of random days
    per symbol. Returns stats dict."""
    picked = table[table.sig & table.ret.notna()]
    n = len(picked)
    if n < 20 or n > 0.9 * table.base.notna().sum():   # too few trades, or trades almost every day
        return dict(n=n, avg=np.nan, win=np.nan, p=np.nan, coin_avg=np.nan, coin_win=np.nan, per_week=np.nan)
    avg = picked.ret.mean()
    sims = np.zeros(N_FLIPS)
    sim_win = np.zeros(N_FLIPS)
    for sym, k in picked.groupby("sym").size().items():
        pool = table.loc[(table.sym == sym) & table.base.notna(), "base"].to_numpy()
        if len(pool) == 0:
            continue
        k = min(k, len(pool))
        draws = np.array([rng.choice(pool, size=k, replace=False) for _ in range(N_FLIPS)])
        sims += draws.sum(axis=1)
        sim_win += (draws > 0).sum(axis=1)
    sims /= n
    sim_win /= n
    weeks = max(table.date.nunique() / 5.0, 1.0)
    return dict(n=n, avg=avg, win=(picked.ret > 0).mean(), p=(sims >= avg).mean(),
                coin_avg=sims.mean(), coin_win=sim_win.mean(),
                per_week=avg * DOLLARS_PER_TRADE * n / weeks)


def judge(name, table, periods, exam, rng):
    out = {"name": name}
    ok = True
    for label, (s, e) in periods.items():
        t = table[(table.date >= s) & (table.date <= e)]
        st = coin_flip_test(t, rng)
        out[label] = st
        ok = ok and st["n"] >= 20 and st["avg"] > 0 and st["p"] < P_PASS
    out["passed_both"] = ok
    if ok:   # final exam only for strategies that passed both periods
        t = table[(table.date >= exam[0]) & (table.date <= exam[1])]
        st = coin_flip_test(t, rng)
        out["exam"] = st
        out["verdict"] = "PASS" if (st["n"] >= 20 and st["avg"] > 0 and st["p"] < P_EXAM) else "FAILED EXAM"
    else:
        out["verdict"] = "fail"
    return out


def line(st):
    if st["n"] < 20 or np.isnan(st["avg"]):
        return f"n={st['n']} (too few trades)"
    return (f"n={st['n']} avg {st['avg']*100:+.3f}%/trade win {st['win']*100:.0f}% | "
            f"coin {st['coin_avg']*100:+.3f}% win {st['coin_win']*100:.0f}% | p={st['p']:.3f} | "
            f"${st['per_week']:+.0f}/wk at ${DOLLARS_PER_TRADE//1000}k/trade")


# ============================================================
# PART A - daily prices

def load_daily():
    if SYNTHETIC:
        rng = np.random.default_rng(1)
        idx = pd.bdate_range(A_START, "2026-12-01")
        frames = {}
        for s in A_SYMS:
            night = rng.normal(0.0002, 0.006, len(idx))      # close -> next open
            day = rng.normal(0.0001, 0.010, len(idx))        # open -> close, independent of the gap
            o = 100 * np.exp(np.cumsum(night) + np.r_[0, np.cumsum(day)[:-1]])
            c = o * np.exp(day)
            h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.004, len(idx))))
            l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.004, len(idx))))
            frames[s] = pd.DataFrame({"Open": o, "High": h, "Low": l, "Close": c}, index=idx)
        px = pd.concat(frames, axis=1).swaplevel(axis=1)
        return px["Open"], px["Close"]
    import yfinance as yf
    px = yf.download(A_SYMS, start=A_START, auto_adjust=True, progress=False, threads=True)
    return px["Open"][A_SYMS], px["Close"][A_SYMS]


def rsi2(c):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1/2, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1/2, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def part_a():
    O, C = load_daily()
    print("Part A prices:", C.shape, C.index[0].date(), "to", C.index[-1].date())
    pc = C.shift(1)
    spy_on = (C["SPY"] > C["SPY"].rolling(200).mean()).shift(1).fillna(False).astype(bool)  # yesterday's filter
    gap = O / pc - 1
    intraday = C / O - 1 - 2 * COST                    # buy open, sell same day's close
    overnight = O.shift(-1) / C - 1 - 2 * COST         # buy close, sell next open
    next_close = C.shift(-1) / C - 1 - 2 * COST        # buy close, sell next close
    down = C < pc
    three_down = down.shift(1) & down.shift(2) & down.shift(3)   # 3 down closes before today's open
    above200 = C > C.rolling(200).mean()
    day_chg = C / pc - 1

    tests = [
        ("A1 gap down 1%+: buy open, sell close", gap <= -0.01, intraday),
        ("A2 gap down 0.5%+: buy open, sell close", gap <= -0.005, intraday),
        ("A3 gap up 0.5%+: buy open, sell close", gap >= 0.005, intraday),
        ("A4 gap up 1%+: buy open, sell close", gap >= 0.01, intraday),
        ("A5 after 3 down days: buy open, sell close", three_down.fillna(False), intraday),
        ("A6 down 1%+ day: buy close, sell next open", day_chg <= -0.01, overnight),
        ("A7 RSI(2)<10 above 200d: buy close, sell next close", (rsi2(C) < 10) & above200, next_close),
        ("A8 up 1%+ day: buy close, sell next open", day_chg >= 0.01, overnight),
        ("A0 CONTROL odd calendar dates: buy open, sell close (meaningless; should fail)",
         pd.DataFrame(np.repeat((C.index.day % 2 == 1)[:, None], C.shape[1], axis=1),
                      index=C.index, columns=C.columns), intraday),
    ]
    rng = np.random.default_rng(SEED)
    results = []
    for name, sig, ret in tests:
        for filt in (False, True):
            if filt and name.startswith("A0"):
                continue
            s = sig.fillna(False).astype(bool)
            if filt:
                s = s & np.repeat(spy_on.to_numpy()[:, None], s.shape[1], axis=1)
            table = pd.DataFrame({
                "sym": np.repeat(np.array(C.columns)[None, :], len(C), axis=0).ravel(),
                "date": np.repeat(C.index.to_numpy(), C.shape[1]),
                "base": ret.to_numpy().ravel(),
                "sig": s.to_numpy().ravel(),
                "ret": ret.to_numpy().ravel(),
            })
            table["date"] = pd.to_datetime(table.date)
            results.append(judge(name + (" + SPY>200d filter" if filt else ""), table, A_PERIODS, A_EXAM, rng))
    return results


# ============================================================
# PART B - 5-minute prices from Alpaca (opening-range breakouts)

def alpaca_bars(sym, key, secret):
    path = f"{CACHE_DIR}/bars5_{sym}.csv"
    if os.path.exists(path):
        return pd.read_csv(path, parse_dates=["t"])
    end = (pd.Timestamp.utcnow() - pd.Timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")
    params = {"timeframe": "5Min", "start": B_START + "T00:00:00Z", "end": end, "limit": 10000,
              "adjustment": "split", "feed": "sip"}
    hdr = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}
    rows, pages = [], 0
    while True:
        r = requests.get(f"https://data.alpaca.markets/v2/stocks/{sym}/bars", params=params, headers=hdr, timeout=60)
        if r.status_code == 429:
            time.sleep(3)
            continue
        if r.status_code in (401, 403):
            raise SystemExit("Alpaca said the keys are not allowed (" + str(r.status_code) + "). Check the paper keys.")
        r.raise_for_status()
        j = r.json()
        rows += j.get("bars") or []
        pages += 1
        tok = j.get("next_page_token")
        if not tok:
            break
        params["page_token"] = tok
    df = pd.DataFrame(rows)[["t", "o", "h", "l", "c"]]
    df["t"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    df.to_csv(path, index=False)
    print(f"  {sym}: {len(df):,} bars ({pages} pages)")
    return df


def synthetic_bars(sym):
    rng = np.random.default_rng(abs(hash(sym)) % 2**32)
    days = pd.bdate_range(B_START, "2026-12-01")
    out, p = [], 100.0
    for d in days:
        t = pd.date_range(d + pd.Timedelta(hours=9, minutes=30), periods=78, freq="5min")
        c = p * np.exp(np.cumsum(rng.normal(0, 0.0015, 78)))
        o = np.r_[p * np.exp(rng.normal(0, 0.004)), c[:-1]]
        h = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.0007, 78)))
        l = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.0007, 78)))
        out.append(pd.DataFrame({"t": t, "o": o, "h": h, "l": l, "c": c}))
        p = c[-1]
    return pd.concat(out, ignore_index=True)


def walk_long(o, h, l, c, i0, entry, stop, target=None):
    """Long from bar i0 at `entry` until the stop, the target, or the close. Stop is checked before the
    target inside a bar (the cautious choice), and a bar that opens past a level fills at its open."""
    for i in range(i0, len(o)):
        if i > i0 and o[i] <= stop:
            return o[i]
        if l[i] <= stop:
            return stop
        if target is not None and h[i] >= target:
            return o[i] if (i > i0 and o[i] >= target) else target
    return c[-1]


def day_trades(df):
    """One row per day: base and strategy returns for each opening-range setup."""
    df = df[(df.t.dt.time >= pd.Timestamp("09:30").time()) & (df.t.dt.time <= pd.Timestamp("15:55").time())]
    rows = []
    for d, g in df.groupby(df.t.dt.normalize()):
        if len(g) < 60 or g.t.iloc[0].time() != pd.Timestamp("09:30").time():
            continue
        o, h, l, c = (g[k].to_numpy() for k in "ohlc")
        r = {"date": d, "close": c[-1]}
        # B1/B2: first 5-min candle. Coin = enter 09:35 open on any day, stop = first candle low.
        entry, stop = o[1], l[0]
        if entry > stop:
            ex = walk_long(o, h, l, c, 1, entry, stop)
            r["b1_base"] = ex / entry - 1 - 2 * COST
            tgt = entry + 10 * (entry - stop)
            r["b2_base"] = walk_long(o, h, l, c, 1, entry, stop, tgt) / entry - 1 - 2 * COST
            r["b1_sig"] = c[0] > o[0]
        # B3/B4: opening range of 15 / 30 minutes; buy the first break above its high, stop at its low.
        for key, nb in (("b3", 3), ("b4", 6)):
            hi, lo = h[:nb].max(), l[:nb].min()
            if o[nb] > lo:
                r[key + "_base"] = walk_long(o, h, l, c, nb, o[nb], lo) / o[nb] - 1 - 2 * COST
            for i in range(nb, len(o) - 1):
                if h[i] > hi:
                    e = max(hi, o[i])
                    if e > lo:
                        r[key + "_ret"] = walk_long(o, h, l, c, i, e, lo) / e - 1 - 2 * COST
                    break
        rows.append(r)
    return pd.DataFrame(rows)


def part_b(key, secret):
    per_sym = {}
    for s in B_SYMS:
        bars = synthetic_bars(s) if SYNTHETIC else alpaca_bars(s, key, secret)
        per_sym[s] = day_trades(bars)
        print(f"  {s}: {len(per_sym[s])} trading days")
    spy = per_sym["SPY"].set_index("date")["close"]
    spy_on = (spy > spy.rolling(200).mean()).shift(1).fillna(False).astype(bool)

    def table(base_col, sig_fn, ret_col, filt):
        parts = []
        for s, t in per_sym.items():
            t = t.copy()
            for col in (base_col, ret_col):
                if col not in t:
                    t[col] = np.nan
            sig = sig_fn(t)
            if filt:
                sig = sig & t.date.map(spy_on).fillna(False).astype(bool)
            parts.append(pd.DataFrame({"sym": s, "date": t.date, "base": t[base_col],
                                       "sig": sig.astype(bool), "ret": t[ret_col]}))
        return pd.concat(parts, ignore_index=True)

    green = lambda t: t.get("b1_sig", pd.Series(False, index=t.index)).fillna(False).astype(bool)
    has = lambda col: (lambda t: t[col].notna() if col in t else pd.Series(False, index=t.index))
    tests = [
        ("B1 5-min ORB: green first candle, buy 09:35, stop candle low, sell 4pm", "b1_base", green, "b1_base"),
        ("B2 same as B1 with a 10R profit target", "b2_base", green, "b2_base"),
        ("B3 15-min range breakout: buy above high, stop at low, sell 4pm", "b3_base", has("b3_ret"), "b3_ret"),
        ("B4 30-min range breakout: buy above high, stop at low, sell 4pm", "b4_base", has("b4_ret"), "b4_ret"),
    ]
    rng = np.random.default_rng(SEED + 1)
    results = []
    for name, base, sig_fn, ret in tests:
        for filt in (False, True):
            results.append(judge(name + (" + SPY>200d filter" if filt else ""),
                                 table(base, sig_fn, ret, filt), B_PERIODS, B_EXAM, rng))
    return results


# ============================================================
# Run and report

print("Part A: downloading daily prices...")
res_a = part_a()

if SYNTHETIC:
    key = secret = "synthetic"
else:
    key = getpass.getpass("Alpaca PAPER key ID for Part B (press Enter to skip): ").strip()
    secret = getpass.getpass("Alpaca PAPER secret key: ").strip() if key else ""
res_b = []
if key and secret:
    print("Part B: downloading 5-minute prices (first run is slow; re-runs use the saved files)...")
    res_b = part_b(key, secret)

print()
print("===== RESULTS TO PASTE (v5 day trading) =====")
print(f"Costs {COST*100:.2f}%/side, {N_FLIPS} coin flips, pass = avg>0 and p<{P_PASS} in BOTH periods, "
      f"then exam avg>0 and p<{P_EXAM}. Long only." + ("  [SYNTHETIC SELF-TEST DATA]" if SYNTHETIC else ""))
for part, res in (("PART A (daily, 12 symbols)", res_a), ("PART B (5-min, 6 symbols)", res_b)):
    if not res:
        print(f"\n{part}: skipped")
        continue
    print(f"\n{part}")
    for r in res:
        print(f"- {r['name']}: {r['verdict']}")
        for k, v in r.items():
            if isinstance(v, dict):
                print(f"    {k}: {line(v)}")
passed = [r["name"] for r in res_a + res_b if r["verdict"] == "PASS"]
print("\nBEAT THE COIN FLIP (all checks + final exam):", passed if passed else "NONE")
print("===== END =====")
