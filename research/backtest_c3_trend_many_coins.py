# Crypto backtest c3 - does the 200-day trend rule beat holding across MANY big coins, including big coins
# from 2018-2022 that later faded or crashed (EOS, NEO, LUNA, FTT, ...)?
# Runs on GitHub Actions (.github/workflows/crypto-backtest-c3.yml); also works in one Colab cell.
# Results: research/results/crypto_c3_results.md and the crypto bot's Discord channel.
#
# WHY: c2 found slow trend rules beat holding on BTC/ETH/SOL with much smaller drops, but 3 coins and ~2 years
# per period were too few to rule out luck. More coins = more evidence. Coins that were big and then faded or
# crashed are included on purpose, so the test is not only survivors.
#
# THE RULE, fixed before seeing any result (picked for an outside reason: the stock bot already uses it):
#   T200: hold a coin while its daily close is above its 200-day average, otherwise cash. Decide at the daily
#   close, trade at the next day's close, 0.3% cost per buy or sell (as c2).
#   T100, T50 and BRK (buy a 20-day high, sell a 10-day low) are shown for reference only; they can't pass.
# PORTFOLIO: equal money in every coin that has 200+ days of prices before a period starts. Each coin's share
#   follows the rule (cash when out). Compared with simply holding the same coins.
# PERIODS (as c2): 2018-2021 (shown only), 2022-2023 (test), 2024-now (final exam).
# COIN FLIP: every coin's same in/out pattern slid to a random start (same time in the market, same number of
#   trades), 1,000 times; p = share of flips whose average yearly growth per coin was at least as high (the
#   average per coin, so one coin that went up 50x can't decide it).
# PASS (fixed in advance), in BOTH 2022-2023 and 2024-now: the T200 portfolio beat holding, had a smaller worst
#   drop than holding, and beat 95% of the coin flips (p < 0.05); AND it made money over 2022-now combined.
# Limits: Yahoo prices; coins that vanished from Yahoo entirely are missing; trading these on Solana needs
#   wrapped versions (BTC/ETH/SOL exist there, most others don't). Paper only.

import os, sys, json, time, warnings
import numpy as np, pandas as pd, requests
warnings.filterwarnings("ignore")

TICKERS = ["BTC", "ETH", "XRP", "BCH", "LTC", "EOS", "XLM", "ADA", "TRX", "XMR", "DASH", "ETC", "NEO", "XEM",
           "ZEC", "VET", "QTUM", "OMG", "ICX", "LSK", "BAT", "WAVES", "ZRX", "DOGE", "BNB", "LINK", "DOT", "UNI7083",
           "SOL", "AVAX", "MATIC", "ATOM", "ALGO", "FIL", "XTZ", "THETA", "AAVE", "NEAR", "ICP", "SHIB", "LUNC",
           "LUNA1", "FTT", "CEL", "SRM", "BTG", "DGB", "ZIL", "ONT", "NANO", "HBAR", "EGLD", "FTM", "SAND", "MANA",
           "AXS", "CRV", "MKR", "COMP", "SNX", "CHZ", "ENJ", "KSM", "RUNE", "MIOTA", "XVG", "SC", "STEEM"]
START = "2017-06-01"
PERIODS = {"2018-2021": ("2018-01-01", "2021-12-31"), "2022-2023": ("2022-01-01", "2023-12-31"),
           "2024-now": ("2024-01-01", "2100-01-01")}
MUST_PASS = ("2022-2023", "2024-now")
COMBINED = ("2022-01-01", "2100-01-01")
COST = 0.003
N_FLIPS, SEED = 1000, 21
MIN_HISTORY = 200
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
PLANT = bool(os.environ.get("BT_PLANT"))          # self-test only: fake prices that trend
OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c3_results.md")
WEBHOOK = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()


def load():
    if SYNTHETIC:
        rng = np.random.default_rng(3)
        idx = pd.date_range(START, "2026-12-07", freq="D")
        out = {}
        for k in TICKERS[:40]:
            if PLANT:
                drift, sign, i = np.empty(len(idx)), 1.0, 0
                while i < len(idx):
                    n = int(rng.exponential(90)) + 20
                    drift[i:i + n] = sign * 0.006
                    sign, i = -sign, i + n
                r = rng.normal(drift, 0.04)
            else:
                r = rng.normal(0.0, 0.045, len(idx))
            s = pd.Series(100 * np.exp(np.cumsum(r)), index=idx)
            start = int(rng.integers(0, 1500))
            s.iloc[:start] = np.nan
            out[k] = s
        return pd.DataFrame(out)
    import yfinance as yf
    cols = {}
    for k in TICKERS:
        for attempt in range(3):
            try:
                d = yf.download(f"{k}-USD", start=START, auto_adjust=True, progress=False, threads=False)
                c = d["Close"]
                if isinstance(c, pd.DataFrame):
                    c = c.iloc[:, 0]
                c = c.dropna()
                if len(c) > MIN_HISTORY:
                    cols[k.replace("7083", "").replace("LUNA1", "LUNA")] = c
                break
            except Exception as e:
                print(f"  {k}: {e.__class__.__name__}, retrying", flush=True)
                time.sleep(5 * (attempt + 1))
        time.sleep(0.5)
    px = pd.DataFrame(cols).sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None).normalize()
    px = px[~px.index.duplicated()]
    # obvious bad ticks: a day more than 6x up that fully reverses the next day
    r = px.pct_change()
    bad = (r > 5) & (r.shift(-1) < -0.8)
    px = px.mask(bad)
    return px


def positions(px):
    """1 = hold, 0 = cash, decided at each day's close."""
    pos = {}
    for k in px.columns:
        c = px[k]
        for n in (50, 100, 200):
            avg = c.rolling(n, min_periods=n).mean()
            pos[(f"T{n}", k)] = (c > avg).astype(float).where(avg.notna() & c.notna())
        hi, lo = c.rolling(20).max().shift(1), c.rolling(10).min().shift(1)
        p, held = [], 0.0
        for v, h, l in zip(c, hi, lo):
            if np.isnan(v) or np.isnan(h):
                p.append(np.nan); continue
            if v > h: held = 1.0
            elif v < l: held = 0.0
            p.append(held)
        pos[("BRK", k)] = pd.Series(p, index=c.index)
    return pos


def coin_paths(name, px, pos, s, e):
    """For each coin with 200+ days of prices before s: (rule daily returns, held, holding daily returns)."""
    ret = px.pct_change()
    out = {}
    for k in px.columns:
        c = px[k]
        first = c.first_valid_index()
        if first is None or len(c.loc[:pd.Timestamp(s) - pd.Timedelta(days=1)].dropna()) < MIN_HISTORY:
            continue
        held = pos[(name, k)].shift(2)               # decided at close t, traded at close t+1, earns from t+1 to t+2
        r = ret[k].loc[s:e]
        h = held.loc[s:e]
        m = r.notna() & h.notna()
        if m.sum() < 60:
            continue
        r, h = r[m].to_numpy(), h[m].to_numpy()
        out[k] = (r, h)
    return out


def portfolio(paths, shifts=None):
    """Equal money in each coin at the start; each coin's share compounds on its own. Returns (return, worst drop)."""
    curves = []
    n_max = max(len(r) for r, h in paths.values())
    for j, (k, (r, h)) in enumerate(paths.items()):
        if shifts is not None:
            h = np.roll(h, shifts[j] % len(h))
        turn = np.abs(np.diff(h, prepend=h[0]))
        eq = np.cumprod(1 + h * r - turn * COST)
        if len(eq) < n_max:                          # a coin whose prices stop early keeps its last value
            eq = np.concatenate([eq, np.full(n_max - len(eq), eq[-1])])
        curves.append(eq)
    port = np.mean(curves, axis=0)
    return port[-1] - 1, float((port / np.maximum.accumulate(port) - 1).min())


def hold_portfolio(paths):
    return portfolio({k: (r, np.ones_like(r)) for k, (r, h) in paths.items()})


def growth(paths, shifts=None):
    """Average yearly growth per coin (mean of each coin's log growth, per year). Unlike the portfolio total,
    one coin that went up 50x can't dominate it, so it is the number the coin flip compares."""
    g = []
    for j, (k, (r, h)) in enumerate(paths.items()):
        if shifts is not None:
            h = np.roll(h, shifts[j] % len(h))
        turn = np.abs(np.diff(h, prepend=h[0]))
        g.append(np.log(np.clip(1 + h * r - turn * COST, 1e-9, None)).sum() / len(r) * 365)
    return float(np.mean(g))


def evaluate(px, pos, name, s, e, rng, flips=True):
    paths = coin_paths(name, px, pos, s, e)
    if len(paths) < 5:
        return None
    ret, dd = portfolio(paths)
    hret, hdd = hold_portfolio(paths)
    g, hg = growth(paths), growth({k: (r, np.ones_like(r)) for k, (r, h) in paths.items()})
    beat = np.mean([np.prod(1 + h * r - np.abs(np.diff(h, prepend=h[0])) * COST) > np.prod(1 + r)
                    for r, h in paths.values()])
    in_mkt = float(np.mean([h.mean() for r, h in paths.values()]))
    trades = int(np.sum([np.abs(np.diff(h)).sum() for r, h in paths.values()]))
    p, med = None, None
    if flips:
        sims = np.array([growth(paths, rng.integers(1, 10_000, len(paths))) for _ in range(N_FLIPS)])
        p, med = float(np.mean(sims >= g)), float(np.median(sims))
    return dict(coins=len(paths), ret=ret, dd=dd, hold=hret, hold_dd=hdd, g=g, hg=hg, beat=beat, in_mkt=in_mkt,
                trades=trades, p=p, flip_med=med)


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(SEED)
    px = load()
    pos = positions(px)
    out(f"# Crypto backtest c3: the 200-day trend rule on many coins{' [SYNTHETIC TEST DATA]' if SYNTHETIC else ''}")
    out(f"{px.shape[1]} coins loaded from Yahoo ({', '.join(px.columns)}), daily closes "
        f"{px.index[0].date()} to {px.index[-1].date()}. Cost {COST * 100:.1f}% per buy/sell, {N_FLIPS} coin flips.")
    out("PASS (T200 only, fixed in advance), in 2022-2023 AND 2024-now: beat holding, smaller worst drop, coin flip "
        "p < 0.05; and made money over 2022-now combined.")
    res = {}
    for name in ("T200", "T100", "T50", "BRK"):
        res[name] = {lab: evaluate(px, pos, name, s, e, rng) for lab, (s, e) in PERIODS.items()}
        res[name]["combined"] = evaluate(px, pos, name, *COMBINED, rng, flips=False)
    for name, rows in res.items():
        out("")
        out(f"**{name}**{' (the test)' if name == 'T200' else ' (reference only)'}")
        for lab, v in rows.items():
            if not v:
                out(f"- {lab}: too few coins")
                continue
            ok = ""
            if lab in MUST_PASS:
                ok = " -> ok" if (v["ret"] > v["hold"] and v["dd"] > v["hold_dd"] and v["p"] is not None and v["p"] < 0.05) else " -> FAIL"
            pstr = "" if v["p"] is None else (f"; growth per coin {v['g'] * 100:+.0f}%/yr vs holding {v['hg'] * 100:+.0f}%/yr,"
                                              f" coin flip median {v['flip_med'] * 100:+.0f}%/yr (p={v['p']:.3f})")
            out(f"- {lab} ({v['coins']} coins): rule {v['ret'] * 100:+.0f}% (worst drop {v['dd'] * 100:.0f}%) vs holding "
                f"{v['hold'] * 100:+.0f}% (drop {v['hold_dd'] * 100:.0f}%); beat holding on {v['beat'] * 100:.0f}% of coins; "
                f"in the market {v['in_mkt'] * 100:.0f}% of days, {v['trades']} trades{pstr}{ok}")
    t = res["T200"]
    passed = all(t[l] and t[l]["ret"] > t[l]["hold"] and t[l]["dd"] > t[l]["hold_dd"] and t[l]["p"] is not None
                 and t[l]["p"] < 0.05 for l in MUST_PASS) and bool(t["combined"]) and t["combined"]["ret"] > 0
    out("")
    out(f"**RESULT: T200 {'PASSED' if passed else 'did not pass'}.**")
    return lines, passed


def post(lines):
    if not WEBHOOK or SYNTHETIC:
        return
    text = "\n".join(l for l in lines if l.startswith(("#", "**", "PASS")) or "T200" in l) + \
        "\nFull results: research/results/crypto_c3_results.md"
    for k in range(0, len(text), 1900):
        try:
            requests.post(WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
            time.sleep(1)
        except requests.RequestException:
            pass


if __name__ == "__main__":
    try:
        lines, passed = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Crypto backtest c3", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    post(lines)
