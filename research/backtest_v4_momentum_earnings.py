# Backtest v4 - MOMENTUM + EARNINGS BEATS, with a FINAL EXAM on 2013-2014 (never used before).
# Paste this whole file into ONE Google Colab cell and press Run. Reuses the saved upgrade list if this
# Colab session still has it. Downloads earnings history too (~5-10 min, saved for re-runs).
# Total: about 20-35 minutes. At the end, copy the RESULTS TO PASTE block and send it to Claude.

!pip -q install yfinance lxml
import io, os, time, math, random, warnings
import numpy as np, pandas as pd, requests, yfinance as yf
warnings.filterwarnings("ignore")

START = "2012-01-01"          # earlier start so the 2013-2014 final exam has 200-day averages
PERIODS = {"2015-2020": ("2015-01-01", "2020-12-31"), "2021-now": ("2021-01-01", "2100-01-01")}
FINAL_EXAM = ("2013-01-01", "2014-12-31")   # untouched until now: only checked for versions that pass
COST = 0.0005                 # 0.05% slippage per buy and per sell
RISK_PCT = 0.01               # 1% of equity at risk per trade (bot's usual size)
START_EQUITY = 100_000.0
BRAKE = 0.90                  # no buys below 90% of starting equity (bot's emergency brake)


# ============================================================
# 1. Stock list and prices

html = requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
                    headers={"User-Agent": "Mozilla/5.0 (backtest notebook)"}).text
tickers = sorted(pd.read_html(io.StringIO(html))[0]["Symbol"].str.replace(".", "-", regex=False).tolist())
print(len(tickers), "tickers")

px = yf.download(tickers + ["SPY"], start=START, auto_adjust=True, progress=True, threads=True)
O, H, L, C, V = (px[k] for k in ["Open", "High", "Low", "Close", "Volume"])
keep = C.columns[C.notna().sum() > 250]
O, H, L, C, V = (d[keep] for d in (O, H, L, C, V))
print("price table:", C.shape, C.index[0].date(), "to", C.index[-1].date())


# ============================================================
# 2. Analyst upgrade history (slowest step, ~5–10 min; saved so re-runs are instant)

CACHE = "/content/upgrades.csv" if os.path.isdir("/content") else "upgrades.csv"
if os.path.exists(CACHE):
    ups = pd.read_csv(CACHE, parse_dates=["date"])
else:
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
        if i % 50 == 0:
            print(f"{i} tickers done")
    ups = pd.concat(rows, ignore_index=True)
    ups.to_csv(CACHE, index=False)
ups = ups[ups["action"].astype(str).str.lower().eq("up")].drop_duplicates(["ticker", "date"])
print(len(ups), "upgrades found. Per year:")
print(ups["date"].dt.year.value_counts().sort_index().to_string())




# ============================================================
# 2b. Earnings history (saved so re-runs are instant)
ECACHE = "/content/earnings.csv" if os.path.isdir("/content") else "earnings.csv"
if os.path.exists(ECACHE):
    earn = pd.read_csv(ECACHE, parse_dates=["when"])
else:
    rows = []
    for i, t in enumerate([t for t in keep if t != "SPY"]):
        for attempt in range(2):
            try:
                ed = yf.Ticker(t).get_earnings_dates(limit=100)
                if ed is not None and len(ed):
                    ed = ed.reset_index()
                    w = pd.to_datetime(ed.iloc[:, 0])
                    if w.dt.tz is not None:
                        w = w.dt.tz_convert("America/New_York").dt.tz_localize(None)
                    sc = [c for c in ed.columns if "Surprise" in str(c)]
                    if sc:
                        rows.append(pd.DataFrame({"ticker": t, "when": w, "surprise": pd.to_numeric(ed[sc[0]], errors="coerce")}))
                break
            except Exception:
                time.sleep(2)
        if i % 50 == 0:
            print(f"earnings: {i} tickers done")
    earn = pd.concat(rows, ignore_index=True)
    earn.to_csv(ECACHE, index=False)
earn = earn.dropna(subset=["surprise"])
print(len(earn), "earnings reports with a surprise %. Per year:")
print(earn["when"].dt.year.value_counts().sort_index().to_string())

# ============================================================
# 3. Signals. Market filter = SPY closed above its 200-day average. Nothing from the future is used:
#    upgrades: signal = upgrade day's close, buy next open.
#    earnings: before-noon reports react that day, after-noon reports react the next day;
#              signal = reaction day's close, buy the following open.
days = C.index
spy = C["SPY"]
MKT_ON = (spy > spy.rolling(200).mean()).to_numpy()
Cn_all = C.to_numpy()
SMA = {n: C.rolling(n).mean().to_numpy() for n in (20, 50, 200)}
ADV = (C * V).rolling(20).mean().to_numpy()
SPY_MOM = (spy / spy.shift(126) - 1).to_numpy()
MOM = (C / C.shift(126) - 1).to_numpy()
COL = {t: j for j, t in enumerate(C.columns)}

def make_signals(events, kind):
    """events: DataFrame with ticker and sig_day (calendar date of the signal close)."""
    out = []
    for t, d in zip(events["ticker"], events["sig_day"]):
        if t not in COL:
            continue
        s = days.searchsorted(d, side="right") - 1      # last trading day on or before d
        e = s + 1
        if s < 200 or e >= len(days):
            continue
        j = COL[t]
        c = Cn_all[s, j]
        if not np.isfinite(c):
            continue
        out.append({"ticker": t, "col": j, "sig_i": s, "entry_i": e, "kind": kind,
                    "ok": bool(c >= 5 and ADV[s, j] >= 20e6 and c > SMA[20][s, j] and c > SMA[50][s, j]
                               and c > SMA[200][s, j] and MKT_ON[s]),
                    "mom": MOM[s, j], "rs": bool(np.isfinite(MOM[s, j]) and MOM[s, j] > SPY_MOM[s])})
    return pd.DataFrame(out)

up_sig = make_signals(ups.rename(columns={"date": "sig_day"}), "upgrade")
e = earn[earn["surprise"] >= 5].copy()
def reaction_day(w):
    d = w.normalize()
    if w.hour >= 12:                                    # after-noon report: market reacts next trading day
        i = days.searchsorted(d, side="right")
        return days[i] if i < len(days) else pd.NaT
    return d
e["sig_day"] = e["when"].apply(reaction_day)
e = e.dropna(subset=["sig_day"])
earn_sig = make_signals(e, "earnings-beat")
print("upgrade signals passing entry checks:", int(up_sig["ok"].sum()),
      "| earnings-beat signals passing:", int(earn_sig["ok"].sum()))

def random_signals(sig, seed):
    """Same stocks, same entry checks, random nearby day instead of the real signal day."""
    rng = np.random.default_rng(seed)
    out = []
    for r in sig.itertuples():
        for _ in range(30):
            s = int(rng.integers(max(200, r.sig_i - 250), min(len(days) - 2, r.sig_i + 250)))
            j = r.col
            c = Cn_all[s, j]
            if (np.isfinite(c) and c >= 5 and ADV[s, j] >= 20e6 and c > SMA[20][s, j] and c > SMA[50][s, j]
                    and c > SMA[200][s, j] and MKT_ON[s]):
                out.append({"ticker": r.ticker, "col": j, "sig_i": s, "entry_i": s + 1, "mom": MOM[s, j]})
                break
    return pd.DataFrame(out)

# ============================================================
# 4. Simulator (same as the bot's version D: 7% stop then 7% trailing, sell all when SPY < 200d).
#    NEW option "rank": when there isn't cash for every signal, buy the strongest 6-month momentum first.
def simulate(sig, rule, start, end):
    i0, i1 = days.searchsorted(pd.Timestamp(start)), days.searchsorted(pd.Timestamp(end), side="right")
    On, Hn, Ln, Cn = (d.to_numpy() for d in (O, H, L, C))
    by_day = {}
    for r in sig.itertuples():
        if i0 <= r.entry_i < i1:
            by_day.setdefault(r.entry_i, []).append(r)
    cash, pos, trades, curve = START_EQUITY, {}, [], []
    equity = START_EQUITY
    for i in range(i0, i1):
        if not MKT_ON[i - 1]:
            for j in list(pos):
                o = On[i, j]
                if np.isfinite(o):
                    p = pos.pop(j)
                    cash += p["sh"] * o * (1 - COST)
                    trades.append((p["t"], o * (1 - COST) / (p["entry"] * (1 + COST)) - 1))
        todays = by_day.get(i, [])
        if rule.get("rank"):
            todays = sorted(todays, key=lambda r: -(r.mom if np.isfinite(r.mom) else -9))
        else:
            todays = sorted(todays, key=lambda r: r.ticker)
        for r in todays:
            j = r.col
            o = On[i, j]
            if j in pos or not np.isfinite(o) or o <= 0 or equity < START_EQUITY * BRAKE:
                continue
            stop = o * (1 - 0.07)
            sh = min(math.floor(equity * RISK_PCT / (o - stop)), math.floor(cash / (o * (1 + COST))))
            if sh < 1:
                continue
            cash -= sh * o * (1 + COST)
            pos[j] = dict(t=r.ticker, sh=sh, entry=o, stop=stop, hwm=o, days=0, last=o)
        for j in list(pos):
            p = pos[j]
            o, h, l, c = On[i, j], Hn[i, j], Ln[i, j], Cn[i, j]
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
                trades.append((p["t"], px_out * (1 - COST) / (p["entry"] * (1 + COST)) - 1))
                del pos[j]
        equity = cash + sum(p["sh"] * p["last"] for p in pos.values())
        curve.append((days[i], equity))
    return pd.Series(dict(curve)), pd.DataFrame(trades, columns=["ticker", "ret"])

def stats(curve, trades):
    spy_c = spy.loc[curve.index[0]:curve.index[-1]]
    yrs = len(curve) / 252
    return {
        "Return %": round((curve.iloc[-1] / START_EQUITY - 1) * 100, 1),
        "Per year %": round(((curve.iloc[-1] / START_EQUITY) ** (1 / yrs) - 1) * 100, 1),
        "SPY %": round((spy_c.iloc[-1] / spy_c.iloc[0] - 1) * 100, 1),
        "Max drawdown %": round((curve / curve.cummax() - 1).min() * 100, 1),
        "SPY drawdown %": round((spy_c / spy_c.cummax() - 1).min() * 100, 1),
        "$/week": round((curve.iloc[-1] - START_EQUITY) / max(len(curve) / 5, 1)),
        "Trades": len(trades),
        "Win rate %": round((trades["ret"] > 0).mean() * 100, 1) if len(trades) else 0,
    }

# ============================================================
# 5. Versions (all use the bot's version D exits and market filter)
U = up_sig[up_sig["ok"]]
E = earn_sig[earn_sig["ok"]]
UE = pd.concat([U, E], ignore_index=True)
VERSIONS = {
    "A CURRENT bot (upgrades)":                     (U, {}),
    "B upgrades, strongest momentum first":         (U, {"rank": True}),
    "C upgrades, only if beating SPY over 6 mo":    (U[U["rs"]], {}),
    "D earnings beats (>=5% surprise) only":        (E, {}),
    "E upgrades + earnings beats":                  (UE, {}),
    "F upgrades + earnings beats, beating SPY 6mo": (UE[UE["rs"]], {}),
    "G = F, strongest momentum first":              (UE[UE["rs"]], {"rank": True}),
}
SEEDS = [1, 2, 3, 4, 5]
rows = []
for name, (sig, rule) in VERSIONS.items():
    rsigs = [random_signals(sig, sd) for sd in SEEDS]
    for pname, (a, b) in PERIODS.items():
        st = stats(*simulate(sig, rule, a, b))
        rnd = [stats(*simulate(rs, rule, a, b))["Return %"] for rs in rsigs]
        rows.append({"Version": name, "Period": pname, **st, "Random best of 5 %": max(rnd)})
    print("done:", name)
res = pd.DataFrame(rows)
pd.set_option("display.width", 220, "display.max_columns", 20)
display(res)

# ============================================================
# 6. Verdict. Bars fixed in advance:
#  PASSES: return >= current + 10 pts in BOTH periods, drawdown no worse than current's (or within 10%),
#          and beats the best of 5 random-day runs in BOTH periods.
#  FINAL EXAM (2013-2014, never used before): a passing version must ALSO make money there and beat the
#          current bot there. Only versions that pass both get adopted.
cur = res[res.Version.str.startswith("A ")].set_index("Period")
passed = []
for name, g in res.groupby("Version", sort=False):
    if name.startswith("A "):
        continue
    g = g.set_index("Period")
    if (all(g.loc[p, "Return %"] >= cur.loc[p, "Return %"] + 10 for p in PERIODS)
            and all(g.loc[p, "Max drawdown %"] >= min(-10.0, cur.loc[p, "Max drawdown %"]) for p in PERIODS)
            and all(g.loc[p, "Return %"] > g.loc[p, "Random best of 5 %"] for p in PERIODS)):
        passed.append(name)
exam_rows = []
if passed:
    a, b = FINAL_EXAM
    cur_exam = stats(*simulate(*VERSIONS["A CURRENT bot (upgrades)"], a, b))
    exam_rows.append({"Version": "A CURRENT bot (upgrades)", **cur_exam})
    for name in passed:
        st = stats(*simulate(*VERSIONS[name], a, b))
        st["Exam"] = "PASS" if (st["Return %"] > 0 and st["Return %"] > cur_exam["Return %"]) else "FAIL"
        exam_rows.append({"Version": name, **st})
exam = pd.DataFrame(exam_rows)
print("===== RESULTS TO PASTE (v4) =====")
print(f"Signals passing entry checks: upgrades {len(U)}, earnings beats {len(E)}")
print(f"Earnings reports by year: {earn['when'].dt.year.value_counts().sort_index().to_dict()}")
print(res.to_csv(index=False))
print("Passed the main bar:", passed or "none")
if len(exam):
    print("FINAL EXAM 2013-2014:")
    print(exam.to_csv(index=False))
winners = [r["Version"] for r in exam_rows if r.get("Exam") == "PASS"]
print("ADOPT:", winners or "none (keep current rules)")
print("===== END =====")
