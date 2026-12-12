# Crypto forward check - did each live paper wallet's TIMING beat random timing on the days it has really run?
# Information only (added 2026-12-12 after the quant review, Wyatt OK): it never trades and never changes a bot.
# Runs on GitHub Actions (.github/workflows/crypto-forward-check.yml: Fridays before the weekly review, or "Run
# workflow"); Claude's own workspace can't reach Kraken. Results: research/results/crypto_forward_check.md.
# Offline self-test with fake prices on the real state files (writes nothing): python research/forward_check_crypto.py --fake
#
# WHY: the June 2027 bars (crypto/BACKTEST.md) ask whether a wallet made money or lost clearly less than holding.
#   A wallet that sits in cash through a falling market does that without showing anything about its rule. This adds
#   the backtests' luck check to the live results.
# HOW: what a wallet held after each daily close comes from its own history ("held"; a day it didn't decide keeps the
#   day before), and Kraken daily closes give each day's move. Coin flip, as in the backtests (c3): slide each coin's
#   held/cash pattern to a random start (same days in the market, same number of trades), 1,000 times. p = share of
#   flips whose average growth per coin, after the same 0.5% per trade, was at least as high as the wallet's.
#   Under 0.05: the timing did better than luck. With few trades it says little, so each line shows the
#   closed-trade floor from BACKTEST.md next to it. The hold wallet is the yardstick and has no timing to test.

import math
import os
import random
import sys
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from crypto import trend  # noqa: E402

FLIPS, SEED = 1000, 12
WALLET_KEYS = ("trend", "breakout", "sma50", "basket")
FLOORS = {"trend": 10, "breakout": 10, "sma50": 10, "basket": 30}   # closed trades before a verdict (BACKTEST.md)
OUT_MD = os.environ.get("FC_OUT", os.path.join(ROOT, "research", "results", "crypto_forward_check.md"))


def paths(state, closes):
    """{coin: (held, moves)} over a wallet's live days. moves[i] is a coin's change from one Kraken daily close to the
    next; held[i] is 1 if the wallet held the coin after the first of those two closes. Days run from the wallet's
    start record (history[0], always cash) to its last decision. closes: {coin: [(day, close), ...] or None}."""
    hist = state.get("history") or []
    if len(hist) < 2:
        return {}
    first, last = hist[0]["day"], hist[-1]["day"]
    held_on = {h["day"]: set(h.get("held") or []) for h in hist}
    out = {}
    for coin in state["slots"]:
        held, moves, now_held, prev = [], [], False, None
        for d, c in closes.get(coin) or []:
            if d < first or d > last or not c:
                continue
            if prev is not None:
                held.append(1 if now_held else 0)
                moves.append(c / prev - 1)
            if d in held_on:
                now_held = coin in held_on[d]
            prev = c
        if moves:
            out[coin] = (held, moves)
    return out


def growth(p, cost, shifts=None):
    """Average log growth per coin over the live days, after `cost` per trade (the backtests' measure, without
    turning it into a yearly rate: a few weeks scaled to a year would look huge). shifts: slide each coin's held
    pattern by that many days (the coin flip)."""
    g = []
    for j, (held, moves) in enumerate(p.values()):
        n = len(held)
        if shifts is not None and n > 1:
            k = shifts[j] % n
            held = held[-k:] + held[:-k] if k else held
        total, before = 0.0, held[0]
        for h, r in zip(held, moves):
            total += math.log(max(1 + h * r - abs(h - before) * cost, 1e-9))
            before = h
        g.append(total)
    return sum(g) / len(g)


def check(state, closes, cost=trend.COST, flips=FLIPS, seed=SEED):
    """The forward check for one wallet, or None before its first decision."""
    p = paths(state, closes)
    if not p:
        return None
    start = state["history"][0]["day"]
    log = [t for t in state.get("log") or [] if t.get("day", "") > start]
    res = dict(coins=len(p), days=max(len(h) for h, m in p.values()),
               buys=sum(1 for t in log if t.get("side") == "BUY"),
               closed=sum(1 for t in log if t.get("side") == "SELL"),
               g=growth(p, cost), hold_g=growth({k: ([1] * len(h), m) for k, (h, m) in p.items()}, 0.0),
               p=None, med=None)
    if not any(len(set(h)) > 1 for h, m in p.values()):
        return res                                    # never changed what it held: no timing to test yet
    rng = random.Random(seed)
    sims = sorted(growth(p, cost, [rng.randrange(1, 10_000) for _ in p]) for _ in range(flips))
    res["p"] = sum(1 for x in sims if x >= res["g"] - 1e-12) / flips
    res["med"] = sims[flips // 2]
    return res


def pct(g):
    return f"{(math.exp(g) - 1) * 100:+.1f}%"


def line(label, key, r):
    if r is None:
        return f"- **{label}**: no decision yet"
    floor = FLOORS.get(key, 10)
    out = (f"- **{label}** ({r['coins']} coins, {r['days']} days, {r['buys']} buys, {r['closed']} closed trades): "
           f"{pct(r['g'])} per coin vs holding the same coins {pct(r['hold_g'])}")
    if r["p"] is None:
        return out + "; it has never changed what it holds, so there is no timing to test yet"
    word = "timing BEAT random timing" if r["p"] < 0.05 else "timing not better than random"
    out += f"; random timing (median) {pct(r['med'])}, p={r['p']:.3f}: {word}"
    if r["closed"] < floor:
        out += f" (only {r['closed']} closed trades; under {floor} this says little)"
    return out


def fake_closes(pairs, end=None):
    """Offline self-test: made-up daily closes (seeded, with trends) for each coin, 2026-11-01 to yesterday."""
    end = end or datetime.now(timezone.utc).date() - timedelta(days=1)
    out = {}
    for i, coin in enumerate(sorted(pairs)):
        rng, px, d, drift = random.Random(100 + i), 100.0, date(2026, 11, 1), 0.0
        series = []
        while d <= end:
            if rng.random() < 0.05:
                drift = rng.choice((-0.01, 0.0, 0.01))
            px *= math.exp(drift + rng.gauss(0, 0.03))
            series.append((d.isoformat(), round(px, 6)))
            d += timedelta(days=1)
        out[coin] = series
    return out


def main(fake=False):
    wallets = {k: trend.WALLETS[k] for k in WALLET_KEYS}
    states = {k: trend.load(w["file"], w["coins"]) for k, w in wallets.items() if os.path.exists(w["file"])}
    pairs = {}
    for k in states:
        pairs.update(wallets[k]["coins"])
    closes = fake_closes(pairs) if fake else trend.fetch_closes(pairs)
    lines = [f"# Crypto forward check: did the live wallets' timing beat luck?{' [FAKE PRICES]' if fake else ''}",
             f"Run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC on Kraken daily closes. Information only (no bot, "
             "rule or setting changes). Each wallet since it started: growth per coin after 0.5% per trade vs "
             "holding the same coins, and the coin flip (its held/cash pattern slid to 1,000 random starts; "
             "p under 0.05 = better than luck). The June 2027 verdict stays the bar in crypto/BACKTEST.md; with "
             "too few closed trades it is \"not enough data\".", ""]
    if not closes or not any(closes.values()):
        lines.append("Kraken didn't answer this run: nothing checked. It runs again next Friday.")
    else:
        for k, w in wallets.items():
            if k not in states:
                lines.append(f"- **{w['label']}**: not started yet")
                continue
            lines.append(line(w["label"], k, check(states[k], {c: closes.get(c) for c in w["coins"]})))
        missing = sorted(c for c in pairs if not closes.get(c))
        if missing:
            lines.append(f"No Kraken prices this run for {', '.join(missing)} (left out).")
    text = "\n".join(lines) + "\n"
    if not fake:
        os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
        with open(OUT_MD, "w") as f:
            f.write(text)
    print(text)
    return text


if __name__ == "__main__":
    main(fake="--fake" in sys.argv[1:])
