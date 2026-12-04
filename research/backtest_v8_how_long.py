# Backtest v8 - HOW LONG UNTIL PAPER RESULTS MEAN ANYTHING?
# Paste this whole file into ONE Google Colab cell and press Run. No keys needed.
# If you ran v7 in this same Colab session, the upgrade list is reused (~3-5 min). Otherwise ~15-20 min.
# At the end, copy the RESULTS TO PASTE block and send it to Claude.
#
# It takes the bot's backtested daily results (version D rules on analyst upgrades, 2015-now) and replays
# random stretches of them thousands of times (keeping 2-week chunks together, and keeping each day lined up
# with what SPY did that day). For each trial length it answers:
#   1. If the bot really is as good as the backtest, how often does it still LOOK bad (down, or behind SPY)?
#   2. If the bot had NO edge at all (same ups and downs, average return of zero), how often would it LOOK
#      as good as a typical result for the real bot? That is the "fooled by luck" chance.
#   3. How often does it hit the 10% drop that is your real-money limit?
# Then: how many weeks until luck fools you less than 1 time in 20.
# Note: the live bot trades less often than this backtest so far, so real-life numbers are likely LONGER.

!pip -q install yfinance lxml
import io, os, time, math, warnings
import numpy as np, pandas as pd, requests
warnings.filterwarnings("ignore")

START = "2012-01-01"
PERIODS = {"2015-2020": ("2015-01-01", "2020-12-31"), "2021-now": ("2021-01-01", "2100-01-01")}
EXTRA = ("2013-01-01", "2014-12-31")
COST = 0.0005                 # 0.05% per buy and per sell
RISK_PCT = 0.01
START_EQUITY = 100_000.0
BRAKE = 0.90
N_RANDOM = 20
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
CACHE = "/content/upgrades.csv" if os.path.isdir("/content") else "upgrades.csv"


# ============================================================
# 1. Stock list and prices

if SYNTHETIC:
    rng0 = np.random.default_rng(3)
    tickers = ["S%03d" % i for i in range(80)]
    idx = pd.bdate_range(START, "2026-12-01")
    mats = {k: {} for k in ("Open", "High", "Low", "Close", "Volume")}
    for t in tickers + ["SPY"]:
        night, day = rng0.normal(0.0002, 0.006, len(idx)), rng0.normal(0.0002, 0.012, len(idx))
        o = 50 * np.exp(np.cumsum(night) + np.r_[0, np.cumsum(day)[:-1]])
        c = o * np.exp(day)
        mats["Open"][t], mats["Close"][t] = o, c
        mats["High"][t] = np.maximum(o, c) * (1 + abs(rng0.normal(0, 0.005, len(idx))))
        mats["Low"][t] = np.minimum(o, c) * (1 - abs(rng0.normal(0, 0.005, len(idx))))
        mats["Volume"][t] = np.full(len(idx), 2e6)
    O, H, L, C, V = (pd.DataFrame(mats[k], index=idx) for k in ("Open", "High", "Low", "Close", "Volume"))
else:
    import yfinance as yf
    html = requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
                        headers={"User-Agent": "Mozilla/5.0 (backtest notebook)"}).text
    tickers = sorted(pd.read_html(io.StringIO(html))[0]["Symbol"].str.replace(".", "-", regex=False).tolist())
    print(len(tickers), "tickers. Downloading prices...")
    px = yf.download(tickers + ["SPY"], start=START, auto_adjust=True, progress=False, threads=True)
    O, H, L, C, V = (px[k] for k in ["Open", "High", "Low", "Close", "Volume"])
keep = C.columns[C.notna().sum() > 250]
O, H, L, C, V = (d[keep] for d in (O, H, L, C, V))
print("price table:", C.shape, C.index[0].date(), "to", C.index[-1].date())


# ============================================================
# 2. Analyst upgrade history (slowest step; saved so re-runs are instant)

if SYNTHETIC:
    ev = pd.DataFrame({"ticker": rng0.choice(tickers, 6000),
                       "date": rng0.choice(C.index[250:], 6000)})
    ups = ev.assign(action="up")
elif os.path.exists(CACHE):
    ups = pd.read_csv(CACHE, parse_dates=["date"])
else:
    print("Downloading analyst upgrade history (~5-10 min)...")
    rows = []
    for i, t in enumerate([t for t in keep if t != "SPY"]):
        for attempt in range(2):
            try:
                ud = yf.Ticker(t).upgrades_downgrades
                if ud is not None and len(ud):
                    ud = ud.reset_index()
                    d = pd.to_datetime(ud["GradeDate"])
                    if d.dt.tz is not None:
                        d = d.dt.tz_convert("America/New_York").dt.tz_localize(None)
                    rows.append(pd.DataFrame({"ticker": t, "date": d.dt.normalize(),
                                              "firm": ud.get("Firm"), "action": ud.get("Action"),
                                              "to": ud.get("ToGrade"), "from": ud.get("FromGrade")}))
                break
            except Exception:
                time.sleep(2)
        if i % 100 == 0:
            print(f"  {i} tickers done")
    ups = pd.concat(rows, ignore_index=True)
    ups.to_csv(CACHE, index=False)
ups = ups[ups["action"].astype(str).str.lower().eq("up")].drop_duplicates(["ticker", "date"])
print(len(ups), "upgrades found")


# ============================================================
# 3. The uptrend check (same as the bot) and the three ways of picking stocks

days = C.index
spy = C["SPY"]
MKT_ON = (spy > spy.rolling(200).mean()).to_numpy()
Cn = C.to_numpy()
SMA = {n: C.rolling(n).mean().to_numpy() for n in (20, 50, 200)}
ADV = (C * V).rolling(20).mean().to_numpy()
MOM = (C / C.shift(126) - 1).to_numpy()
with np.errstate(invalid="ignore"):
    OK = (np.isfinite(Cn) & (Cn >= 5) & (ADV >= 20e6) & (Cn > SMA[20]) & (Cn > SMA[50]) & (Cn > SMA[200])
          & MKT_ON[:, None])
OK[:200] = False
SPY_COL = list(C.columns).index("SPY")
OK[:, SPY_COL] = False
COLS = list(C.columns)


def sig_rows(pairs):
    """pairs of (signal day index s, column j) -> signal table; buy at the next day's open."""
    out = [{"ticker": COLS[j], "col": j, "sig_i": s, "entry_i": s + 1, "mom": MOM[s, j]}
           for s, j in pairs if s + 1 < len(days)]
    return pd.DataFrame(out, columns=["ticker", "col", "sig_i", "entry_i", "mom"])


# A: upgrades that pass the uptrend check on the upgrade day
pairs = []
col_of = {t: j for j, t in enumerate(COLS)}
for t, d in zip(ups["ticker"], ups["date"]):
    if t in col_of:
        s = days.searchsorted(d, side="right") - 1
        if 200 <= s < len(days) - 1 and OK[s, col_of[t]]:
            pairs.append((s, col_of[t]))
SIG_A = sig_rows(sorted(set(pairs)))


def random_same_days(seed):
    """R: for every A signal, a random OTHER stock that passes the uptrend check that same day."""
    rng = np.random.default_rng(seed)
    out = []
    for s, grp in SIG_A.groupby("sig_i"):
        pool = np.setdiff1d(np.where(OK[s])[0], grp["col"].to_numpy())
        if len(pool):
            out += [(s, j) for j in rng.choice(pool, size=min(len(grp), len(pool)), replace=False)]
    return sig_rows(out)


# N: newly passing the uptrend check today (was not passing yesterday)
new_ok = OK.copy()
new_ok[1:] &= ~OK[:-1]
SIG_N = sig_rows(list(zip(*np.where(new_ok))))
print(f"signals: A upgrades {len(SIG_A)}, N new uptrends {len(SIG_N)}")


# ============================================================
# 4. Simulator: the bot's version D (same as backtests v2-v4)

def simulate(sig, start, end, rank=False):
    i0, i1 = days.searchsorted(pd.Timestamp(start)), days.searchsorted(pd.Timestamp(end), side="right")
    On, Hn, Ln, Cl = (d.to_numpy() for d in (O, H, L, C))
    by_day = {}
    for r in sig.itertuples():
        if i0 <= r.entry_i < i1:
            by_day.setdefault(r.entry_i, []).append(r)
    cash, pos, trades, curve = START_EQUITY, {}, [], []
    equity = START_EQUITY
    for i in range(max(i0, 1), i1):
        if not MKT_ON[i - 1]:
            for j in list(pos):
                o = On[i, j]
                if np.isfinite(o):
                    p = pos.pop(j)
                    cash += p["sh"] * o * (1 - COST)
                    trades.append(o * (1 - COST) / (p["entry"] * (1 + COST)) - 1)
        todays = by_day.get(i, [])
        todays = (sorted(todays, key=lambda r: -(r.mom if np.isfinite(r.mom) else -9)) if rank
                  else sorted(todays, key=lambda r: r.ticker))
        for r in todays:
            j = r.col
            o = On[i, j]
            if j in pos or not np.isfinite(o) or o <= 0 or equity < START_EQUITY * BRAKE:
                continue
            stop = o * 0.93
            sh = min(math.floor(equity * RISK_PCT / (o - stop)), math.floor(cash / (o * (1 + COST))))
            if sh < 1:
                continue
            cash -= sh * o * (1 + COST)
            pos[j] = dict(sh=sh, entry=o, stop=stop, hwm=o, days=0, last=o)
        for j in list(pos):
            p = pos[j]
            o, h, l, c = On[i, j], Hn[i, j], Ln[i, j], Cl[i, j]
            if not np.isfinite(c):
                continue
            level = max(p["stop"], p["hwm"] * 0.93)
            px_out = None
            if np.isfinite(o) and o <= level:
                px_out = o
            elif l <= level:
                px_out = level
            else:
                p["hwm"] = max(p["hwm"], h)
                p["days"] += 1
                p["last"] = c
                if p["days"] >= 120:
                    px_out = c
            if px_out is not None:
                cash += p["sh"] * px_out * (1 - COST)
                trades.append(px_out * (1 - COST) / (p["entry"] * (1 + COST)) - 1)
                del pos[j]
        equity = cash + sum(p["sh"] * p["last"] for p in pos.values())
        curve.append((days[i], equity))
    return pd.Series(dict(curve)), np.array(trades)


def stats(curve, trades):
    yrs = max(len(curve) / 252, 1e-9)
    return dict(ret=curve.iloc[-1] / START_EQUITY - 1,
                yr=(curve.iloc[-1] / START_EQUITY) ** (1 / yrs) - 1,
                dd=(curve / curve.cummax() - 1).min(),
                week=(curve.iloc[-1] - START_EQUITY) / max(len(curve) / 5, 1),
                n=len(trades), win=(trades > 0).mean() if len(trades) else np.nan)




# ============================================================
# 5. Replay the backtest many times

N_PATHS, BLOCK = 4000, 10
curve, trades = simulate(SIG_A, "2015-01-01", "2100-01-01")
bot = curve.pct_change().dropna()
spy_r = spy.pct_change().reindex(bot.index).fillna(0)
b, s = bot.to_numpy(), spy_r.to_numpy()
zero = b - b.mean()                       # same swings, no edge
print(f"backtest 2015-now: {len(b)} days, {len(trades)} trades, bot {b.mean()*252*100:+.1f}%/yr avg, "
      f"SPY {s.mean()*252*100:+.1f}%/yr avg")

rng = np.random.default_rng(5)
def paths(n_days):
    nb = -(-n_days // BLOCK)
    starts = rng.integers(0, len(b) - BLOCK, size=(N_PATHS, nb))
    idx = (starts[:, :, None] + np.arange(BLOCK)).reshape(N_PATHS, -1)[:, :n_days]
    return idx

rows = []
for weeks in (2, 4, 8, 13, 26, 39, 52, 78, 104, 156):
    n = weeks * 5
    idx = paths(n)
    tot_bot = np.prod(1 + b[idx], axis=1) - 1
    tot_spy = np.prod(1 + s[idx], axis=1) - 1
    tot_zero = np.prod(1 + zero[idx], axis=1) - 1
    eq = np.cumprod(1 + b[idx], axis=1)
    dd = (eq / np.maximum.accumulate(eq, axis=1) - 1).min(axis=1)
    typical = np.median(tot_bot)
    rows.append(dict(weeks=weeks, bot_down=(tot_bot <= 0).mean(), bot_behind_spy=(tot_bot <= tot_spy).mean(),
                     typical=typical, fooled=(tot_zero >= typical).mean(), hit10=(dd <= -0.10).mean()))
res = pd.DataFrame(rows)
enough = res[res.fooled < 0.05]
first = int(enough.weeks.iloc[0]) if len(enough) else None

print()
print("===== RESULTS TO PASTE (v8 how long) =====")
print(f"Source: version D on upgrades, 2015-now, {len(b)} days, {len(trades)} trades. "
      f"Bot avg {b.mean()*252*100:+.1f}%/yr vs SPY {s.mean()*252*100:+.1f}%/yr. "
      f"{N_PATHS} replays, 2-week chunks." + ("  [SYNTHETIC SELF-TEST DATA]" if SYNTHETIC else ""))
print("weeks | real bot shows a loss | real bot behind SPY | typical result | no-edge bot looks that good | hits -10% drop")
for r in rows:
    print(f"{r['weeks']:>5} | {r['bot_down']*100:>5.0f}% | {r['bot_behind_spy']*100:>5.0f}% | "
          f"{r['typical']*100:+6.1f}% | {r['fooled']*100:>5.0f}% | {r['hit10']*100:>5.0f}%")
print("Weeks until luck fools you less than 1 in 20:", first if first else "more than 156")
print("===== END =====")
