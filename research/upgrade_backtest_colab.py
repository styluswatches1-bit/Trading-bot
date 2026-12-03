# Upgrade-strategy backtest: paste this whole file into ONE Google Colab cell and press Run.
# Takes about 15-25 minutes. At the end, copy the RESULTS TO PASTE block and send it to Claude.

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
# 3. Turn upgrades into trade signals

def build_signals(ups, O, C, V):
    days = C.index
    col = {t: j for j, t in enumerate(C.columns)}
    Cn, Vn = C.to_numpy(), V.to_numpy()
    sma = {n: C.rolling(n).mean().to_numpy() for n in (20, 50, 200)}
    adv = (C * V).rolling(20).mean().to_numpy()
    out = []
    for t, d in zip(ups["ticker"], ups["date"]):
        if t not in col:
            continue
        e = days.searchsorted(d, side="right")       # first trading day AFTER the upgrade date
        s = e - 1                                    # last close known before entry
        if s < 200 or e >= len(days):
            continue
        j = col[t]
        c = Cn[s, j]
        if not np.isfinite(c):
            continue
        out.append({"ticker": t, "col": j, "sig_i": s, "entry_i": e, "date": days[e],
                    "base": bool(c >= 5 and adv[s, j] >= 20e6),
                    "trend": bool(c > sma[20][s, j] and c > sma[50][s, j] and c > sma[200][s, j]),
                    "ret5": c / Cn[s - 5, j] - 1 if s >= 5 else np.nan})
    return pd.DataFrame(out)

def passes(sig_row_filter, C_arr, s, j, sma, adv):
    c = C_arr[s, j]
    ok = np.isfinite(c) and c >= 5 and adv[s, j] >= 20e6
    if sig_row_filter == "trend":
        ok = ok and c > sma[20][s, j] and c > sma[50][s, j] and c > sma[200][s, j]
    return bool(ok)

FILTERS = {
    "All upgrades": lambda s: s["base"],
    "Upgrade + uptrend (bot's check)": lambda s: s["base"] & s["trend"],
}

def random_signals(sig, C, V, filt_name, seed=7):
    """Same stocks, same rules, but entry on a random nearby day instead of after an upgrade.
    If upgrades matter, the real signals should beat this."""
    rng = np.random.default_rng(seed)
    Cn = C.to_numpy()
    sma = {n: C.rolling(n).mean().to_numpy() for n in (20, 50, 200)}
    adv = (C * V).rolling(20).mean().to_numpy()
    kind = "trend" if "uptrend" in filt_name else "base"
    out = []
    for r in sig.itertuples():
        for _ in range(30):
            s = int(rng.integers(max(200, r.sig_i - 250), min(len(Cn) - 2, r.sig_i + 250)))
            if passes(kind, Cn, s, r.col, sma, adv):
                out.append({"ticker": r.ticker, "col": r.col, "sig_i": s, "entry_i": s + 1, "date": C.index[s + 1]})
                break
    return pd.DataFrame(out)


# ============================================================
# 4. The simulator

EXITS = {
    "CURRENT: 9% stop, then 10% trailing": dict(stop=0.09, trail=0.10, max_days=120, target=None),
    "Tighter 7% trailing":                 dict(stop=0.07, trail=0.07, max_days=120, target=None),
    "Looser 15% trailing":                 dict(stop=0.09, trail=0.15, max_days=120, target=None),
    "9% stop, sell after 20 days":         dict(stop=0.09, trail=None, max_days=20,  target=None),
    "9% stop, take profit at +15%":        dict(stop=0.09, trail=None, max_days=120, target=0.15),
}

def simulate(sig, rule, start, end, O, H, L, C):
    days = C.index
    i0, i1 = days.searchsorted(pd.Timestamp(start)), days.searchsorted(pd.Timestamp(end), side="right")
    On, Hn, Ln, Cn = (d.to_numpy() for d in (O, H, L, C))
    by_day = {}
    for r in sig.itertuples():
        if i0 <= r.entry_i < i1:
            by_day.setdefault(r.entry_i, []).append(r)
    cash, pos, trades, curve = START_EQUITY, {}, [], []
    equity = START_EQUITY
    for i in range(i0, i1):
        # buys at today's open
        for r in sorted(by_day.get(i, []), key=lambda r: r.ticker):
            j = r.col
            o = On[i, j]
            if j in pos or not np.isfinite(o) or o <= 0 or equity < START_EQUITY * BRAKE:
                continue
            stop = o * (1 - rule["stop"])
            sh = math.floor(equity * RISK_PCT / (o - stop))
            sh = min(sh, math.floor(cash / (o * (1 + COST))))
            if sh < 1:
                continue
            cash -= sh * o * (1 + COST)
            pos[j] = dict(t=r.ticker, sh=sh, entry=o, stop=stop, hwm=o, days=0, last=o, i=i)
        # stops / targets / time exits on today's bar
        for j in list(pos):
            p = pos[j]
            o, h, l, c = On[i, j], Hn[i, j], Ln[i, j], Cn[i, j]
            if not np.isfinite(c):
                continue                                   # no data today: keep holding
            level = p["stop"]
            if rule["trail"]:
                level = max(level, p["hwm"] * (1 - rule["trail"]))
            px_out = None
            if np.isfinite(o) and o <= level:
                px_out = o                                 # gapped through the stop
            elif l <= level:
                px_out = level
            elif rule["target"] and h >= p["entry"] * (1 + rule["target"]):
                px_out = max(o, p["entry"] * (1 + rule["target"]))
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
    curve = pd.Series(dict(curve))
    return curve, pd.DataFrame(trades, columns=["ticker", "entry", "exit", "ret"])

def stats(curve, trades, spy):
    weeks = max(len(curve) / 5, 1)
    dd = (curve / curve.cummax() - 1).min()
    spy_c = spy.loc[curve.index[0]:curve.index[-1]]
    return {
        "Return %": round((curve.iloc[-1] / START_EQUITY - 1) * 100, 1),
        "SPY %": round((spy_c.iloc[-1] / spy_c.iloc[0] - 1) * 100, 1),
        "Max drawdown %": round(dd * 100, 1),
        "$/week": round((curve.iloc[-1] - START_EQUITY) / weeks),
        "Trades": len(trades),
        "Win rate %": round((trades["ret"] > 0).mean() * 100, 1) if len(trades) else 0,
        "Avg trade %": round(trades["ret"].mean() * 100, 2) if len(trades) else 0,
        "Green days %": round((curve.diff().dropna() > 0).mean() * 100, 1),
    }


# ============================================================
# 5. Run every combination in both periods

sig_all = build_signals(ups, O, C, V)
spy = C["SPY"]
results = []
for fname, f in FILTERS.items():
    sig = sig_all[f(sig_all)]
    for ename, rule in EXITS.items():
        for pname, (a, b) in PERIODS.items():
            curve, tr = simulate(sig, rule, a, b, O, H, L, C)
            results.append({"Entry": fname, "Exit": ename, "Period": pname, **stats(curve, tr, spy)})
res = pd.DataFrame(results)
pd.set_option("display.width", 200, "display.max_columns", 20)
display(res)


# ============================================================
# 6. Random-days check: do the upgrades themselves matter?

SEEDS = [1, 2, 3, 4, 5]   # five different random-day versions, so one lucky draw can't decide it
rand_rows = []
for fname, f in FILTERS.items():
    sig = sig_all[f(sig_all)]
    rsigs = {sd: random_signals(sig, C, V, fname, seed=sd) for sd in SEEDS}
    for ename, rule in EXITS.items():
        for pname, (a, b) in PERIODS.items():
            rets = [stats(*simulate(rsigs[sd], rule, a, b, O, H, L, C), spy)["Return %"] for sd in SEEDS]
            rand_rows.append({"Entry": fname, "Exit": ename, "Period": pname,
                              "Random-days return % (best of 5)": max(rets),
                              "Random-days return % (avg of 5)": round(float(np.mean(rets)), 1)})
rand = pd.DataFrame(rand_rows)
res2 = res.merge(rand, on=["Entry", "Exit", "Period"])
display(res2[["Entry", "Exit", "Period", "Return %", "Random-days return % (best of 5)", "SPY %", "Max drawdown %"]])


# ============================================================
# 7. Verdict (rules fixed in advance) and results to paste to Claude

CUR = "CURRENT: 9% stop, then 10% trailing"
BOT_ENTRY = "Upgrade + uptrend (bot's check)"
MARGIN = 10.0   # must beat the current rules by at least 10 percentage points in EACH period
cur = res2[(res2.Entry == BOT_ENTRY) & (res2.Exit == CUR)].set_index("Period")
lines = []
for (fname, ename), g in res2.groupby(["Entry", "Exit"]):
    if fname == BOT_ENTRY and ename == CUR:
        continue
    g = g.set_index("Period")
    beats_cur = all(g.loc[p, "Return %"] >= cur.loc[p, "Return %"] + MARGIN for p in PERIODS)
    dd_ok = all(g.loc[p, "Max drawdown %"] >= min(-10.0, cur.loc[p, "Max drawdown %"]) for p in PERIODS)
    beats_rand = all(g.loc[p, "Return %"] > g.loc[p, "Random-days return % (best of 5)"] for p in PERIODS)
    if beats_cur and dd_ok and beats_rand:
        lines.append(f"PROVEN BETTER: {fname} | {ename}")
verdict = lines or ["No change is proven better than the current rules. Keep them."]

cur_vs_spy = all(cur.loc[p, "Return %"] > cur.loc[p, "SPY %"] for p in PERIODS)
cur_vs_rand = all(cur.loc[p, "Return %"] > cur.loc[p, "Random-days return % (best of 5)"] for p in PERIODS)
print("===== RESULTS TO PASTE =====")
print(f"Upgrades: {len(ups)} | signals: {len(sig_all)} | prices {C.index[0].date()} to {C.index[-1].date()}")
print(res2.to_csv(index=False))
print("Current rules beat SPY in both periods:", cur_vs_spy)
print("Current rules beat random days in both periods:", cur_vs_rand)
print("\n".join(verdict))
print("===== END =====")
