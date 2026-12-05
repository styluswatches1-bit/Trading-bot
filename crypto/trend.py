"""Trend wallet: a second, separate PAPER strategy inside the crypto bot.

Rule (the same 200-day rule the stock bot uses): once a day, after the daily close (00:00 UTC), hold
each of BTC, ETH and SOL while its daily close is above its 200-day average, and sit in cash otherwise.
Each coin has its own $10 slot (a $30 wallet), and 0.3% is charged on every buy and sell.
Backtest: crypto/BACKTEST.md (c2): promising, not proven. It runs next to the memecoin rules so the
two can be compared live. Prices: Kraken's free daily candles. PAPER ONLY: nothing is ever traded.
"""
import json
import os

from crypto.clients import _get

COINS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD"}
SLOT = 10.0
COST = 0.003
SMA_DAYS = 200
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "state", "trend_state.json")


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


def step(s, closes, notify):
    """One daily decision. closes: {coin: [(day, close), ...]} of completed days. Returns a summary
    line, or None if today's decision was already made or prices are missing."""
    days = [v[-1][0] for v in closes.values() if v]
    if len(days) != len(COINS) or len(set(days)) != 1:
        return None                                   # missing or mismatched data: decide next run
    day = days[0]
    if s["last_day"] == day:
        return None
    prices, notes = {}, []
    for c, series in closes.items():
        if len(series) < SMA_DAYS:
            notes.append(f"{c} not enough history")
            continue
        close = series[-1][1]
        sma = sum(x[1] for x in series[-SMA_DAYS:]) / SMA_DAYS
        prices[c] = close
        sl = s["slots"][c]
        if close > sma and sl["qty"] == 0 and sl["cash"] > 0:
            sl["qty"] = sl["cash"] * (1 - COST) / close
            sl["entry"], sl["since"], sl["cash"] = close, day, 0.0
            s["log"].insert(0, {"day": day, "coin": c, "side": "BUY", "price": close, "sma200": round(sma, 2)})
            notify(f"📈 Trend wallet (paper): bought {c} at ${close:,.2f}, its close is above the 200-day "
                   f"average (${sma:,.2f}).")
            notes.append(f"bought {c}")
        elif close <= sma and sl["qty"] > 0:
            out = sl["qty"] * close * (1 - COST)
            pnl = out - sl["qty"] * sl["entry"] / (1 - COST)
            s["log"].insert(0, {"day": day, "coin": c, "side": "SELL", "price": close, "sma200": round(sma, 2),
                                "pnl": round(pnl, 4)})
            notify(f"📉 Trend wallet (paper): sold {c} at ${close:,.2f} ({'+' if pnl >= 0 else '-'}${abs(pnl):.2f}); "
                   f"it closed below the 200-day average (${sma:,.2f}). Holding cash until it is back above.")
            sl["cash"], sl["qty"], sl["entry"], sl["since"] = out, 0.0, None, None
            notes.append(f"sold {c}")
    del s["log"][300:]
    s["last_day"] = day
    eq = equity(s, prices)
    s["history"].append({"day": day, "equity": round(eq, 4),
                         "held": [c for c, sl in s["slots"].items() if sl["qty"] > 0]})
    del s["history"][:-800]
    held = ", ".join(c for c, sl in s["slots"].items() if sl["qty"] > 0) or "all cash"
    return f"trend wallet {day}: ${eq:.2f} ({held})" + (f"; {', '.join(notes)}" if notes else "")


def daily(notify, get=_get, path=STATE_FILE):
    """Called by every crypto bot run; acts once per completed day. Never raises."""
    try:
        s = load(path)
        closes = {}
        for c, pair in COINS.items():
            series = kraken_closes(pair, get)
            if not series:
                return None
            closes[c] = series
        line = step(s, closes, notify)
        if line:
            save(s, path)
        return line
    except Exception as e:                            # the trend wallet must never break the main bot
        return f"trend wallet error: {type(e).__name__}"
