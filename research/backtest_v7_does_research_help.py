# Backtest v7 - DOES THE NEWS REASON (CATALYST) HELP, or is it all the exits + uptrend + market filter?
# Paste this whole file into ONE Google Colab cell and press Run. No keys needed.
# About 15-25 minutes (the analyst-upgrade list is the slow part; re-runs in the same session are fast).
# At the end, copy the RESULTS TO PASTE block and send it to Claude.
#
# Every version below uses the bot's exact rules ("version D"): stock above its 20/50/200-day averages,
# price >= $5, 20-day average dollar volume >= $20M, buy only while SPY is above its 200-day average,
# 1% of equity at risk, 7% stop then a 7% trailing stop, sell everything when SPY closes below its
# 200-day, no buys below $90,000. ONLY the reason for picking a stock changes:
#   A  CURRENT: an analyst upgrade yesterday (the bot's backtested catalyst)
#   R  NO REASON: on the SAME days as A, buy the SAME number of uptrend stocks picked at RANDOM
#      (20 different random runs). If A can't beat these, the upgrade adds nothing.
#   N  NO REASON, MECHANICAL: buy stocks the day after they newly pass the uptrend check, strongest
#      6-month momentum first. A simple rule a script could run with no research at all.
# Pre-set verdict (decided before seeing results), checked in 2015-2020 AND 2021-now:
#   "The catalyst HELPS"            if A beats at least 19 of the 20 random runs in both periods.
#   "The catalyst does NOT help"    if A beats fewer than 15 of 20 in both periods.
#   "UNCLEAR"                       anything in between.
#   2013-2014 is shown as an extra check (fewer upgrades on record that early).
# What this can't test: the live bot's judgment (the Researcher and Skeptic reading real news). It tests
# whether the KIND of reason the bot looks for beats picking uptrend stocks at random.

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
# 5. Run

RAND = [random_same_days(100 + k) for k in range(N_RANDOM)]
out = {}
for label, (a, b) in list(PERIODS.items()) + [("2013-2014 (extra)", EXTRA)]:
    A = stats(*simulate(SIG_A, a, b))
    Nm = stats(*simulate(SIG_N, a, b, rank=True))
    R = [stats(*simulate(rs, a, b))["ret"] for rs in RAND]
    spy_p = spy.loc[a:b]
    out[label] = dict(A=A, N=Nm, R=R, beat=sum(A["ret"] > r for r in R),
                      spy=spy_p.iloc[-1] / spy_p.iloc[0] - 1, n_sig=int(((SIG_A.entry_i >= days.searchsorted(pd.Timestamp(a)))
                                                                      & (SIG_A.entry_i < days.searchsorted(pd.Timestamp(b), side="right"))).sum()))
    print("done:", label)

beats = [out[p]["beat"] for p in PERIODS]
if all(b >= N_RANDOM - 1 for b in beats):
    verdict = "The catalyst HELPS (upgrades beat random uptrend stocks in both periods)"
elif all(b < 15 for b in beats):
    verdict = "The catalyst does NOT help (random uptrend stocks did about as well or better)"
else:
    verdict = "UNCLEAR (mixed between periods)"

f = lambda s: (f"{s['ret']*100:+.1f}% ({s['yr']*100:+.1f}%/yr), max drop {s['dd']*100:.1f}%, "
               f"${s['week']:+.0f}/week, {s['n']} trades, win {s['win']*100:.0f}%")
print()
print("===== RESULTS TO PASTE (v7 does the catalyst help?) =====")
print("All versions: bot's version D rules (uptrend check, 7% stop -> 7% trail, SPY 200d filter, 1% risk, $90k brake)."
      + ("  [SYNTHETIC SELF-TEST DATA]" if SYNTHETIC else ""))
for label, v in out.items():
    r = np.array(v["R"])
    print(f"\n{label}  (SPY buy-and-hold {v['spy']*100:+.1f}%, upgrade signals {v['n_sig']})")
    print(f"  A upgrades (current):        {f(v['A'])}")
    print(f"  R random uptrend, same days: median {np.median(r)*100:+.1f}%, worst {r.min()*100:+.1f}%, "
          f"best {r.max()*100:+.1f}% | A beat {v['beat']}/{N_RANDOM}")
    print(f"  N new uptrend, no news:      {f(v['N'])}")
print("\nVERDICT:", verdict)
print("===== END =====")
