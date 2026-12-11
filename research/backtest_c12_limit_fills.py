# Crypto backtest c12 - would LIMIT ORDERS really save money, once some of them don't fill? (Dec 11, 2026)
# Runs on GitHub Actions (.github/workflows/crypto-backtest-c12.yml, "Run workflow"). Research only: it never trades
# and never changes a bot or a rule. Results: research/results/crypto_c12_results.md.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_c12_limit_fills.py
#
# WHY: c10 found the biggest lever for the crypto bot is the fee, not the rule: the live 20/10 breakout did better in
# every period with limit orders (0.4%) than market orders (0.8%). But c10 assumed EVERY limit order fills at the
# decision price. In real life a limit buy only fills if the price comes back down to it; when the price keeps
# running up, the order sits there, and you end up buying later at a WORSE price (and paying 0.8% anyway). This test
# measures that with hourly prices. It tests HOW the bot would place orders, not WHICH rule it uses, so it does not
# use up the coin data the way another rule test would (SCOREBOARD, Dec 10).
#
# THE RULE (unchanged, the live breakout wallet): daily closes at 00:00 UTC; buy when the close is above the
# 20-day high close, sell when it is below the 10-day low close. Decision price P0 = that daily close.
# ORDER STYLES compared on the same signals:
#   market        fill at P0, 0.8% fee (what the paper bot assumes now)
#   ideal limit   fill at P0, 0.4% fee (c10's information-only line)
#   real limit    post a limit at P0 right after the close. Filled at P0 with 0.4% only if, within the next W hours,
#                 an hourly bar trades through it by BUF (buy: low <= P0*(1-BUF); sell: high >= P0*(1+BUF)), so
#                 we don't count fills where the price only touched our level and others were ahead in line.
#                 Not filled after W hours -> cancel and send a market order at that hour's close, 0.8% fee.
#                 Main setting W=6 hours, BUF=0.05%. Neighbors: W=2, W=24, BUF=0%, BUF=0.2%.
# COINS: "live" = BTC/ETH/SOL (the live wallets); "basket" = the 20-coin breakout basket's coins that Coinbase lists.
# DATA: Coinbase Exchange hourly candles (Kraken's API only gives ~30 days of hourly bars). Kraken is what the bot
#   uses, so this is a stand-in; big coins trade at nearly the same prices on both.
# PERIODS: 2019-2020, 2021-2022, 2023-now (as c8). Each period starts in cash, equal money per coin.
# PASS (fixed before running), for BOTH coin groups:
#   (a) real limit (W=6, BUF=0.05%) costs less per trade on average than market (fee + price difference vs P0),
#   (b) real limit ends with more money than market in every period with 2+ coins,
#   (c) every neighbor setting also costs less per trade than market.
#   PASS means: limit orders are worth using if Wyatt ever trades real money, and the paper fee could be modelled
#   as limit orders. It changes nothing by itself; any bot change needs Wyatt's OK.

import os
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c12_results.md")
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
START = datetime(2018, 11, 1, tzinfo=timezone.utc)          # 2 months of warm-up before 2019 for the 20-day high
PERIODS = {"2019-2020": ("2019-01-01", "2020-12-31"), "2021-2022": ("2021-01-01", "2022-12-31"),
           "2023-now": ("2023-01-01", "2100-01-01")}
LIVE = ["BTC", "ETH", "SOL"]
BASKET = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LINK", "AVAX", "DOT", "LTC", "BCH", "XLM", "ATOM", "UNI",
          "AAVE", "NEAR", "TRX", "ETC", "FIL", "ALGO"]
TAKER, MAKER = 0.008, 0.004
N_HI, N_LO = 20, 10
MAIN = ("real limit", 6, 0.0005)
NEIGHBORS = [("W=2h", 2, 0.0005), ("W=24h", 24, 0.0005), ("BUF=0%", 6, 0.0), ("BUF=0.2%", 6, 0.002)]
HOUR = timedelta(hours=1)


# ---------------- data ----------------
def coinbase_1h(coin):
    """Hourly bars (index = bar OPEN time, UTC) with low/high/close, oldest first, or None if Coinbase lacks it."""
    import requests
    url = f"https://api.exchange.coinbase.com/products/{coin}-USD/candles"
    rows, end, empty = {}, datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0), 0
    while end > START and empty < 3:
        start = max(START, end - 300 * HOUR)
        data = None
        for attempt in range(5):
            try:
                r = requests.get(url, params={"granularity": 3600, "start": start.isoformat(), "end": end.isoformat()},
                                 headers={"User-Agent": "trading-bot-research"}, timeout=30)
                if r.status_code in (400, 404):
                    return frame(rows)
                if r.status_code == 429:
                    time.sleep(2 * (attempt + 1)); continue
                r.raise_for_status()
                data = r.json(); break
            except Exception:
                time.sleep(2 * (attempt + 1))
        if data:
            empty = 0
            for t, lo, hi, op, cl, vol in data:
                rows[int(t)] = (float(lo), float(hi), float(cl))
        else:
            empty += 1
        end = start
        time.sleep(0.3)
    return frame(rows)


def frame(rows):
    if not rows:
        return None
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["low", "high", "close"]).sort_index()
    df.index = pd.to_datetime(df.index, unit="s", utc=True)
    return df


def synthetic(coin):
    rng = np.random.default_rng(abs(hash(coin)) % 2**32)
    idx = pd.date_range(START, datetime(2026, 12, 1, tzinfo=timezone.utc), freq="h")
    drift = rng.normal(0, 0.0002) + 0.0004 * np.sin(np.arange(len(idx)) / 4000)
    cl = 100 * np.exp(np.cumsum(drift + rng.normal(0, 0.008, len(idx))))
    wig = np.abs(rng.normal(0, 0.004, len(idx)))
    return pd.DataFrame({"low": cl * (1 - wig), "high": cl * (1 + wig), "close": cl}, index=idx)


# ---------------- signals and fills ----------------
def daily_closes(h):
    """Close of each UTC day = close of its 23:00 bar (the price at 00:00 the next day); days without it are dropped."""
    last = h[h.index.hour == 23]["close"]
    last.index = last.index.normalize()
    return last


def breakout(c):
    hi, lo = c.rolling(N_HI).max().shift(1), c.rolling(N_LO).min().shift(1)
    held, out = 0, []
    for v, a, b in zip(c, hi, lo):
        if not np.isnan(a):
            if held == 0 and v > a:
                held = 1
            elif held == 1 and v < b:
                held = 0
        out.append(held)
    return pd.Series(out, index=c.index)


def fill(h, t0, side, p0, style):
    """(price, fee, filled_as_limit) for an order decided at p0 and posted at time t0."""
    if style == "market":
        return p0, TAKER, False
    if style == "ideal":
        return p0, MAKER, True
    _, w, buf = style
    win = h.loc[t0: t0 + (w - 1) * HOUR]
    if win.empty:
        return p0, TAKER, False
    if side == "buy":
        hit = (win["low"] <= p0 * (1 - buf)).to_numpy()
    else:
        hit = (win["high"] >= p0 * (1 + buf)).to_numpy()
    if hit.any():
        return p0, MAKER, True
    return float(win["close"].iloc[-1]), TAKER, False


def run_coin(h, c, sig, s, e, style):
    """One coin's wallet ($1, starts in cash) over a period. Returns daily equity and the trade costs."""
    days = c.loc[s:e].index
    cash, qty, eq, costs, limits = 1.0, 0.0, [], [], []
    prev = 0
    for d in days:
        want = int(sig.loc[d])
        if want != prev:
            p0, t0 = float(c.loc[d]), d + timedelta(days=1)          # decided at 00:00 next day, posted then
            side = "buy" if want else "sell"
            px, fee, lim = fill(h, t0, side, p0, style)
            if side == "buy":
                qty, cash = cash * (1 - fee) / px, 0.0
                costs.append(px / p0 - 1 + fee)
            else:
                cash, qty = qty * px * (1 - fee), 0.0
                costs.append(1 - px / p0 + fee)
            limits.append(lim)
            prev = want
        eq.append(cash + qty * float(c.loc[d]))
    return pd.Series(eq, index=days), costs, limits


def group(data, coins, style):
    """Equal money per coin. A coin joins a period only with 30+ days of prices before it."""
    res, allc, alll = {}, [], []
    for lab, (s, e) in PERIODS.items():
        eqs = []
        for k in coins:
            if k not in data:
                continue
            h, c, sig = data[k]
            if c.loc[:s].shape[0] < 30 or c.loc[s:e].empty:
                continue
            eq, cs, ls = run_coin(h, c, sig, s, e, style)
            eqs.append(eq); allc += cs; alll += ls
        if len(eqs) < 2:
            res[lab] = None; continue
        tot = pd.concat(eqs, axis=1).ffill().fillna(1.0).mean(axis=1)
        dd = float((tot / tot.cummax() - 1).min())
        res[lab] = dict(ret=float(tot.iloc[-1] - 1), dd=dd, coins=len(eqs))
    return res, (float(np.mean(allc)) if allc else np.nan), len(allc), (float(np.mean(alll)) if alll else np.nan)


def main():
    lines = []

    def out(s=""):
        lines.append(s); print(s, flush=True)

    out(f"# Crypto backtest c12: do limit orders really save money?{' [SYNTHETIC TEST DATA]' if SYNTHETIC else ''}")
    out(f"Run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Live 20/10 breakout, decided at the 00:00 UTC close. "
        "Market = 0.8% at the close price; ideal limit = 0.4% at the close price (c10's assumption); real limit = "
        "0.4% only if hourly prices trade through the order within W hours, else a market order after W hours. "
        "Coinbase hourly prices. Pass rules were fixed in the script before it ran.")
    out("")
    data, missing = {}, []
    for k in BASKET:
        h = synthetic(k) if SYNTHETIC else coinbase_1h(k)
        if h is None or len(h) < 24 * 60:
            missing.append(k); continue
        c = daily_closes(h)
        data[k] = (h, c, breakout(c))
        print(f"  {k}: {len(h)} hourly bars {h.index[0].date()}..{h.index[-1].date()}", flush=True)
    if missing:
        out(f"Not on Coinbase (skipped): {', '.join(missing)}")
    out("")

    styles = {"market": "market", "ideal limit": "ideal", MAIN[0]: MAIN}
    styles.update({n: (n, w, b) for n, w, b in NEIGHBORS})
    verdict = {}
    for gname, coins in (("live (BTC/ETH/SOL)", LIVE), ("basket", BASKET)):
        out(f"## {gname}")
        R = {}
        for name, st in styles.items():
            R[name] = group(data, coins, st)
            per, cost, n, lim = R[name]
            ptxt = " | ".join(f"{lab} " + (f"{v['ret'] * 100:+.0f}% (worst drop {v['dd'] * 100:.0f}%, {v['coins']} coins)"
                                          if v else "too few coins") for lab, v in per.items())
            out(f"- **{name}**: avg cost per trade {cost * 100:.2f}% over {n} trades"
                + (f", limit filled {lim * 100:.0f}%" if name not in ("market", "ideal limit") else "") + f" | {ptxt}")
        mk_per, mk_cost = R["market"][0], R["market"][1]
        rl_per, rl_cost = R[MAIN[0]][0], R[MAIN[0]][1]
        a = rl_cost < mk_cost
        labs = [l for l in PERIODS if mk_per.get(l) and rl_per.get(l)]
        b = len(labs) > 0 and all(rl_per[l]["ret"] > mk_per[l]["ret"] for l in labs)
        c = all(R[n][1] < mk_cost for n, _, _ in NEIGHBORS)
        verdict[gname] = a and b and c
        ideal_cost = R["ideal limit"][1]
        kept = (mk_cost - rl_cost) / (mk_cost - ideal_cost) if mk_cost > ideal_cost else np.nan
        out(f"- (a) cheaper per trade than market: {'PASS' if a else 'FAIL'} ({rl_cost * 100:.2f}% vs {mk_cost * 100:.2f}%) | "
            f"(b) more money than market in every period: {'PASS' if b else 'FAIL'} | "
            f"(c) all neighbors cheaper than market: {'PASS' if c else 'FAIL'}")
        out(f"- Share of c10's ideal saving that survives real fills: {kept * 100:.0f}%")
        out("")
    ok = all(verdict.values())
    out(f"**c12 VERDICT: {'PASS' if ok else 'FAIL'}** " + ("- limit orders keep a real saving after missed fills."
        if ok else "- limit orders don't reliably beat market orders once missed fills are counted."))
    out("Research only: no bot, rule or fee setting was changed. Any change needs Wyatt's OK.")
    os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
    with open(OUT_MD, "w") as f:
        f.write("\n\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
