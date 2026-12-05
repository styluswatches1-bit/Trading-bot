# Crypto backtest c2 - SLOW trend-following on the biggest coins (BTC, ETH, SOL), years of daily prices.
# Paste this whole file into ONE Google Colab cell and press Run. No keys needed. About 1-3 minutes.
# At the end, copy the RESULTS TO PASTE block and send it to Claude.
#
# Idea: hold a big coin only while it is trending up, sit in cash (USDC) otherwise. Few trades a month,
# so fees matter little. All three coins can be traded on Solana (SOL, and wrapped BTC/ETH).
# Decisions use the daily close (00:00 UTC) and trade at the next day's close. Costs 0.3% per buy/sell.
#
# Strategies (fixed in advance; no tuning after seeing results):
#   T50 / T100 / T200  hold the coin while its close is above its 50 / 100 / 200-day average
#   BRK                buy a new 20-day high, sell a new 10-day low (classic "turtle" breakout)
#   ROT                each week hold whichever of BTC/ETH/SOL rose most over 30 days, if it rose; else cash
# Periods: 2018-2021 (training), 2022-2023 (test), 2024-now (final exam). SOL starts in 2020.
# Coin flip: the SAME in/out pattern slid to a random start date (same time in the market, same
#   number of trades), 1,000 times. p = share of random versions that did at least as well.
# PASS (decided in advance), in BOTH the test and the final exam:
#   1. made money after costs, 2. beat 95% of the coin flips (p < 0.05), 3. its biggest drop was
#   smaller than simply holding the coin. Training years are shown but not required.

!pip -q install yfinance
import os, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")

COINS = {"BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD"}
START = "2017-01-01"
PERIODS = {"2018-2021 train": ("2018-01-01", "2021-12-31"), "2022-2023 test": ("2022-01-01", "2023-12-31"),
           "2024-now exam": ("2024-01-01", "2100-01-01")}
MUST_PASS = ("2022-2023 test", "2024-now exam")
COST = 0.003
N_FLIPS, SEED = 1000, 21
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
PLANT = bool(os.environ.get("BT_PLANT"))       # self-test only: fake prices that trend


def load():
    if SYNTHETIC:
        rng = np.random.default_rng(3)
        idx = pd.date_range(START, "2026-12-01", freq="D")
        out = {}
        for k in COINS:
            if PLANT:   # up and down trends of random length: trend-following should win here
                drift, sign = np.empty(len(idx)), 1.0
                i = 0
                while i < len(idx):
                    n = int(rng.exponential(90)) + 20
                    drift[i:i + n] = sign * 0.008
                    sign, i = -sign, i + n
                r = rng.normal(drift, 0.025)
            else:
                r = rng.normal(0.0005, 0.04, len(idx))
            out[k] = pd.Series(100 * np.exp(np.cumsum(r)), index=idx)
        px = pd.DataFrame(out)
        px.loc[:"2020-04-10", "SOL"] = np.nan
        return px
    import yfinance as yf
    raw = yf.download(list(COINS.values()), start=START, auto_adjust=True, progress=False)["Close"]
    return raw.rename(columns={v: k for k, v in COINS.items()})[list(COINS)]


def positions(px):
    """1 = hold, 0 = cash, decided at each day's close (traded the next day)."""
    pos = {}
    for k in COINS:
        c = px[k]
        for n in (50, 100, 200):
            pos[(f"T{n}", k)] = (c > c.rolling(n).mean()).astype(float).where(c.rolling(n).mean().notna())
        hi, lo = c.rolling(20).max().shift(1), c.rolling(10).min().shift(1)
        p, held = [], 0.0
        for v, h, l in zip(c, hi, lo):
            if np.isnan(v) or np.isnan(h):
                p.append(np.nan); continue
            if v > h: held = 1.0
            elif v < l: held = 0.0
            p.append(held)
        pos[("BRK", k)] = pd.Series(p, index=c.index)
    # rotation: weekly (Mondays), best 30-day riser among coins that exist, only if it rose
    mom = px / px.shift(30) - 1
    rot = pd.DataFrame(0.0, index=px.index, columns=list(COINS))
    pick = None
    for d in px.index:
        if d.weekday() == 0 or pick is None:
            m = mom.loc[d].dropna()
            pick = m.idxmax() if len(m) and m.max() > 0 else "cash"
        if pick != "cash":
            rot.loc[d, pick] = 1.0
    rot[mom.isna().all(axis=1)] = np.nan
    pos[("ROT", "BTC/ETH/SOL")] = rot
    return pos


def run(pos, px, s, e):
    """Daily returns of a position (Series for one coin, DataFrame for rotation) inside [s, e]."""
    ret = px.pct_change()
    if isinstance(pos, pd.DataFrame):
        held = pos.shift(1)
        r = (held * ret).sum(axis=1, min_count=1)
        turn = held.diff().abs().sum(axis=1)
    else:
        coin = pos.name
        held = pos.shift(1)
        r = held * ret[coin]
        turn = held.diff().abs()
    r = (r - turn.fillna(0) * COST).loc[s:e].dropna()
    trades = int((turn.loc[s:e] > 0).sum())
    return r, held.loc[s:e], trades


def stats(r):
    if len(r) < 60:
        return None
    eq = (1 + r).cumprod()
    return dict(ret=eq.iloc[-1] - 1, dd=(eq / eq.cummax() - 1).min(), days=len(r))


def coin_flip(pos, px, s, e, real_ret, rng):
    """Slide the same in/out pattern to random start points (wrapping around inside the period)."""
    ret = px.pct_change().loc[s:e]
    if isinstance(pos, pd.DataFrame):
        held = pos.shift(1).loc[s:e]
        ok = held.notna().all(axis=1) & ret.notna().all(axis=1) | (held.fillna(0).sum(axis=1) > 0)
        H, R = held.fillna(0).to_numpy(), ret.fillna(0).to_numpy()
        n = len(H)
        out = []
        for _ in range(N_FLIPS):
            k = rng.integers(1, n)
            h = np.roll(H, k, axis=0)
            turn = np.abs(np.diff(h, axis=0, prepend=h[:1])).sum(axis=1)
            out.append(np.prod(1 + (h * R).sum(axis=1) - turn * COST) - 1)
    else:
        h0 = pos.shift(1).loc[s:e]
        rr = ret[pos.name]
        m = h0.notna() & rr.notna()
        H, R = h0[m].to_numpy(), rr[m].to_numpy()
        n = len(H)
        out = []
        for _ in range(N_FLIPS):
            h = np.roll(H, rng.integers(1, n))
            turn = np.abs(np.diff(h, prepend=h[0]))
            out.append(np.prod(1 + h * R - turn * COST) - 1)
    out = np.array(out)
    return (out >= real_ret).mean(), float(np.median(out))


px = load()
print("prices:", {k: str(px[k].first_valid_index().date()) for k in COINS}, "to", px.index[-1].date())
POS = positions(px)
rng = np.random.default_rng(SEED)
rows = []
for (name, coin), pos in POS.items():
    if isinstance(pos, pd.Series):
        pos.name = coin
    row = {"name": name, "coin": coin, "periods": {}}
    for label, (s, e) in PERIODS.items():
        r, held, trades = run(pos, px, s, e)
        st = stats(r)
        if not st:
            row["periods"][label] = None
            continue
        if coin in COINS:
            hold = px[coin].loc[s:e].dropna()
        else:
            hold = px.loc[s:e].dropna().mean(axis=1)          # equal-weight yardstick for rotation
            hold = (1 + px.loc[s:e].pct_change().mean(axis=1).fillna(0)).cumprod()
        hold_ret = hold.iloc[-1] / hold.iloc[0] - 1
        hold_dd = (hold / hold.cummax() - 1).min()
        p, coin_med = coin_flip(pos, px, s, e, st["ret"], rng)
        in_mkt = float(np.nanmean(held.to_numpy() if not isinstance(held, pd.DataFrame) else held.sum(axis=1).to_numpy()))
        ok = st["ret"] > 0 and p < 0.05 and st["dd"] > hold_dd
        row["periods"][label] = dict(st, p=p, coin=coin_med, hold=hold_ret, hold_dd=hold_dd, trades=trades,
                                     in_mkt=in_mkt, ok=ok)
    row["pass"] = all(row["periods"].get(l) and row["periods"][l]["ok"] for l in MUST_PASS)
    rows.append(row)

print()
print("===== RESULTS TO PASTE (crypto c2 trend) =====")
print(f"Daily closes {px.index[0].date()} to {px.index[-1].date()}, costs {COST*100:.1f}%/side, {N_FLIPS} coin flips."
      + ("  [SYNTHETIC SELF-TEST DATA]" if SYNTHETIC else ""))
print("PASS = in 2022-2023 AND 2024-now: profit, beats coin flip (p<0.05), smaller worst drop than holding.")
for row in rows:
    print(f"\n{row['name']} {row['coin']}: {'PASS' if row['pass'] else 'fail'}")
    for label, v in row["periods"].items():
        if not v:
            print(f"  {label}: no data")
            continue
        print(f"  {label}: {v['ret']*100:+.0f}% (worst drop {v['dd']*100:.0f}%), {v['trades']} trades, "
              f"in market {v['in_mkt']*100:.0f}% | hold {v['hold']*100:+.0f}% (drop {v['hold_dd']*100:.0f}%) | "
              f"coin flip median {v['coin']*100:+.0f}%, p={v['p']:.3f} | {'ok' if v['ok'] else 'FAIL'}")
passed = [f"{r['name']} {r['coin']}" for r in rows if r["pass"]]
print("\nPASSED:", passed if passed else "NONE")
print("===== END =====")
