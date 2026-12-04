# Backtest v6 - the RSI(2) DIP from v5, on fairer stock lists and with the bot's REAL rules.
# Paste this whole file into ONE Google Colab cell and press Run. No Alpaca keys needed. ~10-15 minutes.
# At the end, copy the RESULTS TO PASTE block and send it to Claude.
#
# The rule (v5 "A7", the only setup that beat a coin flip): when a stock's 2-day RSI is under 10 and the
# stock is still above its 200-day average, buy at the close and sell at the next day's close.
#
# Why this test: v5 used 12 stocks picked in 2026 (NVDA, TSLA, META...), so it knew the winners in
# advance. Here the rule runs on:
#   1. ETFs only (index + sector ETFs: no "picked the winners" problem)
#   2. Every stock in today's S&P 500 (500 stocks, most of them not famous winners; still a little
#      hindsight, because companies that went bust or got kicked out are missing)
# Two checks for each:
#   COIN FLIP: the same 1-day trade on random days, 1,000 times (same as v5).
#   BOT RULES: a $100,000 account with the bot's hard rules: 7% stop, 1% of equity at risk per trade
#     (so about $14k per position), no leverage, buy only while SPY is above its 200-day average, no buys
#     below $90,000. Lowest RSI first when there are more signals than cash. Compared with the same
#     account buying RANDOM stocks from the same list on the same days (20 runs), and with SPY.
# Pre-set pass bar (decided before seeing results): in ALL THREE periods, positive per trade after costs,
# coin flip p < 0.05, and the bot-rules account beats at least 19 of the 20 random accounts.

!pip -q install yfinance lxml
import io, os, warnings
import numpy as np, pandas as pd, requests
warnings.filterwarnings("ignore")

SEED = 11
N_FLIPS = 1000
N_RANDOM_ACCOUNTS = 20
COST = 0.0003                 # per side
START = "2004-01-01"
PERIODS = {"2005-2014": ("2005-01-01", "2014-12-31"), "2015-2022": ("2015-01-01", "2022-12-31"),
           "2023-now": ("2023-01-01", "2100-01-01")}
ETFS = ["SPY", "QQQ", "IWM", "DIA", "MDY", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB"]
START_EQUITY, RISK, STOP_PCT, BRAKE = 100_000.0, 0.01, 0.07, 90_000.0
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))


# ============================================================
# Prices

def sp500_list():
    html = requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
                        headers={"User-Agent": "Mozilla/5.0 (backtest notebook)"}).text
    return sorted(pd.read_html(io.StringIO(html))[0]["Symbol"].str.replace(".", "-", regex=False).tolist())


def load(symbols):
    if SYNTHETIC:
        rng = np.random.default_rng(abs(hash(tuple(symbols))) % 2**32)
        idx = pd.bdate_range(START, "2026-12-01")
        out = {}
        for k in ("Open", "High", "Low", "Close"):
            out[k] = {}
        for s in symbols:
            night = rng.normal(0.0002, 0.006, len(idx))
            day = rng.normal(0.0001, 0.010, len(idx))
            o = 100 * np.exp(np.cumsum(night) + np.r_[0, np.cumsum(day)[:-1]])
            c = o * np.exp(day)
            out["Open"][s], out["Close"][s] = o, c
            out["High"][s] = np.maximum(o, c) * (1 + abs(rng.normal(0, 0.004, len(idx))))
            out["Low"][s] = np.minimum(o, c) * (1 - abs(rng.normal(0, 0.004, len(idx))))
        return [pd.DataFrame(out[k], index=idx) for k in ("Open", "High", "Low", "Close")]
    import yfinance as yf
    px = yf.download(symbols, start=START, auto_adjust=True, progress=False, threads=True)
    O, H, L, C = (px[k] for k in ("Open", "High", "Low", "Close"))
    keep = C.columns[C.notna().sum() > 250]
    return [d[keep] for d in (O, H, L, C)]


def rsi2(c):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1/2, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1/2, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


# ============================================================
# Check 1: coin flip (same as v5)

def coin_flip(sig, ret, s, e, rng):
    m = (sig.index >= s) & (sig.index <= e)
    sg, rt = sig[m], ret[m]
    picked = rt.where(sg).stack().dropna()
    n = len(picked)
    if n < 20:
        return dict(n=n, avg=np.nan, win=np.nan, p=np.nan, coin=np.nan)
    sims = np.zeros(N_FLIPS)
    for sym, k in picked.groupby(level=1).size().items():
        pool = rt[sym].dropna().to_numpy()
        k = min(k, len(pool))
        sims += np.array([rng.choice(pool, size=k, replace=False).sum() for _ in range(N_FLIPS)])
    sims /= n
    avg = picked.mean()
    return dict(n=n, avg=avg, win=(picked > 0).mean(), p=(sims >= avg).mean(), coin=sims.mean())


# ============================================================
# Check 2: a $100k account with the bot's rules

def account(O, L, C, rsi, sig, spy_on, s, e, rng=None):
    """Buy at the close on signal days (lowest RSI first; rng = random stocks instead), sell at the next
    close, or at the 7% stop if the next day trades through it. Returns daily equity and trade returns."""
    days = C.index[(C.index >= s) & (C.index <= e)]
    cash, equity, braked = START_EQUITY, START_EQUITY, False
    held = []          # (sym, shares, entry, stop)
    curve, trades = [], []
    Cn, On, Ln = C.to_numpy(), O.to_numpy(), L.to_numpy()
    cols = {c: i for i, c in enumerate(C.columns)}
    rs, sg = rsi.to_numpy(), sig.to_numpy()
    for d in days:
        t = C.index.get_loc(d)
        for sym, sh, entry, stop in held:                       # exit yesterday's buys
            j = cols[sym]
            o, l, c = On[t, j], Ln[t, j], Cn[t, j]
            if np.isnan(c):
                px = entry                                     # missing price: assume flat
            elif o <= stop:
                px = o
            elif l <= stop:
                px = stop
            else:
                px = c
            cash += sh * px * (1 - COST)
            trades.append(px * (1 - COST) / (entry * (1 + COST)) - 1)
        held = []
        equity = cash
        braked = braked or equity < BRAKE
        curve.append(equity)
        if braked or not spy_on.iloc[t]:
            continue
        cand = np.where(sg[t])[0]
        if len(cand) == 0:
            continue
        if rng is None:
            cand = cand[np.argsort(rs[t, cand])]
        else:   # random stocks from the list that have a price today and are above their 200-day
            pool = np.where(~np.isnan(Cn[t]) & ELIGIBLE[t])[0]
            cand = rng.choice(pool, size=min(len(cand), len(pool)), replace=False) if len(pool) else []
        for j in cand:
            price = Cn[t, j]
            if np.isnan(price) or price < 5:
                continue
            stop = price * (1 - STOP_PCT)
            sh = int(equity * RISK / (price - stop))
            cost = sh * price * (1 + COST)
            if sh < 1 or cost > cash:
                continue
            cash -= cost
            held.append((C.columns[j], sh, price, stop))
    curve = pd.Series(curve, index=days)
    return curve, np.array(trades)


def summarize(curve, trades):
    if len(curve) < 2:
        return {}
    weekly = curve.resample("W-FRI").last().diff().dropna()
    active = weekly[weekly != 0]          # weeks with at least one trade
    yrs = len(curve) / 252
    return dict(trades=len(trades), win=(trades > 0).mean() if len(trades) else np.nan,
                total=curve.iloc[-1] / START_EQUITY - 1,
                cagr=(curve.iloc[-1] / START_EQUITY) ** (1 / yrs) - 1,
                maxdd=(curve / curve.cummax() - 1).min(),
                per_week=weekly.mean(), green_weeks=(active > 0).mean() if len(active) else np.nan)


# ============================================================
# Run

print("Getting the S&P 500 list...")
members = ["S%03d" % i for i in range(60)] if SYNTHETIC else sp500_list()
print(len(members), "stocks. Downloading prices (a few minutes)...")
O, H, L, C = load(sorted(set(members + ETFS)))
print("prices:", C.shape, C.index[0].date(), "to", C.index[-1].date())

spy = C["SPY"]
spy_on = spy > spy.rolling(200).mean()
RSI = rsi2(C)
above200 = C > C.rolling(200).mean()
SIG = (RSI < 10) & above200 & (C >= 5)
NEXT = C.shift(-1) / C - 1 - 2 * COST        # coin-flip check uses the plain next-close exit

results = {}
for uni_name, syms in (("ETFs only (14)", ETFS), ("S&P 500 stocks", [m for m in members if m in C.columns])):
    rng = np.random.default_rng(SEED)
    sub = lambda df: df[syms]
    ELIGIBLE = sub(above200).to_numpy()
    out = {}
    for label, (s, e) in PERIODS.items():
        cf = coin_flip(sub(SIG), sub(NEXT), s, e, rng)
        curve, tr = account(sub(O), sub(L), sub(C), sub(RSI), sub(SIG), spy_on, s, e)
        rnd = [summarize(*account(sub(O), sub(L), sub(C), sub(RSI), sub(SIG), spy_on, s, e,
                                  rng=np.random.default_rng(SEED + k)))["total"] for k in range(N_RANDOM_ACCOUNTS)]
        acct = summarize(curve, tr)
        sp = spy[(spy.index >= s) & (spy.index <= e)]
        beat = sum(acct["total"] > r for r in rnd)
        ok = (cf["n"] >= 20 and cf["avg"] > 0 and cf["p"] < 0.05 and beat >= N_RANDOM_ACCOUNTS - 1)
        out[label] = dict(cf=cf, acct=acct, rnd_median=float(np.median(rnd)), rnd_best=max(rnd), beat=beat,
                          spy=sp.iloc[-1] / sp.iloc[0] - 1, ok=ok)
        print(f"  {uni_name} {label}: done")
    results[uni_name] = out

print()
print("===== RESULTS TO PASTE (v6 RSI(2) dip) =====")
print(f"Rule: RSI(2)<10 and above 200d, buy close, sell next close. Costs {COST*100:.2f}%/side."
      + ("  [SYNTHETIC SELF-TEST DATA]" if SYNTHETIC else ""))
print(f"Account: $100k, 7% stop, 1% risk, SPY>200d filter, $90k brake. Pass = all 3 periods: avg>0, "
      f"coin p<0.05, beats {N_RANDOM_ACCOUNTS-1}+ of {N_RANDOM_ACCOUNTS} random accounts.")
for uni_name, out in results.items():
    verdict = "PASS" if all(v["ok"] for v in out.values()) else "fail"
    print(f"\n{uni_name}: {verdict}")
    for label, v in out.items():
        cf, a = v["cf"], v["acct"]
        if cf["n"] < 20:
            print(f"  {label}: too few signals (n={cf['n']})")
            continue
        print(f"  {label}: {'ok' if v['ok'] else 'FAIL'}")
        print(f"    coin flip: n={cf['n']} avg {cf['avg']*100:+.3f}%/trade win {cf['win']*100:.0f}% | "
              f"coin {cf['coin']*100:+.3f}% | p={cf['p']:.3f}")
        print(f"    $100k account: {a['total']*100:+.1f}% total ({a['cagr']*100:+.1f}%/yr), max drop "
              f"{a['maxdd']*100:.1f}%, {a['trades']} trades, win {a['win']*100:.0f}%, "
              f"${a['per_week']:+.0f}/week avg, green weeks (weeks with trades) {a['green_weeks']*100:.0f}%")
        print(f"    random-stock accounts: median {v['rnd_median']*100:+.1f}%, best {v['rnd_best']*100:+.1f}%, "
              f"beat {v['beat']}/{N_RANDOM_ACCOUNTS} | SPY buy-and-hold {v['spy']*100:+.1f}%")
print("===== END =====")
