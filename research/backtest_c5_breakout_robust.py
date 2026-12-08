# Crypto backtest c5 - is the 20-day breakout result (c4 PASS) robust, and how does it do on coins the crypto bot
# can actually trade on Solana? Runs on GitHub Actions (.github/workflows/crypto-backtest-c5.yml).
# Results: research/results/crypto_c5_results.md and the crypto bot's Discord channel.
#
# WHY: c4 found BRK (buy a 20-day high, sell a 10-day low) made money with much smaller drops than holding, and
# beat random timing, in two periods c3 never judged (2018-2019 and 2020-2021). A real edge should not vanish
# when costs rise a little, trades happen a day later, or the 20/10 numbers move a bit. If it only works at
# exactly 20/10 and 0.3%, it is probably luck.
# CHECKS (all fixed in advance; same 62 Yahoo coins as c3/c4; periods 2018-2019, 2020-2021, 2022-2023, 2024-now):
#   Every check below also needs better-than-random timing (coin flip p < 0.10) in 3+ of the 4 periods, because
#   "made money" alone is too easy (a few lucky coins can lift an equal-money portfolio even in random prices).
#   A. Higher cost: BRK 20/10 at 1.0% per buy/sell (closer to small trades on Solana): made money in 3+ of the
#      4 periods, and a smaller worst drop than holding in all 4.
#   B. Slower trades: BRK 20/10 traded 2 days after the signal instead of 1: made money in 3+ of 4 periods.
#   C. Nearby settings: 10/5, 30/15 and 55/20 (the classic "turtle" numbers), 0.3% cost: each made money in 3+
#      of 4 periods.
#   ROBUST = A and B and C all hold.
#   D. Solana coins (information only, short history): BRK 20/10 on big coins tradable on Solana, 2024-now.
# Paper only: ROBUST means "worth a paper test in the crypto bot", decided by Wyatt.

import os, time, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c3", os.path.join(HERE, "backtest_c3_trend_many_coins.py"))
c3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c3)

c3.MIN_HISTORY = 30    # as c4. (The first c5 run used 60, which dropped 2018-2019: Yahoo's prices for most coins
                       # start in Nov 2017. Fixed so all 4 planned periods run; the checks are unchanged.)
OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c5_results.md")
PERIODS = {"2018-2019": ("2018-01-01", "2019-12-31"), "2020-2021": ("2020-01-01", "2021-12-31"),
           "2022-2023": ("2022-01-01", "2023-12-31"), "2024-now": ("2024-01-01", "2100-01-01")}
# Yahoo symbols for big coins tradable on Solana (first symbol that loads is used); BTC/ETH as wrapped versions
SOLANA = {"SOL": ["SOL"], "BTC": ["BTC"], "ETH": ["ETH"], "JUP": ["JUP29210", "JUP"], "BONK": ["BONK"],
          "WIF": ["WIF"], "RAY": ["RAY"], "JTO": ["JTO"], "PYTH": ["PYTH"], "RENDER": ["RENDER", "RNDR"],
          "HNT": ["HNT"], "ORCA": ["ORCA"], "POPCAT": ["POPCAT28782", "POPCAT"], "W": ["W85150", "W"],
          "MEW": ["MEW30126", "MEW"], "TRUMP": ["TRUMP35336", "TRUMP"], "FARTCOIN": ["FARTCOIN33597", "FARTCOIN"]}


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


def paths_for(px, pos, s, e, lag):
    """Like c3.coin_paths, with a chosen trade delay (lag 1 = next day's close)."""
    ret = px.pct_change()
    out = {}
    for k in px.columns:
        c = px[k]
        if c.first_valid_index() is None or len(c.loc[:pd.Timestamp(s) - pd.Timedelta(days=1)].dropna()) < c3.MIN_HISTORY:
            continue
        r, h = ret[k].loc[s:e], pos[k].shift(1 + lag).loc[s:e]
        m = r.notna() & h.notna()
        if m.sum() >= 60:
            out[k] = (r[m].to_numpy(), h[m].to_numpy())
    return out


def run(px, n_hi, n_lo, cost, lag, rng, flips=True, periods=PERIODS):
    pos = {k: brk(px[k], n_hi, n_lo) for k in px.columns}
    res = {}
    old = c3.COST
    c3.COST = cost
    try:
        for lab, (s, e) in periods.items():
            paths = paths_for(px, pos, s, e, lag)
            if len(paths) < 3:
                res[lab] = None; continue
            ret, dd = c3.portfolio(paths)
            hret, hdd = c3.hold_portfolio(paths)
            g = c3.growth(paths)
            p = None
            if flips:
                sims = np.array([c3.growth(paths, rng.integers(1, 10_000, len(paths))) for _ in range(c3.N_FLIPS)])
                p = float(np.mean(sims >= g))
            res[lab] = dict(coins=len(paths), ret=ret, dd=dd, hold=hret, hold_dd=hdd, p=p)
    finally:
        c3.COST = old
    return res


def load_solana():
    if c3.SYNTHETIC:
        return c3.load().iloc[:, :8]
    import yfinance as yf
    cols = {}
    for name, syms in SOLANA.items():
        for sym in syms:
            try:
                d = yf.download(f"{sym}-USD", start="2020-01-01", auto_adjust=True, progress=False, threads=False)
                c = d["Close"]
                if isinstance(c, pd.DataFrame):
                    c = c.iloc[:, 0]
                c = c.dropna()
                if len(c) > 120:
                    cols[name] = c
                    break
            except Exception:
                pass
            time.sleep(0.5)
    px = pd.DataFrame(cols).sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None).normalize()
    return px[~px.index.duplicated()]


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(c3.SEED + 5)
    px = c3.load()
    out(f"# Crypto backtest c5: is the 20-day breakout robust?{' [SYNTHETIC TEST DATA]' if c3.SYNTHETIC else ''}")
    out(f"{px.shape[1]} coins from Yahoo, {px.index[0].date()} to {px.index[-1].date()}. A coin joins a period if it has "
        f"{c3.MIN_HISTORY}+ days of prices before it. Base: BRK 20/10, 0.3% per buy/sell, trade the next day.")
    fmt = lambda v: "too few coins" if not v else (f"{v['ret'] * 100:+.0f}% vs hold {v['hold'] * 100:+.0f}% (drop "
                                                   f"{v['dd'] * 100:.0f}% vs {v['hold_dd'] * 100:.0f}%)"
                                                   + ("" if v["p"] is None else f" p={v['p']:.3f}"))
    made = lambda res: sum(1 for v in res.values() if v and v["ret"] > 0)
    timed = lambda res: sum(1 for v in res.values() if v and v["p"] is not None and v["p"] < 0.10)

    base = run(px, 20, 10, 0.003, 1, rng)
    out("**Base (20/10, 0.3%):** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in base.items()))
    a = run(px, 20, 10, 0.010, 1, rng)
    ok_a = made(a) >= 3 and timed(a) >= 3 and all(v and v["dd"] > v["hold_dd"] for v in a.values())
    out(f"**A. 1% cost:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in a.items()) + f" -> {'ok' if ok_a else 'FAIL'}")
    b = run(px, 20, 10, 0.003, 2, rng)
    ok_b = made(b) >= 3 and timed(b) >= 3
    out(f"**B. 2-day delay:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in b.items()) + f" -> {'ok' if ok_b else 'FAIL'}")
    ok_c = True
    for n_hi, n_lo in ((10, 5), (30, 15), (55, 20)):
        r = run(px, n_hi, n_lo, 0.003, 1, rng)
        ok = made(r) >= 3 and timed(r) >= 3
        ok_c &= ok
        out(f"**C. {n_hi}/{n_lo}:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in r.items()) + f" -> {'ok' if ok else 'FAIL'}")
    out("")
    robust = ok_a and ok_b and ok_c
    out(f"**RESULT: the 20-day breakout is {'ROBUST' if robust else 'NOT robust'}** (A {'ok' if ok_a else 'fail'}, "
        f"B {'ok' if ok_b else 'fail'}, C {'ok' if ok_c else 'fail'}).")
    try:
        sp = load_solana()
        c3.MIN_HISTORY = 30
        d = run(sp, 20, 10, 0.003, 1, rng, periods={"2024-now": ("2024-01-01", "2100-01-01"),
                                                     "2025-now": ("2025-01-01", "2100-01-01")})
        out(f"**D. Solana coins** ({', '.join(sp.columns)}; information only): " +
            " | ".join(f"{lab} {fmt(v)}" for lab, v in d.items()))
    except Exception as e:
        out(f"D. Solana coins: could not load ({e.__class__.__name__})")
    return lines


if __name__ == "__main__":
    try:
        lines = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Crypto backtest c5", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")
    if c3.WEBHOOK and not c3.SYNTHETIC:
        import requests
        text = "\n".join(lines) + "\nFull results: research/results/crypto_c5_results.md"
        for k in range(0, len(text), 1900):
            try:
                requests.post(c3.WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
                time.sleep(1)
            except requests.RequestException:
                pass
