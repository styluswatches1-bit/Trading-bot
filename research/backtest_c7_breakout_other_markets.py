# Backtest c7 - does the 20-day breakout work outside crypto (about 50 stock, bond, gold, oil and currency ETFs since
# 2007), and does a market-trend filter fix its down years there? Runs on GitHub Actions
# (.github/workflows/crypto-backtest-c7.yml). Results: research/results/crypto_c7_results.md and the crypto Discord.
#
# WHY: c4 and c6 passed the breakout on unseen crypto years and unseen coins. All crypto daily prices are now used,
# so the only never-seen data left is other markets. If the same rule works there, the crypto result is the
# well-known "trend" effect rather than luck. c6's Bitcoin-trend fix helped a lot from 2022 on but hurt 2018-19;
# its stock-market twin (new buys only while the S&P 500 is above its 200-day average) gets a fair test here.
# RULES (fixed before running, the same as c6): BRK = buy when the daily close beats the highest close of the 20
# days before, sell below the lowest close of the 10 days before. BRK+SPY = the same, new buys only while SPY's
# close is above its 200-day average. Trade at the next day's close, 0.1% per buy/sell (ETF spreads; no
# commissions), equal money per fund, a fund joins a period if it has 30+ days of prices before it.
# PERIODS: 2007-2009 (financial crisis), 2010-2014, 2015-2019, 2020-2022 (covid crash + 2022 bear), 2023-now.
# PASS for BRK: a smaller worst drop than holding in every period, money made in 3+ of 5, and better-than-random
#   timing (coin flip p < 0.05, average growth per fund) in 3+ of 5.
# FIX WORKS if BRK+SPY does better than BRK in BOTH down periods (2007-2009 and 2020-2022) AND passes the same bar.

import os, time, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c3", os.path.join(HERE, "backtest_c3_trend_many_coins.py"))
c3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c3)
c3.MIN_HISTORY = 30
c3.COST = 0.001
OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c7_results.md")
PERIODS = {"2007-2009": ("2007-01-01", "2009-12-31"), "2010-2014": ("2010-01-01", "2014-12-31"),
           "2015-2019": ("2015-01-01", "2019-12-31"), "2020-2022": ("2020-01-01", "2022-12-31"),
           "2023-now": ("2023-01-01", "2100-01-01")}
DOWN = ("2007-2009", "2020-2022")
FUNDS = ["SPY", "QQQ", "IWM", "DIA", "MDY", "EFA", "EEM", "EWJ", "EWG", "EWU", "EWZ", "EWC", "EWA", "FXI", "EWY",
         "EWT", "TLT", "IEF", "SHY", "LQD", "HYG", "TIP", "AGG", "GLD", "SLV", "USO", "UNG", "DBA", "DBC", "UUP",
         "FXE", "FXY", "FXB", "VNQ", "XLE", "XLF", "XLK", "XLV", "XLY", "XLP", "XLI", "XLU", "XLB", "SMH", "IBB",
         "GDX", "XME", "KRE", "ITB", "XHB"]


def load():
    if c3.SYNTHETIC:
        c3.START = "2005-06-01"
        px = c3.load()
        px.columns = FUNDS[:px.shape[1]]
        return px
    import yfinance as yf
    cols = {}
    for k in FUNDS:
        for attempt in range(3):
            try:
                d = yf.download(k, start="2005-06-01", auto_adjust=True, progress=False, threads=False)
                c = d["Close"]
                if isinstance(c, pd.DataFrame):
                    c = c.iloc[:, 0]
                c = c.dropna()
                if len(c) > 250:
                    cols[k] = c
                break
            except Exception as e:
                print(f"  {k}: {e.__class__.__name__}, retrying", flush=True)
                time.sleep(5 * (attempt + 1))
        time.sleep(0.3)
    px = pd.DataFrame(cols).sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None).normalize()
    return px[~px.index.duplicated()]


def brk_pos(c, ok=None, n_hi=20, n_lo=10):
    hi, lo = c.rolling(n_hi).max().shift(1), c.rolling(n_lo).min().shift(1)
    okv = ok.reindex(c.index).ffill().fillna(False) if ok is not None else None
    p, held = [], 0.0
    for i, (v, h, l) in enumerate(zip(c, hi, lo)):
        if np.isnan(v) or np.isnan(h):
            p.append(np.nan); continue
        if held == 0 and v > h and (okv is None or okv.iloc[i]):
            held = 1.0
        elif held == 1 and v < l:
            held = 0.0
        p.append(held)
    return pd.Series(p, index=c.index)


def paths_for(px, pos, s, e):
    ret = px.pct_change()
    out = {}
    for k in px.columns:
        c = px[k]
        if c.first_valid_index() is None or len(c.loc[:pd.Timestamp(s) - pd.Timedelta(days=1)].dropna()) < c3.MIN_HISTORY:
            continue
        r, h = ret[k].loc[s:e], pos[k].shift(2).loc[s:e]
        m = r.notna() & h.notna()
        if m.sum() >= 60:
            out[k] = (r[m].to_numpy(), h[m].to_numpy())
    return out


def evaluate(px, pos, rng):
    res = {}
    for lab, (s, e) in PERIODS.items():
        paths = paths_for(px, pos, s, e)
        if len(paths) < 8:
            res[lab] = None; continue
        ret, dd = c3.portfolio(paths)
        hret, hdd = c3.hold_portfolio(paths)
        g = c3.growth(paths)
        sims = np.array([c3.growth(paths, rng.integers(1, 10_000, len(paths))) for _ in range(c3.N_FLIPS)])
        res[lab] = dict(n=len(paths), ret=ret, dd=dd, hold=hret, hold_dd=hdd, p=float(np.mean(sims >= g)),
                        trades=int(sum(np.abs(np.diff(h)).sum() for r, h in paths.values())))
    return res


def bar(res):
    ok = [v for v in res.values() if v]
    if len(ok) < 4:
        return False, "fewer than 4 periods with 8+ funds"
    drops = all(v["dd"] > v["hold_dd"] for v in ok)
    made, timed = sum(v["ret"] > 0 for v in ok), sum(v["p"] < 0.05 for v in ok)
    need = (len(ok) // 2) + 1
    return (drops and made >= need and timed >= need,
            f"smaller drops than holding in {'all' if drops else 'NOT all'} periods, made money in {made} of {len(ok)}, "
            f"better-than-random timing in {timed} of {len(ok)}")


def fmt(v):
    if not v:
        return "too few funds"
    return (f"{v['ret'] * 100:+.0f}% vs hold {v['hold'] * 100:+.0f}% (drop {v['dd'] * 100:.0f}% vs {v['hold_dd'] * 100:.0f}%), "
            f"{v['n']} funds, {v['trades']} trades, p={v['p']:.3f}")


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(c3.SEED + 7)
    px = load()
    if "SPY" not in px:
        raise RuntimeError("could not load SPY for the market filter")
    spy_ok = px["SPY"] > px["SPY"].rolling(200, min_periods=200).mean()
    out(f"# Backtest c7: the 20-day breakout on {px.shape[1]} stock, bond, gold and other ETFs"
        f"{' [SYNTHETIC TEST DATA]' if c3.SYNTHETIC else ''}")
    out(f"Funds: {', '.join(px.columns)}. Daily closes {px.index[0].date()} to {px.index[-1].date()}, 0.1% per buy/sell.")
    out("PASS = smaller worst drop than holding in every period, money made in 3+ of 5, coin flip p < 0.05 in 3+ of 5. "
        "FIX WORKS = BRK+SPY beats BRK in both down periods (2007-09, 2020-22) and passes the same bar.")
    plain = evaluate(px, {k: brk_pos(px[k]) for k in px.columns}, rng)
    filt = evaluate(px, {k: brk_pos(px[k], spy_ok) for k in px.columns}, rng)
    p_ok, p_why = bar(plain)
    f_ok, f_why = bar(filt)
    better_down = all(plain.get(l) and filt.get(l) and filt[l]["ret"] > plain[l]["ret"] for l in DOWN)
    fix = better_down and f_ok
    out("")
    out("**BRK:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in plain.items()))
    out(f"-> {'PASS' if p_ok else 'FAIL'} ({p_why})")
    out("**BRK+SPY (fix):** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in filt.items()))
    out(f"-> fix {'WORKS' if fix else 'does not work'} (better than BRK in both down periods: "
        f"{'yes' if better_down else 'no'}; own bar: {f_why})")
    out("")
    out(f"**RESULT: breakout outside crypto {'PASSED' if p_ok else 'FAILED'}; market-trend fix {'WORKS' if fix else 'does not work'}.**")
    return lines


if __name__ == "__main__":
    try:
        lines = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Backtest c7", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")
    if c3.WEBHOOK and not c3.SYNTHETIC:
        import requests
        text = "\n".join(lines) + "\nFull results: research/results/crypto_c7_results.md"
        for k in range(0, len(text), 1900):
            try:
                requests.post(c3.WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
                time.sleep(1)
            except requests.RequestException:
                pass
