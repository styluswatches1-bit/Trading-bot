# Crypto backtest c8 - would checking every 6 hours instead of once a day make the 20-day breakout better?
# Uses 6-hour price bars from Coinbase, which no earlier test used. Runs on GitHub Actions
# (.github/workflows/crypto-backtest-c8.yml). Results: research/results/crypto_c8_results.md and the crypto Discord.
#
# WHY: the breakout passed on unseen crypto years (c4) and unseen coins (c6), but loses money in some down years.
# The paper breakout wallet decides once a day. Checking every 6 hours could get out of crashes sooner (or just
# trade more and pay more costs). This is the question the live wallet can actually use.
# RULES (fixed before running), both over the same 20-day / 10-day spans, both 0.3% per buy/sell:
#   DAILY: once a day at 00:00 UTC, buy above the highest daily close of the 20 days before, sell below the lowest
#          of the 10 days before; trade at the next day's close (as c4-c6).
#   6H:    every 6 hours, buy above the highest 6-hour close of the 80 bars (20 days) before, sell below the lowest
#          of the 40 bars (10 days) before; trade at the next 6-hour close.
# Both are scored on the same 6-hour price path, equal money per coin; a coin joins a period if it has 30+ days of
# prices before it. PERIODS: 2019-2020, 2021-2022, 2023-now.
# BETTER (fixed in advance) if 6H, on the same coins: made more than DAILY in 2+ of 3 periods, AND had a smaller
#   worst drop than DAILY in 2+ of 3, AND its timing beat random (coin flip p < 0.05) in 2+ of 3.

import os, time, importlib.util
from datetime import datetime, timezone, timedelta
import numpy as np, pandas as pd, requests

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c3", os.path.join(HERE, "backtest_c3_trend_many_coins.py"))
c3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c3)
c3.COST = 0.003
OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c8_results.md")
START = datetime(2018, 9, 1, tzinfo=timezone.utc)
PERIODS = {"2019-2020": ("2019-01-01", "2020-12-31 23:59"), "2021-2022": ("2021-01-01", "2022-12-31 23:59"),
           "2023-now": ("2023-01-01", "2100-01-01")}
COINS = ["BTC", "ETH", "SOL", "LTC", "BCH", "ETC", "LINK", "XLM", "ADA", "DOGE", "DOT", "AVAX", "UNI", "AAVE", "ATOM",
         "ALGO", "XTZ", "FIL", "COMP", "MKR", "SNX", "CRV", "GRT", "SUSHI", "YFI", "BAT", "ZRX", "SHIB", "NEAR", "ICP",
         "EOS", "ZEC", "DASH", "MANA", "SAND", "AXS", "CHZ", "ENJ", "LRC", "1INCH", "STORJ", "BAND", "SKL", "ANKR",
         "OGN", "NMR", "KNC", "UMA", "BAL", "LDO", "OP", "ARB", "APT", "SUI", "INJ", "RNDR", "XRP", "HBAR"]
STEP = timedelta(hours=6)


def coinbase_6h(coin):
    """6-hour closes (indexed by the bar's close time, UTC), oldest first, or None."""
    url = f"https://api.exchange.coinbase.com/products/{coin}-USD/candles"
    rows, end, empty = {}, datetime.now(timezone.utc), 0
    while end > START and empty < 2:
        start = max(START, end - 300 * STEP)
        for attempt in range(4):
            try:
                r = requests.get(url, params={"granularity": 21600, "start": start.isoformat(), "end": end.isoformat()},
                                 headers={"User-Agent": "trading-bot-research"}, timeout=30)
                if r.status_code in (400, 404):
                    return None if not rows else _series(rows)
                if r.status_code == 429:
                    time.sleep(2 * (attempt + 1)); continue
                r.raise_for_status()
                data = r.json()
                break
            except (requests.RequestException, ValueError):
                time.sleep(2 * (attempt + 1))
        else:
            data = []
        if data:
            empty = 0
            for t, lo, hi, op, cl, vol in data:
                rows[int(t) + 21600] = float(cl)
        else:
            empty += 1
        end = start
        time.sleep(0.35)
    return _series(rows) if rows else None


def _series(rows):
    s = pd.Series(rows).sort_index()
    s.index = pd.to_datetime(s.index, unit="s", utc=True).tz_localize(None)
    grid = pd.date_range(s.index[0], s.index[-1], freq="6h")
    return s.reindex(grid).ffill()


def synthetic():
    rng = np.random.default_rng(5)
    grid = pd.date_range("2018-09-01 06:00", "2026-12-08", freq="6h")
    out = {}
    for k in COINS[:25]:
        if c3.PLANT:
            drift, sign, i = np.empty(len(grid)), 1.0, 0
            while i < len(grid):
                n = int(rng.exponential(360)) + 80
                drift[i:i + n] = sign * 0.0015
                sign, i = -sign, i + n
            r = rng.normal(drift, 0.02)
        else:
            r = rng.normal(0.0, 0.022, len(grid))
        s = pd.Series(100 * np.exp(np.cumsum(r)), index=grid)
        s.iloc[:int(rng.integers(0, 4000))] = np.nan
        out[k] = s.dropna()
    return out


def brk(c, n_hi, n_lo):
    hi, lo = c.rolling(n_hi).max().shift(1), c.rolling(n_lo).min().shift(1)
    p, held = [], 0.0
    for v, h, l in zip(c, hi, lo):
        if np.isnan(v) or np.isnan(h):
            p.append(np.nan); continue
        if v > h: held = 1.0
        elif v < l: held = 0.0
        p.append(held)
    return pd.Series(p, index=c.index)


def held_daily(c6):
    """Daily rule on the 6-hour grid: decide at each 00:00 UTC close, trade at the next day's close."""
    daily = c6[c6.index.hour == 0]
    pos = brk(daily, 20, 10)
    pos.index = pos.index + pd.Timedelta(hours=24)              # the trade happens a day later
    held_at = pos.reindex(c6.index, method="ffill")
    return held_at.shift(1)                                     # a 6-hour bar earns what was held at its start


def held_6h(c6):
    return brk(c6, 80, 40).shift(2)                             # decide at a close, trade at the next close


def paths(series, kind, s, e):
    out = {}
    for k, c in series.items():
        if len(c.loc[:pd.Timestamp(s) - pd.Timedelta(days=1)]) < 30 * 4:
            continue
        h = (held_daily(c) if kind == "daily" else held_6h(c)).loc[s:e]
        r = c.pct_change().loc[s:e]
        m = r.notna() & h.notna()
        if m.sum() >= 240:
            out[k] = (r[m].to_numpy(), h[m].to_numpy())
    return out


def evaluate(series, kind, rng):
    res = {}
    for lab, (s, e) in PERIODS.items():
        ps = paths(series, kind, s, e)
        if len(ps) < 5:
            res[lab] = None; continue
        ret, dd = c3.portfolio(ps)
        hret, hdd = c3.hold_portfolio(ps)
        g = c3.growth(ps)
        sims = np.array([c3.growth(ps, rng.integers(1, 40_000, len(ps))) for _ in range(c3.N_FLIPS)])
        res[lab] = dict(n=len(ps), ret=ret, dd=dd, hold=hret, hold_dd=hdd, p=float(np.mean(sims >= g)),
                        trades=int(sum(np.abs(np.diff(h)).sum() for r, h in ps.values())))
    return res


def fmt(v):
    if not v:
        return "too few coins"
    return (f"{v['ret'] * 100:+.0f}% vs hold {v['hold'] * 100:+.0f}% (drop {v['dd'] * 100:.0f}% vs "
            f"{v['hold_dd'] * 100:.0f}%), {v['n']} coins, {v['trades']} trades, p={v['p']:.3f}")


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(c3.SEED + 8)
    if c3.SYNTHETIC:
        series = synthetic()
    else:
        series = {}
        for k in COINS:
            s = coinbase_6h(k)
            if s is not None and len(s) > 400:
                series[k] = s
            print(f"  {k}: {0 if s is None else len(s)} bars", flush=True)
    out(f"# Crypto backtest c8: check every 6 hours or once a day?{' [SYNTHETIC TEST DATA]' if c3.SYNTHETIC else ''}")
    out(f"{len(series)} Coinbase coins: {', '.join(series)}. 0.3% per buy/sell. BETTER = 6H made more than DAILY in "
        f"2+ of 3 periods, smaller worst drop in 2+ of 3, and coin flip p < 0.05 in 2+ of 3.")
    d = evaluate(series, "daily", rng)
    h = evaluate(series, "6h", rng)
    out("")
    out("**DAILY:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in d.items()))
    out("**6H:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in h.items()))
    both = [l for l in PERIODS if d.get(l) and h.get(l)]
    more = sum(h[l]["ret"] > d[l]["ret"] for l in both)
    smaller = sum(h[l]["dd"] > d[l]["dd"] for l in both)
    timed = sum(h[l]["p"] < 0.05 for l in both)
    better = len(both) == 3 and more >= 2 and smaller >= 2 and timed >= 2
    out(f"-> 6H made more than DAILY in {more} of {len(both)}, smaller worst drop in {smaller} of {len(both)}, "
        f"beat random timing in {timed} of {len(both)}")
    out("")
    out(f"**RESULT: checking every 6 hours is {'BETTER' if better else 'NOT better'} than once a day.**")
    return lines


if __name__ == "__main__":
    try:
        lines = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Crypto backtest c8", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")
    if c3.WEBHOOK and not c3.SYNTHETIC:
        text = "\n".join(lines) + "\nFull results: research/results/crypto_c8_results.md"
        for k in range(0, len(text), 1900):
            try:
                requests.post(c3.WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
                time.sleep(1)
            except requests.RequestException:
                pass
