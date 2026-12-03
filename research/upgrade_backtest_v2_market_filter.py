# Upgrade backtest v2 - MARKET FILTER test: paste this whole file into ONE Google Colab cell and press Run.
# If you're in the same Colab session as the first test, the upgrade list is reused (faster).
# Otherwise it takes about 20-30 minutes. At the end, copy the RESULTS TO PASTE block and send it to Claude.

!pip -q install yfinance lxml
import io, os, time, math, random, warnings
import numpy as np, pandas as pd, requests, yfinance as yf
warnings.filterwarnings("ignore")

START = "2014-01-01"          # extra year so 200-day averages exist by 2015
PERIODS = {"2015-2020": ("2015-01-01", "2020-12-31"), "2021-now": ("2021-01-01", "2100-01-01")}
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
# 3. Signals. NEW: market filter = SPY closed above its 200-day average (known before the next open)
days = C.index
spy = C["SPY"]
MKT_ON = (spy > spy.rolling(200).mean()).to_numpy()

def build_signals(ups, O, C, V):
    col = {t: j for j, t in enumerate(C.columns)}
    Cn = C.to_numpy()
    sma = {n: C.rolling(n).mean().to_numpy() for n in (20, 50, 200)}
    adv = (C * V).rolling(20).mean().to_numpy()
    out = []
    for t, d in zip(ups["ticker"], ups["date"]):
        if t not in col:
            continue
        e = days.searchsorted(d, side="right")
        s = e - 1
        if s < 200 or e >= len(days):
            continue
        j = col[t]
        c = Cn[s, j]
        if not np.isfinite(c):
            continue
        out.append({"ticker": t, "col": j, "sig_i": s, "entry_i": e,
                    "base": bool(c >= 5 and adv[s, j] >= 20e6),
                    "trend": bool(c > sma[20][s, j] and c > sma[50][s, j] and c > sma[200][s, j]),
                    "mkt": bool(MKT_ON[s])})
    return pd.DataFrame(out)

def random_signals(sig, C, V, need_mkt, seed):
    """Same stocks, same filters, random nearby day instead of the upgrade day."""
    rng = np.random.default_rng(seed)
    Cn = C.to_numpy()
    sma = {n: C.rolling(n).mean().to_numpy() for n in (20, 50, 200)}
    adv = (C * V).rolling(20).mean().to_numpy()
    out = []
    for r in sig.itertuples():
        for _ in range(30):
            s = int(rng.integers(max(200, r.sig_i - 250), min(len(Cn) - 2, r.sig_i + 250)))
            c = Cn[s, r.col]
            ok = (np.isfinite(c) and c >= 5 and adv[s, r.col] >= 20e6 and c > sma[20][s, r.col]
                  and c > sma[50][s, r.col] and c > sma[200][s, r.col] and (MKT_ON[s] or not need_mkt))
            if ok:
                out.append({"ticker": r.ticker, "col": r.col, "sig_i": s, "entry_i": s + 1})
                break
    return pd.DataFrame(out)

# ============================================================
# 4. Simulator. NEW options: risk % per trade, and "sell everything when the market filter turns off"
def simulate(sig, rule, start, end):
    i0, i1 = days.searchsorted(pd.Timestamp(start)), days.searchsorted(pd.Timestamp(end), side="right")
    On, Hn, Ln, Cn = (d.to_numpy() for d in (O, H, L, C))
    risk = rule.get("risk", RISK_PCT)
    by_day = {}
    for r in sig.itertuples():
        if i0 <= r.entry_i < i1:
            by_day.setdefault(r.entry_i, []).append(r)
    cash, pos, trades, curve = START_EQUITY, {}, [], []
    equity = START_EQUITY
    for i in range(i0, i1):
        # market-off exit: SPY closed below its 200-day yesterday -> sell all at today's open
        if rule.get("mkt_exit") and not MKT_ON[i - 1]:
            for j in list(pos):
                o = On[i, j]
                if np.isfinite(o):
                    p = pos.pop(j)
                    cash += p["sh"] * o * (1 - COST)
                    trades.append((p["t"], days[p["i"]], days[i], o * (1 - COST) / (p["entry"] * (1 + COST)) - 1))
        for r in sorted(by_day.get(i, []), key=lambda r: r.ticker):
            j = r.col
            o = On[i, j]
            if j in pos or not np.isfinite(o) or o <= 0 or equity < START_EQUITY * BRAKE:
                continue
            stop = o * (1 - rule["stop"])
            sh = min(math.floor(equity * risk / (o - stop)), math.floor(cash / (o * (1 + COST))))
            if sh < 1:
                continue
            cash -= sh * o * (1 + COST)
            pos[j] = dict(t=r.ticker, sh=sh, entry=o, stop=stop, hwm=o, days=0, last=o, i=i)
        for j in list(pos):
            p = pos[j]
            o, h, l, c = On[i, j], Hn[i, j], Ln[i, j], Cn[i, j]
            if not np.isfinite(c):
                continue
            level = p["stop"]
            if rule["trail"]:
                level = max(level, p["hwm"] * (1 - rule["trail"]))
            px_out = None
            if np.isfinite(o) and o <= level:
                px_out = o
            elif l <= level:
                px_out = level
            else:
                p["hwm"] = max(p["hwm"], h)
                p["days"] += 1
                p["last"] = c
                if p["days"] >= rule["max_days"]:
                    px_out = c
            if px_out is not None:
                cash += p["sh"] * px_out * (1 - COST)
                trades.append((p["t"], days[p["i"]], days[i], px_out * (1 - COST) / (p["entry"] * (1 + COST)) - 1))
                del pos[j]
        equity = cash + sum(p["sh"] * p["last"] for p in pos.values())
        curve.append((days[i], equity))
    return pd.Series(dict(curve)), pd.DataFrame(trades, columns=["ticker", "entry", "exit", "ret"])

def stats(curve, trades):
    weeks = max(len(curve) / 5, 1)
    spy_c = spy.loc[curve.index[0]:curve.index[-1]]
    return {
        "Return %": round((curve.iloc[-1] / START_EQUITY - 1) * 100, 1),
        "SPY %": round((spy_c.iloc[-1] / spy_c.iloc[0] - 1) * 100, 1),
        "Max drawdown %": round((curve / curve.cummax() - 1).min() * 100, 1),
        "SPY drawdown %": round((spy_c / spy_c.cummax() - 1).min() * 100, 1),
        "$/week": round((curve.iloc[-1] - START_EQUITY) / weeks),
        "Trades": len(trades),
        "Win rate %": round((trades["ret"] > 0).mean() * 100, 1) if len(trades) else 0,
        "Green days %": round((curve.diff().dropna() > 0).mean() * 100, 1),
    }

# ============================================================
# 5. The versions tested (all use the bot's entry: upgrade + stock above its 20/50/200-day averages)
EXIT_CUR = dict(stop=0.09, trail=0.10, max_days=120)
EXIT_7 = dict(stop=0.07, trail=0.07, max_days=120)
EXIT_20D = dict(stop=0.09, trail=None, max_days=20)
VERSIONS = {
    "A CURRENT bot rules":                         (False, EXIT_CUR),
    "B + market filter (buy only if SPY>200d)":     (True, EXIT_CUR),
    "C + market filter + sell all when SPY<200d":   (True, {**EXIT_CUR, "mkt_exit": True}),
    "D 7% trail + market filter + sell all":        (True, {**EXIT_7, "mkt_exit": True}),
    "E 20-day hold + market filter + sell all":     (True, {**EXIT_20D, "mkt_exit": True}),
    "F = C at half size (0.5% risk)":               (True, {**EXIT_CUR, "mkt_exit": True, "risk": 0.005}),
    "G = D at half size (0.5% risk)":               (True, {**EXIT_7, "mkt_exit": True, "risk": 0.005}),
    "H = E at half size (0.5% risk)":               (True, {**EXIT_20D, "mkt_exit": True, "risk": 0.005}),
}

sig_all = build_signals(ups, O, C, V)
bot_sig = sig_all[sig_all["base"] & sig_all["trend"]]
SEEDS = [1, 2, 3, 4, 5]
rand_cache = {}
rows = []
for name, (need_mkt, rule) in VERSIONS.items():
    sig = bot_sig[bot_sig["mkt"]] if need_mkt else bot_sig
    if need_mkt not in rand_cache:
        rand_cache[need_mkt] = [random_signals(sig, C, V, need_mkt, sd) for sd in SEEDS]
    for pname, (a, b) in PERIODS.items():
        st = stats(*simulate(sig, rule, a, b))
        rnd = [stats(*simulate(rs, rule, a, b))["Return %"] for rs in rand_cache[need_mkt]]
        rows.append({"Version": name, "Period": pname, **st,
                     "Random best of 5 %": max(rnd), "Random avg %": round(float(np.mean(rnd)), 1)})
    print("done:", name)
res = pd.DataFrame(rows)
pd.set_option("display.width", 220, "display.max_columns", 20)
display(res)

# ============================================================
# 6. Verdict. Bars fixed in advance:
#  PROVEN BETTER than current: return >= current + 10 pts in BOTH periods, drawdown no worse than
#    current's (or within 10%), and beats the best of 5 random-day runs in BOTH periods.
#  MEETS 10% LIMIT: max drawdown no worse than -10% in BOTH periods.
cur = res[res.Version == "A CURRENT bot rules"].set_index("Period")
proven, meets = [], []
for name, g in res.groupby("Version"):
    g = g.set_index("Period")
    if all(g.loc[p, "Max drawdown %"] >= -10.0 for p in PERIODS):
        meets.append(name)
    if name.startswith("A "):
        continue
    if (all(g.loc[p, "Return %"] >= cur.loc[p, "Return %"] + 10 for p in PERIODS)
            and all(g.loc[p, "Max drawdown %"] >= min(-10.0, cur.loc[p, "Max drawdown %"]) for p in PERIODS)
            and all(g.loc[p, "Return %"] > g.loc[p, "Random best of 5 %"] for p in PERIODS)):
        proven.append(name)
print("===== RESULTS TO PASTE (v2) =====")
print(f"Signals: {len(bot_sig)} bot-entry upgrades, {int(bot_sig['mkt'].sum())} with market filter on")
print(res.to_csv(index=False))
print("PROVEN BETTER than current:", proven or "none")
print("MEETS 10% drawdown limit in both periods:", meets or "none")
print("===== END =====")
