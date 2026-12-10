# Crypto backtest c11 - at the real 0.8% fee, does sizing each breakout trade by the coin's volatility give more
# return per unit of drop on BIGGER coins? Runs on GitHub Actions (.github/workflows/crypto-backtest-c11.yml).
# Research only: never trades, never changes a bot. Results: research/results/crypto_c11_results.md + Discord.
#
# WHY (Dec 10, 2026): c9 found volatility sizing cut losses and drops by about a third, but on small fading coins
# where the breakout itself didn't work. It was never tried on the bigger coins the breakout does work on, or at
# the real small-account fee (0.8%, see c10). Smaller positions also mean smaller fees in dollars.
# RULES (fixed before running; daily closes, decide at close t, trade at close t+1, 0.8% per buy and per sell):
#   BRK      the live breakout wallet: buy above the 20-day high close, sell below the 10-day low close, full size.
#   BRK-VOL  same signals; each trade's size is fixed when bought = min(1, 60% / the coin's 30-day yearly
#            volatility), exactly as c9. The rest stays in cash.
# JUDGING SET: the c6 coins (BRK-VOL never run there). Periods 2018-2019, 2020-2021, 2022-2023, 2024-now.
# HELPS (fixed before running) if BRK-VOL on the judging set:
#   (a) more return per unit of worst drop (return / |worst drop|) than BRK in 3+ of 4 periods,
#   (b) money made in 3+ of 4 periods,
#   (c) a smaller worst drop than holding in every period,
#   (d) better-than-random timing (coin flip p < 0.05) in 3+ of 4.
#   This is the second test on the c6 coins today (c10 was first), so a pass is a candidate for the March 8 review,
#   not proof. REFERENCE ONLY: BTC/ETH/SOL (the live coins) and the original 62 (prices already looked at).

import os, time, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def _mod(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


c3 = _mod("c3", "backtest_c3_trend_many_coins.py")
c6 = _mod("c6", "backtest_c6_breakout_new_coins.py")
c9 = _mod("c9", "backtest_c9_breakout_third_set.py")
c3.MIN_HISTORY = 30
c9.c3 = c3                                   # c9.vol_sized only needs numpy/pandas; keep one shared c3
OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c11_results.md")
PERIODS = c6.PERIODS
FEE = 0.008
OLD = list(c3.TICKERS)


def evaluate(px, pos, rng, min_coins=8, flips=True):
    res, old = {}, c3.COST
    c3.COST = FEE
    try:
        for lab, (s, e) in PERIODS.items():
            paths = c6.paths_for(px, pos, s, e)
            if len(paths) < min_coins:
                res[lab] = None; continue
            ret, dd = c3.portfolio(paths)
            hret, hdd = c3.hold_portfolio(paths)
            g = c3.growth(paths)
            p = None
            if flips:
                sims = np.array([c3.growth(paths, rng.integers(1, 10_000, len(paths))) for _ in range(c3.N_FLIPS)])
                p = float(np.mean(sims >= g))
            res[lab] = dict(coins=len(paths), ret=ret, dd=dd, hold=hret, hold_dd=hdd, p=p,
                            ratio=ret / abs(dd) if dd else 0.0,
                            size=float(np.mean([h[h > 0].mean() if (h > 0).any() else 0 for r, h in paths.values()])))
    finally:
        c3.COST = old
    return res


def fmt(v):
    if not v:
        return "too few coins"
    return (f"{v['ret'] * 100:+.0f}% vs hold {v['hold'] * 100:+.0f}% (drop {v['dd'] * 100:.0f}% vs "
            f"{v['hold_dd'] * 100:.0f}%), return/drop {v['ratio']:.2f}, avg size {v['size']:.0%}, {v['coins']} coins"
            + ("" if v["p"] is None else f", p={v['p']:.3f}"))


def both(px, rng, **kw):
    pos = {k: c6.brk_pos(px[k]) for k in px.columns}
    plain = evaluate(px, pos, rng, **kw)
    vols = evaluate(px, {k: c9.vol_sized(px[k], pos[k]) for k in px.columns}, rng, **kw)
    return plain, vols


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(c3.SEED + 11)
    c3.TICKERS = list(c6.NEW)
    pxn = c3.load()
    out(f"# Crypto backtest c11: volatility sizing on bigger coins at real fees (0.8%)"
        f"{' [SYNTHETIC TEST DATA]' if c3.SYNTHETIC else ''}")
    out(f"Judging set: {pxn.shape[1]} c6 coins, {pxn.index[0].date()} to {pxn.index[-1].date()}. HELPS = more "
        "return per unit of drop than BRK in 3+ of 4 periods, money made in 3+ of 4, smaller drop than holding in all, "
        "coin flip p < 0.05 in 3+ of 4 (fixed before running).")
    out("")
    plain, vols = both(pxn, rng)
    out("**BRK (live) at 0.8%:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in plain.items()))
    out("**BRK-VOL at 0.8%:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in vols.items()))
    labs = [l for l in PERIODS if plain.get(l) and vols.get(l)]
    better = sum(vols[l]["ratio"] > plain[l]["ratio"] for l in labs)
    made = sum(vols[l]["ret"] > 0 for l in labs)
    drops = all(vols[l]["dd"] > vols[l]["hold_dd"] for l in labs)
    timed = sum(vols[l]["p"] is not None and vols[l]["p"] < 0.05 for l in labs)
    helps = len(labs) >= 3 and better >= 3 and made >= 3 and drops and timed >= 3
    out(f"-> **BRK-VOL {'HELPS' if helps else 'does NOT help'}** (more return per unit of drop in {better} of "
        f"{len(labs)}, made money in {made} of {len(labs)}, smaller drops than holding in "
        f"{'all' if drops else 'NOT all'}, better-than-random timing in {timed} of {len(labs)})")
    try:
        c3.TICKERS = OLD
        pxo = c3.load()
        live3 = pxo[[k for k in ("BTC", "ETH", "SOL") if k in pxo.columns]]
        out("")
        out("**Reference only (prices already looked at)**")
        p3, v3 = both(live3, rng, min_coins=2, flips=False)
        out("- BTC/ETH/SOL, BRK: " + " | ".join(f"{lab} {fmt(v)}" for lab, v in p3.items()))
        out("- BTC/ETH/SOL, BRK-VOL: " + " | ".join(f"{lab} {fmt(v)}" for lab, v in v3.items()))
        po, vo = both(pxo, rng, flips=False)
        out("- Original 62, BRK: " + " | ".join(f"{lab} {fmt(v)}" for lab, v in po.items()))
        out("- Original 62, BRK-VOL: " + " | ".join(f"{lab} {fmt(v)}" for lab, v in vo.items()))
    except Exception as e:
        out(f"Reference sets: could not load ({e.__class__.__name__})")
    out("")
    out(f"**RESULT: volatility sizing {'HELPS: candidate for the March 8 review (Wyatt decides)' if helps else 'does not help enough; keep the live wallet as it is'}.**")
    return lines


if __name__ == "__main__":
    try:
        lines = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Crypto backtest c11", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")
    if c3.WEBHOOK and not c3.SYNTHETIC:
        import requests
        text = "\n".join(lines) + "\nFull results: research/results/crypto_c11_results.md"
        for k in range(0, len(text), 1900):
            try:
                requests.post(c3.WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
                time.sleep(1)
            except requests.RequestException:
                pass
