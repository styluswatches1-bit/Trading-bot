# Crypto backtest c6 - does the 20-day breakout still work on ~50 coins NO earlier test used, and does one fix for
# its weak spot (down years) help? Runs on GitHub Actions (.github/workflows/crypto-backtest-c6.yml).
# Results: research/results/crypto_c6_results.md and the crypto bot's Discord channel.
#
# WHY: c3-c5 used the same 62 coins, so every new idea tested on them is judged on prices already looked at, which
# makes lucky results look real. These coins have never been used: a result here is new evidence.
# RULES (both fixed before running):
#   BRK      buy when the daily close beats the highest close of the 20 days before, sell when it falls below the
#            lowest close of the 10 days before (exactly as c4/c5 and the paper breakout wallet).
#   BRK+BTC  the same, but new buys only while Bitcoin's close is above its 200-day average (sells unchanged).
#            Why this fix: c5 showed the breakout loses money in down years (2018-19, 2022-23), when most breakouts
#            are short bear-market rallies; Bitcoin's trend is the usual way to tell a down market.
# Costs 0.3% per buy/sell, trade at the next day's close, equal money per coin, coins join a period if they have
# 30+ days of prices before it. Periods: 2018-2019, 2020-2021, 2022-2023, 2024-now.
# PASS for BRK on the new coins (the bar the original coins met in c4/c5): a smaller worst drop than holding in
#   every period, money made in 3+ of 4 periods, and better-than-random timing (coin flip p < 0.05) in 3+ of 4.
# FIX WORKS if BRK+BTC on the new coins: does better than BRK in BOTH down periods (2018-2019 and 2022-2023) AND
#   meets the same pass bar itself.
# The original 62 coins are shown for BRK+BTC too, for reference only (prices already looked at).

import os, time, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c3", os.path.join(HERE, "backtest_c3_trend_many_coins.py"))
c3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c3)
c3.MIN_HISTORY = 30
OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c6_results.md")
PERIODS = {"2018-2019": ("2018-01-01", "2019-12-31"), "2020-2021": ("2020-01-01", "2021-12-31"),
           "2022-2023": ("2022-01-01", "2023-12-31"), "2024-now": ("2024-01-01", "2100-01-01")}
DOWN = ("2018-2019", "2022-2023")
OLD = list(c3.TICKERS)
# Coins not in c3's list. Yahoo adds a number to some symbols to tell coins with the same letters apart.
NEW = ["KCS", "OKB", "CRO", "LEO", "HT", "FET", "OCEAN", "INJ", "AR", "GALA", "IMX10603", "LDO", "OP", "ARB11841",
       "SUI20947", "APT21794", "SEI", "TIA22861", "PEPE24478", "FLOKI", "WLD", "STX4847", "KAS", "TON11419", "XDC",
       "QNT", "FLOW", "MINA", "ROSE", "CELO", "ANKR", "SKL", "STORJ", "BAND", "KNC", "LRC", "1INCH", "SUSHI", "YFI",
       "BAL", "UMA", "CVX", "FXS", "RPL", "KAVA", "IOTX", "RVN", "ZEN", "SYS", "NMR", "OGN", "CTSI", "GLM", "CHR",
       "DENT", "RSR", "COTI", "CELR", "XEC", "JST", "SXP", "API3", "MASK", "AGIX", "GNO", "ILV", "BLUR", "PENDLE"]


def brk_pos(c, btc_ok=None, n_hi=20, n_lo=10):
    """1 = hold, 0 = cash. btc_ok (optional): new buys only on days it is True."""
    hi, lo = c.rolling(n_hi).max().shift(1), c.rolling(n_lo).min().shift(1)
    ok = btc_ok.reindex(c.index).fillna(False) if btc_ok is not None else None
    p, held = [], 0.0
    for i, (v, h, l) in enumerate(zip(c, hi, lo)):
        if np.isnan(v) or np.isnan(h):
            p.append(np.nan); continue
        if held == 0 and v > h and (ok is None or ok.iloc[i]):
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
        r, h = ret[k].loc[s:e], pos[k].shift(2).loc[s:e]   # decide at close t, trade at close t+1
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
        res[lab] = dict(coins=len(paths), ret=ret, dd=dd, hold=hret, hold_dd=hdd, g=g, p=float(np.mean(sims >= g)),
                        trades=int(sum(np.abs(np.diff(h)).sum() for r, h in paths.values())))
    return res


def bar(res):
    ok = [v for v in res.values() if v]
    if len(ok) < 3:
        return False, "fewer than 3 periods with 8+ coins"
    drops = all(v["dd"] > v["hold_dd"] for v in ok)
    made = sum(v["ret"] > 0 for v in ok)
    timed = sum(v["p"] < 0.05 for v in ok)
    passed = drops and made >= 3 and timed >= 3
    return passed, (f"smaller drops than holding in {'all' if drops else 'NOT all'} periods, made money in {made} of "
                    f"{len(ok)}, better-than-random timing in {timed} of {len(ok)}")


def fmt(v):
    if not v:
        return "too few coins"
    return (f"{v['ret'] * 100:+.0f}% vs hold {v['hold'] * 100:+.0f}% (drop {v['dd'] * 100:.0f}% vs {v['hold_dd'] * 100:.0f}%), "
            f"{v['coins']} coins, {v['trades']} trades, p={v['p']:.3f}")


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(c3.SEED + 6)
    c3.TICKERS = ["BTC"] + NEW
    pxn = c3.load()
    btc = pxn["BTC"] if "BTC" in pxn else None
    pxn = pxn.drop(columns=["BTC"], errors="ignore")
    if btc is None:
        raise RuntimeError("could not load BTC prices for the filter")
    btc_ok = btc > btc.rolling(200, min_periods=200).mean()
    out(f"# Crypto backtest c6: the 20-day breakout on {pxn.shape[1]} never-used coins{' [SYNTHETIC TEST DATA]' if c3.SYNTHETIC else ''}")
    out(f"New coins loaded: {', '.join(pxn.columns)}. Daily closes {pxn.index[0].date()} to {pxn.index[-1].date()}.")
    out("PASS = smaller worst drop than holding in every period, money made in 3+ of 4, coin flip p < 0.05 in 3+ of 4. "
        "FIX WORKS = BRK+BTC beats BRK in both down periods (2018-19, 2022-23) and passes the same bar.")
    plain = evaluate(pxn, {k: brk_pos(pxn[k]) for k in pxn.columns}, rng)
    filt = evaluate(pxn, {k: brk_pos(pxn[k], btc_ok) for k in pxn.columns}, rng)
    p_ok, p_why = bar(plain)
    f_ok, f_why = bar(filt)
    out("")
    out("**BRK on the new coins:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in plain.items()))
    out(f"-> {'PASS' if p_ok else 'FAIL'} ({p_why})")
    out("**BRK+BTC (fix) on the new coins:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in filt.items()))
    better_down = all(plain.get(l) and filt.get(l) and filt[l]["ret"] > plain[l]["ret"] for l in DOWN)
    fix = better_down and f_ok
    out(f"-> fix {'WORKS' if fix else 'does not work'} (better than BRK in both down periods: {'yes' if better_down else 'no'}; "
        f"own bar: {f_why})")
    try:
        c3.TICKERS = OLD
        pxo = c3.load()
        btc_o = pxo["BTC"] > pxo["BTC"].rolling(200, min_periods=200).mean()
        old_f = evaluate(pxo, {k: brk_pos(pxo[k], btc_o) for k in pxo.columns}, rng)
        out("**BRK+BTC on the original 62 coins** (reference only, prices already looked at): " +
            " | ".join(f"{lab} {fmt(v)}" for lab, v in old_f.items()))
    except Exception as e:
        out(f"Original coins: could not load ({e.__class__.__name__})")
    out("")
    out(f"**RESULT: breakout on never-used coins {'PASSED' if p_ok else 'FAILED'}; Bitcoin-trend fix "
        f"{'WORKS' if fix else 'does not work'}.**")
    return lines


if __name__ == "__main__":
    try:
        lines = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Crypto backtest c6", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")
    if c3.WEBHOOK and not c3.SYNTHETIC:
        import requests
        text = "\n".join(lines) + "\nFull results: research/results/crypto_c6_results.md"
        for k in range(0, len(text), 1900):
            try:
                requests.post(c3.WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
                time.sleep(1)
            except requests.RequestException:
                pass
