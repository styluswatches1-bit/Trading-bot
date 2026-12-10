# Crypto backtest c10 - with REAL small-account fees (0.8% a trade), which daily rule keeps the most money?
# Runs on GitHub Actions (.github/workflows/crypto-backtest-c10.yml). Research only: it never trades and never
# changes a bot. Results: research/results/crypto_c10_results.md and the crypto bot's Discord channel.
#
# WHY (Dec 10, 2026): the crypto paper fee went from 0.3% to 0.8% (Kraken Pro's starting tier, market order).
# c5 found the live 20/10 breakout weak at 1%. A slower breakout trades less often, so it pays fewer fees; c5 also
# found 30/15 held up at 0.3%. This test asks, before the March 8, 2027 review, whether a slower setting would
# keep more money at the real fee. Under the rule freeze nothing changes live until Wyatt decides on March 8.
#
# RULES TESTED (all daily closes, decide at close t, trade at close t+1, equal money per coin, cash when out):
#   BRK 20/10  the live breakout wallet (buy above the 20-day high close, sell below the 10-day low close)
#   BRK 30/15  slower breakout
#   BRK 55/20  the classic "turtle" numbers
#   T200       the live trend wallet (hold while the close is above its 200-day average)
# FEES: 0.8% per buy and per sell (market order, Kraken Pro starting tier). Information only: 0.4% (resting limit
#   order, same tier) for the live 20/10, to show what limit orders would save.
# JUDGING SET: the 68 coins first used in c6 (only 20/10 has been run on them; 30/15, 55/20 and T200 never have).
#   Coins join a period with 30+ days of prices before it. Periods 2018-2019, 2020-2021, 2022-2023, 2024-now.
# PASS (fixed before running) for 30/15, 55/20 or T200 on the judging set at 0.8%:
#   (a) more money than BRK 20/10 at 0.8% in 3+ of 4 periods,
#   (b) money made in 3+ of 4 periods,
#   (c) a smaller worst drop than holding in every period,
#   (d) better-than-random timing (coin flip p < 0.05) in 3+ of 4 periods.
#   PASS means "worth a paper wallet after the March 8 review", decided by Wyatt. Not proof: one test, one set.
# REFERENCE ONLY (prices already looked at in c3-c5): BTC/ETH/SOL (the live wallet's coins) and the original 62.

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
c3.MIN_HISTORY = 30
OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c10_results.md")
PERIODS = c6.PERIODS
FEE, MAKER = 0.008, 0.004
RULES = {"BRK 20/10": ("brk", 20, 10), "BRK 30/15": ("brk", 30, 15), "BRK 55/20": ("brk", 55, 20),
         "T200": ("sma", 200, None)}
LIVE = "BRK 20/10"
OLD = list(c3.TICKERS)


def pos_for(c, kind, a, b):
    if kind == "brk":
        return c6.brk_pos(c, n_hi=a, n_lo=b)
    avg = c.rolling(a, min_periods=a).mean()
    return (c > avg).astype(float).where(avg.notna() & c.notna())


def evaluate(px, rule, cost, rng, min_coins=8, flips=True):
    kind, a, b = RULES[rule]
    pos = {k: pos_for(px[k], kind, a, b) for k in px.columns}
    res, old = {}, c3.COST
    c3.COST = cost
    try:
        for lab, (s, e) in PERIODS.items():
            paths = c6.paths_for(px, pos, s, e)
            if len(paths) < min_coins:
                res[lab] = None; continue
            ret, dd = c3.portfolio(paths)
            hret, hdd = c3.hold_portfolio(paths)
            g = c3.growth(paths)
            trades = int(np.sum([np.abs(np.diff(h)).sum() for r, h in paths.values()]))
            p = None
            if flips:
                sims = np.array([c3.growth(paths, rng.integers(1, 10_000, len(paths))) for _ in range(c3.N_FLIPS)])
                p = float(np.mean(sims >= g))
            res[lab] = dict(coins=len(paths), ret=ret, dd=dd, hold=hret, hold_dd=hdd, trades=trades, p=p)
    finally:
        c3.COST = old
    return res


def fmt(v):
    if not v:
        return "too few coins"
    return (f"{v['ret'] * 100:+.0f}% vs hold {v['hold'] * 100:+.0f}% (drop {v['dd'] * 100:.0f}% vs "
            f"{v['hold_dd'] * 100:.0f}%), {v['coins']} coins, {v['trades']} trades"
            + ("" if v["p"] is None else f", p={v['p']:.3f}"))


def judge(r, live):
    labs = [l for l in PERIODS if r.get(l) and live.get(l)]
    if len(labs) < 3:
        return False, "fewer than 3 periods with 8+ coins"
    beat = sum(r[l]["ret"] > live[l]["ret"] for l in labs)
    made = sum(r[l]["ret"] > 0 for l in labs)
    drops = all(r[l]["dd"] > r[l]["hold_dd"] for l in labs)
    timed = sum(r[l]["p"] is not None and r[l]["p"] < 0.05 for l in labs)
    ok = beat >= 3 and made >= 3 and drops and timed >= 3
    return ok, (f"beat the live 20/10 in {beat} of {len(labs)}, made money in {made} of {len(labs)}, smaller drops "
                f"than holding in {'all' if drops else 'NOT all'}, better-than-random timing in {timed} of {len(labs)}")


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(c3.SEED + 10)
    c3.TICKERS = list(c6.NEW)
    pxn = c3.load()
    out(f"# Crypto backtest c10: which rule keeps the most at real fees (0.8%)?"
        f"{' [SYNTHETIC TEST DATA]' if c3.SYNTHETIC else ''}")
    out(f"Judging set: {pxn.shape[1]} coins first used in c6, daily closes {pxn.index[0].date()} to "
        f"{pxn.index[-1].date()}. 0.8% per buy and per sell, trade at the next day's close, {c3.N_FLIPS} coin flips. "
        "PASS = beat the live 20/10 in 3+ of 4 periods, made money in 3+ of 4, smaller drop than holding in all, "
        "coin flip p < 0.05 in 3+ of 4 (all fixed before running).")
    out("")
    res = {r: evaluate(pxn, r, FEE, rng) for r in RULES}
    for r, v in res.items():
        out(f"**{r} at 0.8%:** " + " | ".join(f"{lab} {fmt(x)}" for lab, x in v.items()))
    out("")
    passed = []
    for r in RULES:
        if r == LIVE:
            continue
        ok, why = judge(res[r], res[LIVE])
        if ok:
            passed.append(r)
        out(f"**{r}: {'PASS' if ok else 'FAIL'}** ({why})")
    out("")
    mk = evaluate(pxn, LIVE, MAKER, rng, flips=False)
    out("**Live 20/10 with limit orders (0.4%), information only:** " +
        " | ".join(f"{lab} {fmt(x)}" for lab, x in mk.items()))
    try:
        c3.TICKERS = OLD
        pxo = c3.load()
        live3 = pxo[[k for k in ("BTC", "ETH", "SOL") if k in pxo.columns]]
        out("")
        out("**Reference only (prices already looked at): BTC/ETH/SOL, the live wallets' coins**")
        for r in RULES:
            v = evaluate(live3, r, FEE, rng, min_coins=2, flips=False)
            out(f"- {r} at 0.8%: " + " | ".join(f"{lab} {fmt(x)}" for lab, x in v.items()))
        v = evaluate(live3, LIVE, MAKER, rng, min_coins=2, flips=False)
        out(f"- {LIVE} at 0.4% (limit orders): " + " | ".join(f"{lab} {fmt(x)}" for lab, x in v.items()))
        out("")
        out("**Reference only: the original 62 coins at 0.8%**")
        for r in RULES:
            v = evaluate(pxo, r, FEE, rng, flips=False)
            out(f"- {r}: " + " | ".join(f"{lab} {fmt(x)}" for lab, x in v.items()))
    except Exception as e:
        out(f"Reference sets: could not load ({e.__class__.__name__})")
    out("")
    if passed:
        out(f"**RESULT: {', '.join(passed)} PASSED.** Candidate for a new paper wallet after the March 8, 2027 review "
            "(Wyatt decides; the live wallets don't change before then).")
    else:
        out("**RESULT: nothing beat the live 20/10 breakout at real fees.** Keep the live wallets as they are.")
    return lines


if __name__ == "__main__":
    try:
        lines = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Crypto backtest c10", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")
    if c3.WEBHOOK and not c3.SYNTHETIC:
        import requests
        text = "\n".join(lines) + "\nFull results: research/results/crypto_c10_results.md"
        for k in range(0, len(text), 1900):
            try:
                requests.post(c3.WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
                time.sleep(1)
            except requests.RequestException:
                pass
