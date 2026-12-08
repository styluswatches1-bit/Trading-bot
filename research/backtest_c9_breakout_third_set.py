# Crypto backtest c9 - does the 20-day breakout pass a THIRD time, on ~60 coins no test has used, and does sizing
# each trade by how wild the coin is make it better? Runs on GitHub Actions (.github/workflows/crypto-backtest-c9.yml).
# Results: research/results/crypto_c9_results.md and the crypto Discord.
#
# WHY: c4 (unseen years) and c6 (unseen coins) passed; c7 showed the effect is crypto-specific. A third independent
# coin set makes luck even less likely. The weak spot is big drops in bad years, often from the wildest coins.
# Sizing by volatility (smaller positions in coins that swing more) is the standard fix in trend-following.
# RULES (fixed before running; daily closes, decide at the close, trade at the next close, 0.3% per buy/sell):
#   BRK      buy above the highest close of the 20 days before, sell below the lowest close of the 10 days before;
#            full position (as c4-c6 and the paper wallet).
#   BRK-VOL  the same signals, but each trade's size is set when it is bought: target 60% yearly volatility divided
#            by the coin's volatility over the 30 days before (at most a full position). The rest stays in cash.
# Equal money per coin; a coin joins a period if it has 30+ days of prices before it.
# PERIODS: 2018-2019, 2020-2021, 2022-2023, 2024-now.
# PASS for BRK (same bar as c6): smaller worst drop than holding in every period, money made in 3+ of 4, coin flip
#   p < 0.05 in 3+ of 4.
# VOL SIZING HELPS if BRK-VOL has more profit per unit of worst drop (return / |worst drop|) than BRK in 3+ of 4
#   periods AND passes the same bar itself.

import os, time, importlib.util
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c3", os.path.join(HERE, "backtest_c3_trend_many_coins.py"))
c3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c3)
c3.MIN_HISTORY = 30
OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c9_results.md")
PERIODS = {"2018-2019": ("2018-01-01", "2019-12-31"), "2020-2021": ("2020-01-01", "2021-12-31"),
           "2022-2023": ("2022-01-01", "2023-12-31"), "2024-now": ("2024-01-01", "2100-01-01")}
TARGET_VOL = 0.60
# Coins in neither c3's nor c6's list (checked below, so an accidental repeat is dropped).
THIRD = ["DCR", "KMD", "ARDR", "STRAX", "HIVE", "MAID", "FIRO", "PIVX", "GRS", "NEXO", "HNT", "TFUEL", "IOST", "ELF",
         "REQ", "MTL", "RLC", "LPT", "NKN", "ARPA", "AKT", "SCRT", "AUDIO", "ALICE", "SLP", "YGG", "MOVR", "GLMR",
         "ASTR", "KDA", "POWR", "WAXP", "ONG", "VTHO", "FUN", "ANT", "MLN", "OXT", "TLM", "ETN", "NULS", "WAN",
         "JASMY", "CFX", "ACH", "CKB", "DUSK", "FLUX", "MAGIC", "PERP", "QKC", "RIF", "SSV", "TRB", "WOO", "XVS",
         "BNT", "LOOM", "STMX", "SUN", "BTS"]


def used_before():
    src = open(os.path.join(HERE, "backtest_c6_breakout_new_coins.py")).read()
    new6 = src[src.index("NEW = ["):src.index("]", src.index("NEW = ["))]
    import re
    return set(c3.TICKERS) | set(re.findall(r'"([A-Z0-9]+)"', new6))


def brk_pos(c, n_hi=20, n_lo=10):
    hi, lo = c.rolling(n_hi).max().shift(1), c.rolling(n_lo).min().shift(1)
    p, held = [], 0.0
    for v, h, l in zip(c, hi, lo):
        if np.isnan(v) or np.isnan(h):
            p.append(np.nan); continue
        if held == 0 and v > h:
            held = 1.0
        elif held == 1 and v < l:
            held = 0.0
        p.append(held)
    return pd.Series(p, index=c.index)


def vol_sized(c, pos):
    """Same signals; each trade's size fixed at entry = min(1, TARGET_VOL / 30-day volatility)."""
    vol = c.pct_change().rolling(30).std() * np.sqrt(365)
    out, size, prev = [], 0.0, 0.0
    for p, v in zip(pos, vol):
        if np.isnan(p):
            out.append(np.nan); continue
        if p == 1 and prev == 0:
            size = float(min(1.0, TARGET_VOL / v)) if v and not np.isnan(v) and v > 0 else 1.0
        out.append(size if p == 1 else 0.0)
        prev = p
    return pd.Series(out, index=c.index)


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
                        ratio=ret / abs(dd) if dd < 0 else np.inf)
    return res


def bar(res):
    ok = [v for v in res.values() if v]
    if len(ok) < 3:
        return False, "fewer than 3 periods with 8+ coins"
    drops = all(v["dd"] > v["hold_dd"] for v in ok)
    made, timed = sum(v["ret"] > 0 for v in ok), sum(v["p"] < 0.05 for v in ok)
    return (drops and made >= 3 and timed >= 3,
            f"smaller drops than holding in {'all' if drops else 'NOT all'} periods, made money in {made} of {len(ok)}, "
            f"better-than-random timing in {timed} of {len(ok)}")


def fmt(v):
    if not v:
        return "too few coins"
    return (f"{v['ret'] * 100:+.0f}% vs hold {v['hold'] * 100:+.0f}% (drop {v['dd'] * 100:.0f}% vs {v['hold_dd'] * 100:.0f}%), "
            f"return/drop {v['ratio']:.2f}, {v['n']} coins, p={v['p']:.3f}")


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(c3.SEED + 9)
    before = used_before()
    fresh = [k for k in THIRD if k not in before]
    c3.TICKERS = fresh
    px = c3.load()
    out(f"# Crypto backtest c9: the breakout on a third never-used coin set{' [SYNTHETIC TEST DATA]' if c3.SYNTHETIC else ''}")
    out(f"{px.shape[1]} coins loaded ({', '.join(px.columns)}); dropped as already used: "
        f"{', '.join(k for k in THIRD if k in before) or 'none'}. Daily closes {px.index[0].date()} to {px.index[-1].date()}.")
    out("PASS = smaller worst drop than holding in every period, money made in 3+ of 4, coin flip p < 0.05 in 3+ of 4. "
        "VOL SIZING HELPS = more return per unit of worst drop than BRK in 3+ of 4 periods and passes the same bar.")
    pos = {k: brk_pos(px[k]) for k in px.columns}
    plain = evaluate(px, pos, rng)
    vols = evaluate(px, {k: vol_sized(px[k], pos[k]) for k in px.columns}, rng)
    p_ok, p_why = bar(plain)
    v_ok, v_why = bar(vols)
    both = [l for l in PERIODS if plain.get(l) and vols.get(l)]
    better = sum(vols[l]["ratio"] > plain[l]["ratio"] for l in both)
    helps = better >= 3 and v_ok
    out("")
    out("**BRK:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in plain.items()))
    out(f"-> {'PASS' if p_ok else 'FAIL'} ({p_why})")
    out("**BRK-VOL:** " + " | ".join(f"{lab} {fmt(v)}" for lab, v in vols.items()))
    out(f"-> vol sizing {'HELPS' if helps else 'does not help'} (more return per unit of drop in {better} of {len(both)}; "
        f"own bar: {v_why})")
    out("")
    out(f"**RESULT: third coin set {'PASSED' if p_ok else 'FAILED'}; volatility sizing {'HELPS' if helps else 'does not help'}.**")
    return lines


if __name__ == "__main__":
    try:
        lines = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Crypto backtest c9", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(OUT_MD) or ".", exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")
    if c3.WEBHOOK and not c3.SYNTHETIC:
        import requests
        text = "\n".join(lines) + "\nFull results: research/results/crypto_c9_results.md"
        for k in range(0, len(text), 1900):
            try:
                requests.post(c3.WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
                time.sleep(1)
            except requests.RequestException:
                pass
