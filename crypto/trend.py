"""Trend wallet and breakout wallet: two separate, small PAPER strategies inside the crypto bot.

Trend wallet (since 2026-12-04; the same 200-day rule the stock bot uses): once a day, after the daily close
(00:00 UTC), hold each of BTC, ETH and SOL while its daily close is above its 200-day average, otherwise cash.
Breakout wallet (since 2026-12-08, approved by Wyatt after backtests c3-c5): buy a coin when its daily close
beats its highest close of the 20 days before; sell when it closes below its lowest close of the 10 days before.
Each wallet has its own $10 slot per coin ($30 each), and 0.3% is charged on every buy and sell. Both fill at the
daily close they decide on. Backtests: crypto/BACKTEST.md (c2-c5). Prices: Kraken's free daily candles.
They run next to the memecoin rules so all three can be compared live. PAPER ONLY: nothing is ever traded.
"""
import json
import os

from crypto.clients import _get

COINS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD"}
SLOT = 10.0
COST = 0.003
SMA_DAYS = 200
BRK_HIGH, BRK_LOW = 20, 10                            # breakout: 20-day high to buy, 10-day low to sell
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "state", "trend_state.json")
BREAKOUT_FILE = os.path.join(HERE, "state", "breakout_state.json")
RULES = {"sma200": "Trend wallet", "breakout": "Breakout wallet"}


def new_state():
    return {"slots": {c: {"cash": SLOT, "qty": 0.0, "entry": None, "since": None} for c in COINS},
            "last_day": "", "log": [], "history": []}


def load(path=STATE_FILE):
    try:
        with open(path) as f:
            s = json.load(f)
    except (OSError, ValueError):
        return new_state()
    for c in COINS:
        s["slots"].setdefault(c, {"cash": SLOT, "qty": 0.0, "entry": None, "since": None})
    return s


def save(s, path=STATE_FILE):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(s, f, indent=1)
    os.replace(path + ".tmp", path)


def kraken_closes(pair, get=_get):
    """Completed daily closes, oldest first, as [(day 'YYYY-MM-DD', close)]. The last candle Kraken
    sends is today's unfinished one, so it is dropped. None if the answer is unusable."""
    import datetime as dt
    data = get("https://api.kraken.com/0/public/OHLC", {"pair": pair, "interval": 1440})
    if not isinstance(data, dict) or data.get("error"):
        return None
    rows = next((v for k, v in (data.get("result") or {}).items() if k != "last"), None)
    if not rows or len(rows) < 2:
        return None
    out = []
    for r in rows[:-1]:
        day = dt.datetime.fromtimestamp(int(r[0]), dt.timezone.utc).date().isoformat()
        out.append((day, float(r[4])))
    return out


def equity(s, prices):
    return sum(sl["cash"] + sl["qty"] * prices.get(c, sl["entry"] or 0) for c, sl in s["slots"].items())


def step(s, closes, notify, rule="sma200"):
    """One daily decision for one wallet. closes: {coin: [(day, close), ...]} of completed days.
    rule: "sma200" (trend wallet) or "breakout". Returns a summary line, or None if today's decision was
    already made or prices are missing."""
    label = RULES[rule]
    need = SMA_DAYS if rule == "sma200" else BRK_HIGH + 1
    days = [v[-1][0] for v in closes.values() if v]
    if len(days) != len(COINS) or len(set(days)) != 1:
        return None                                   # missing or mismatched data: decide next run
    day = days[0]
    if s["last_day"] == day:
        return None
    prices, notes = {}, []
    for c, series in closes.items():
        if len(series) < need:
            notes.append(f"{c} not enough history")
            continue
        close = series[-1][1]
        prices[c] = close
        sl = s["slots"][c]
        if rule == "sma200":
            sma = sum(x[1] for x in series[-SMA_DAYS:]) / SMA_DAYS
            buy, sell, level = close > sma, close <= sma, {"sma200": round(sma, 2)}
            why_buy = f"its close is above the 200-day average (${sma:,.2f})."
            why_sell = f"it closed below the 200-day average (${sma:,.2f}). Holding cash until it is back above."
        else:
            hi = max(x[1] for x in series[-BRK_HIGH - 1:-1])
            lo = min(x[1] for x in series[-BRK_LOW - 1:-1])
            buy, sell, level = close > hi, close < lo, {"high20": round(hi, 2), "low10": round(lo, 2)}
            why_buy = f"it closed above its highest close of the {BRK_HIGH} days before (${hi:,.2f})."
            why_sell = (f"it closed below its lowest close of the {BRK_LOW} days before (${lo:,.2f}). "
                        f"Holding cash until its next {BRK_HIGH}-day high.")
        if buy and sl["qty"] == 0 and sl["cash"] > 0:
            sl["qty"] = sl["cash"] * (1 - COST) / close
            sl["entry"], sl["since"], sl["cash"] = close, day, 0.0
            s["log"].insert(0, {"day": day, "coin": c, "side": "BUY", "price": close, **level})
            notify(f"📈 {label} (paper): bought {c} at ${close:,.2f}, {why_buy}")
            notes.append(f"bought {c}")
        elif sell and sl["qty"] > 0:
            out = sl["qty"] * close * (1 - COST)
            pnl = out - sl["qty"] * sl["entry"] / (1 - COST)
            s["log"].insert(0, {"day": day, "coin": c, "side": "SELL", "price": close, **level, "pnl": round(pnl, 4)})
            notify(f"📉 {label} (paper): sold {c} at ${close:,.2f} ({'+' if pnl >= 0 else '-'}${abs(pnl):.2f}); "
                   f"{why_sell}")
            sl["cash"], sl["qty"], sl["entry"], sl["since"] = out, 0.0, None, None
            notes.append(f"sold {c}")
    del s["log"][300:]
    s["last_day"] = day
    eq = equity(s, prices)
    s["history"].append({"day": day, "equity": round(eq, 4),
                         "held": [c for c, sl in s["slots"].items() if sl["qty"] > 0]})
    del s["history"][:-800]
    held = ", ".join(c for c, sl in s["slots"].items() if sl["qty"] > 0) or "all cash"
    return f"{label.lower()} {day}: ${eq:.2f} ({held})" + (f"; {', '.join(notes)}" if notes else "")


def daily(notify, get=_get, path=STATE_FILE, rule="sma200"):
    """One wallet; acts once per completed day. Never raises."""
    try:
        s = load(path)
        closes = {}
        for c, pair in COINS.items():
            series = kraken_closes(pair, get)
            if not series:
                return None
            closes[c] = series
        line = step(s, closes, notify, rule)
        if line:
            save(s, path)
        return line
    except Exception as e:                            # the trend wallet must never break the main bot
        return f"{RULES[rule].lower()} error: {type(e).__name__}"


def daily_all(notify, get=_get, paths=None):
    """Called by every crypto bot run: both wallets from one Kraken download; each acts once per completed
    day. A wallet with no saved state yet starts quietly at the latest completed day (no trade at an old
    close), so its first decision is at the next daily close. Never raises."""
    paths = paths or {"sma200": STATE_FILE, "breakout": BREAKOUT_FILE}
    try:
        closes = {}
        for c, pair in COINS.items():
            series = kraken_closes(pair, get)
            if not series:
                return None
            closes[c] = series
    except Exception as e:
        return f"trend wallets error: {type(e).__name__}"
    lines = []
    for rule, path in paths.items():
        try:
            if not os.path.exists(path):
                s = new_state()
                day = min(v[-1][0] for v in closes.values())
                s["last_day"] = day
                s["history"].append({"day": day, "equity": SLOT * len(COINS), "held": []})
                save(s, path)
                lines.append(f"{RULES[rule].lower()} started (first decision after the next daily close)")
                continue
            s = load(path)
            line = step(s, closes, notify, rule)
            if line:
                save(s, path)
                lines.append(line)
        except Exception as e:                        # a wallet must never break the main bot
            lines.append(f"{RULES[rule].lower()} error: {type(e).__name__}")
    return " | ".join(lines) or None
