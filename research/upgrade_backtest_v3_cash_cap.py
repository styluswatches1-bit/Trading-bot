# Upgrade backtest v3 - CASH CAP test (bot's new version D rules): paste this whole file into ONE Google Colab cell and press Run.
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
            if rule.get("cap") is not None:   # NEW: max % of equity invested at once
                invested = sum(p["sh"] * p["last"] for p in pos.values())
                room = rule["cap"] * equity - invested
                sh = min(sh, math.floor(max(room, 0) / (o * (1 + COST))))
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
# 5. Version D (the bot's current rules) with different caps on how much can be invested at once
EXIT_D = dict(stop=0.07, trail=0.07, max_days=120, mkt_exit=True)
VERSIONS = {
    "D no cap (bot now)":   (True, EXIT_D),
    "D cap 70% invested":   (True, {**EXIT_D, "cap": 0.70}),
    "D cap 60% invested":   (True, {**EXIT_D, "cap": 0.60}),
    "D cap 50% invested":   (True, {**EXIT_D, "cap": 0.50}),
    "D cap 40% invested":   (True, {**EXIT_D, "cap": 0.40}),
    "D cap 30% invested":   (True, {**EXIT_D, "cap": 0.30}),
}

sig_all = build_signals(ups, O, C, V)
bot_sig = sig_all[sig_all["base"] & sig_all["trend"] & sig_all["mkt"]]
SEEDS = [1, 2, 3, 4, 5]
rand_sigs = [random_signals(bot_sig, C, V, True, sd) for sd in SEEDS]
rows = []
for name, (_, rule) in VERSIONS.items():
    for pname, (a, b) in PERIODS.items():
        curve, tr = simulate(bot_sig, rule, a, b)
        st = stats(curve, tr)
        rnd = [stats(*simulate(rs, rule, a, b))["Return %"] for rs in rand_sigs]
        yrs = len(curve) / 252
        rows.append({"Version": name, "Period": pname, **st,
                     "Per year %": round(((curve.iloc[-1] / START_EQUITY) ** (1 / yrs) - 1) * 100, 1),
                     "Random best of 5 %": max(rnd)})
    print("done:", name)
res = pd.DataFrame(rows)
pd.set_option("display.width", 220, "display.max_columns", 20)
display(res)

# ============================================================
# 6. Verdict. Bars fixed in advance:
#  MEETS 10% LIMIT: max drawdown no worse than -10% in BOTH periods.
#  STILL HAS AN EDGE: beats the best of 5 random-day runs in BOTH periods.
#  PICK: the highest-returning version that does both (sum of both periods' returns).
ok = []
for name, g in res.groupby("Version", sort=False):
    g = g.set_index("Period")
    meets = all(g.loc[p, "Max drawdown %"] >= -10.0 for p in PERIODS)
    edge = all(g.loc[p, "Return %"] > g.loc[p, "Random best of 5 %"] for p in PERIODS)
    if meets and edge:
        ok.append((sum(g.loc[p, "Return %"] for p in PERIODS), name))
print("===== RESULTS TO PASTE (v3) =====")
print(f"Signals: {len(bot_sig)} (upgrade + uptrend + market filter on)")
print(res.to_csv(index=False))
print("Meet 10% limit AND keep an edge:", [n for _, n in ok] or "none")
print("PICK:", max(ok)[1] if ok else "none")
print("===== END =====")
