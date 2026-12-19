"""Small PAPER wallets inside the crypto bot that decide once a day, after the 00:00 UTC daily close (Kraken prices).

Trend wallet (since 2026-12-04; the 200-day rule the stock bot uses): hold each of BTC, ETH and SOL while its daily
  close is above its 200-day average, otherwise cash.
Breakout wallet (since 2026-12-08, Wyatt approved after backtests c3-c6): buy a coin when its daily close beats its
  highest close of the 20 days before; sell when it closes below its lowest close of the 10 days before. BTC/ETH/SOL.
Hold wallet (since 2026-12-08): buys BTC, ETH and SOL once and never sells. It is the "just hold" yardstick every
  strategy is compared with; if nothing beats it, holding is the answer.
Breakout basket (since 2026-12-08, research only; one short Discord message per daily close it trades on): the breakout rule on 20 big coins. Three coins
  trade too rarely to tell within months whether the rule still works live; 20 coins give a surer answer sooner.
50-day wallet (added 2026-12-10, Wyatt: "add everything you see fit"; first decision at the 2026-12-11 00:00 UTC close):
  the rule from the Mind Math Money "AI trading with Claude + TradingView" course: hold a coin while its daily close is
  above its 50-day average, cash when it closes below. A side-by-side live test of the course's claim; backtests c2/c3
  ran it as T50 (crypto/BACKTEST.md). It changes nothing in the other wallets.
Each wallet has $10 per coin, 0.5% is charged on every buy and sell (limit orders, backtest c12; 0.8% for the
2026-12-10 close, when no wallet traded; 0.3% before), and fills are at the daily close decided on.
Backtests: crypto/BACKTEST.md (c2-c9). PAPER ONLY: nothing is ever traded.
"""
import csv
import datetime as dt
import json
import os
import time

from crypto.clients import _get

COINS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD"}
BASKET = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD", "ADA": "ADAUSD", "DOGE": "XDGUSD",
          "LINK": "LINKUSD", "AVAX": "AVAXUSD", "DOT": "DOTUSD", "LTC": "LTCUSD", "BCH": "BCHUSD", "XLM": "XLMUSD",
          "ATOM": "ATOMUSD", "UNI": "UNIUSD", "AAVE": "AAVEUSD", "NEAR": "NEARUSD", "TRX": "TRXUSD", "ETC": "ETCUSD",
          "FIL": "FILUSD", "ALGO": "ALGOUSD"}
SLOT = 10.0
COST = 0.005      # per buy and per sell, all-in (fee + price difference). Kraken Pro's starting tier (under $2.5K a
                  # month) charges 0.40% for a resting limit order (maker) and 0.80% for a market order (taker); the
                  # Kraken app's instant buy is 1%. Backtest c12 (2026-12-11): a limit order posted at the close
                  # filled ~97% of the time within 6 hours; counting the misses (market order after 6 hours, at a
                  # worse price) it cost 0.46-0.49% a trade on average, so 0.5% assumes a real-money version places
                  # limit orders. History: 0.3% until 2026-12-10 (too cheap for a small account), 0.8% for the
                  # 2026-12-10 close only (no wallet traded on it), 0.5% from the 2026-12-11 close. Each buy saves the
                  # fee it paid in slot["fee"], so positions are valued correctly when sold.
OLD_COST = 0.003  # what buys made before 2026-12-10 paid
FEE_CHANGE_DAY = "2026-12-10"   # buys on closes before this day paid OLD_COST, later ones COST (the 2026-12-10
                                # close's 0.8% never applied to a trade). Also used by crypto/dashboard_export.py
SMA_DAYS = 200
SMA50_DAYS = 50                                       # the AI trading course's average (50-day wallet)
BRK_HIGH, BRK_LOW = 20, 10                            # breakout: 20-day high to buy, 10-day low to sell
PAUSE = 1.0                                           # seconds between Kraken calls (Kraken: ~1 public call/second)
FETCH_BUDGET = 90                                     # seconds: never hold up the end of a bot run longer than this
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "state", "trend_state.json")
BREAKOUT_FILE = os.path.join(HERE, "state", "breakout_state.json")
HOLD_FILE = os.path.join(HERE, "state", "hold_state.json")
BASKET_FILE = os.path.join(HERE, "state", "basket_state.json")
SMA50_FILE = os.path.join(HERE, "state", "sma50_state.json")
RULES = {"sma200": "Trend wallet", "breakout": "Breakout wallet", "hold": "Hold wallet", "sma50": "50-day wallet"}
# loud: buys and sells go to the crypto Discord ("digest": one message per daily close for all of them). strict: wait until every coin has the same latest day.
WALLETS = {
    "trend": dict(label="Trend wallet", rule="sma200", coins=COINS, file=STATE_FILE, loud=True, strict=True),
    "breakout": dict(label="Breakout wallet", rule="breakout", coins=COINS, file=BREAKOUT_FILE, loud=True, strict=True),
    "sma50": dict(label="50-day wallet", rule="sma50", coins=COINS, file=SMA50_FILE, loud=True, strict=True),
    "hold": dict(label="Hold wallet", rule="hold", coins=COINS, file=HOLD_FILE, loud=True, strict=True),
    "basket": dict(label="Breakout basket", rule="breakout", coins=BASKET, file=BASKET_FILE, loud="digest",
                   strict=False, own_hold=True),   # own_hold: judged against holding its own coins (track_own_hold)
}
NEED = {"sma200": SMA_DAYS, "sma50": SMA50_DAYS, "breakout": BRK_HIGH + 1, "hold": 1}
WAITING = "waiting for Kraken prices"            # run-log note; crypto/bot.py alerts if it lasts
DD_STEP = 10                                          # % drop from a wallet's high per warning (reporting only)
JOURNAL_FIELDS = ["day", "wallet", "coin", "side", "price", "pnl", "why"]
OHLC = {}   # {Kraken pair: [(day, high, low, close)]} from this run's download, for the chart read (no extra calls)


def new_state(coins=COINS):
    return {"slots": {c: {"cash": SLOT, "qty": 0.0, "entry": None, "since": None} for c in coins},
            "last_day": "", "log": [], "history": []}


def load(path=STATE_FILE, coins=COINS):
    try:
        with open(path) as f:
            s = json.load(f)
    except (OSError, ValueError):
        return new_state(coins)
    for c in coins:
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
    try:                                              # highs and lows for the chart read (info only)
        OHLC[pair] = [(d, float(r[2]), float(r[3]), c) for (d, c), r in zip(out, rows[:-1])]
    except (TypeError, ValueError, IndexError):
        OHLC.pop(pair, None)
    return out


def fetch_closes(pairs, get=_get, sleep=time.sleep, clock=time.monotonic):
    """Completed daily closes for each coin ({coin: Kraken pair}), about one Kraken call per second. If the first
    coin (BTC) gets no answer, Kraken is down: nothing else is asked this run. Coins whose answer failed are asked
    once more; coins not reached within FETCH_BUDGET seconds are missing this run (a bot run has a 35-minute
    limit, and its state is only saved after this). Returns {coin: closes or None}."""
    out, start = {}, clock()
    for attempt in range(2):
        for i, (c, pair) in enumerate(pairs.items()):
            if out.get(c):
                continue
            if clock() - start > FETCH_BUDGET:
                return out
            if out:
                sleep(PAUSE if attempt == 0 else 3 * PAUSE)
            out[c] = kraken_closes(pair, get)
            if i == 0 and not out[c]:
                return out
    return out


def equity(s, prices):
    """Cash plus each holding at today's close. A held coin with no price today (the basket can skip one) is valued
    at its last known close (s["watch"]), else its buy price. Last known close since 2026-12-12 (quant review);
    before, always the buy price. Reporting only: it changes no trade."""
    last = s.get("watch") or {}
    return sum(sl["cash"] + sl["qty"] * (prices.get(c) or (last.get(c) or {}).get("close") or sl["entry"] or 0)
               for c, sl in s["slots"].items())


def step(s, closes, notify, rule="sma200", label=None, strict=True):
    """One daily decision for one wallet. closes: {coin: [(day, close), ...]} of completed days. rule: "sma200",
    "breakout" or "hold". strict: every coin must have the same latest day, else wait for the next run; not strict:
    coins without the latest day are skipped. Returns a summary line, or None if there is nothing to decide."""
    label = label or RULES[rule]
    vals = list(closes.values())
    days = [v[-1][0] for v in vals if v]
    if not days:
        return None
    if strict and (len(days) != len(vals) or len(set(days)) != 1):
        return None                                   # missing or mismatched data: decide next run
    day = max(days)
    if day <= s["last_day"]:                          # already decided (or Kraken sent an older day again)
        return None
    prices, notes = {}, []
    for c, series in closes.items():
        if not series or series[-1][0] != day:
            notes.append(f"{c} no price for {day}")
            continue
        if len(series) < NEED[rule]:
            notes.append(f"{c} not enough history")
            continue
        close = series[-1][1]
        prices[c] = close
        sl = s["slots"].setdefault(c, {"cash": SLOT, "qty": 0.0, "entry": None, "since": None})
        if rule in ("sma200", "sma50"):
            n = SMA_DAYS if rule == "sma200" else SMA50_DAYS
            sma = sum(x[1] for x in series[-n:]) / n
            buy, sell, level = close > sma, close <= sma, {rule: round(sma, 2)}
            why_buy = f"its close is above the {n}-day average (${sma:,.2f})." + (
                " That is the AI trading course's rule." if rule == "sma50" else "")
            why_sell = f"it closed below the {n}-day average (${sma:,.2f}). Holding cash until it is back above."
        elif rule == "breakout":
            hi = max(x[1] for x in series[-BRK_HIGH - 1:-1])
            lo = min(x[1] for x in series[-BRK_LOW - 1:-1])
            buy, sell, level = close > hi, close < lo, {"high20": round(hi, 2), "low10": round(lo, 2)}
            why_buy = f"it closed above its highest close of the {BRK_HIGH} days before (${hi:,.2f})."
            why_sell = (f"it closed below its lowest close of the {BRK_LOW} days before (${lo:,.2f}). "
                        f"Holding cash until its next {BRK_HIGH}-day high.")
        else:                                         # hold: buy once, never sell
            buy, sell, level = True, False, {}
            why_buy = "the just-hold yardstick: it buys once and never sells, so every strategy can be compared with it."
            why_sell = ""
        if level:                                     # how close each coin is to its rule (dashboard, summary)
            s.setdefault("watch", {})[c] = {"day": day, "close": close, **level}
        if buy and sl["qty"] == 0 and sl["cash"] > 0:
            sl["qty"] = sl["cash"] * (1 - COST) / close
            sl["entry"], sl["since"], sl["cash"], sl["fee"] = close, day, 0.0, COST
            s["log"].insert(0, {"day": day, "coin": c, "side": "BUY", "price": close, **level, "why": why_buy})
            notify(f"📈 {label} (paper): bought {c} at ${close:,.2f}, {why_buy}")
            notes.append(f"bought {c}")
        elif sell and sl["qty"] > 0:
            out = sl["qty"] * close * (1 - COST)
            pnl = out - sl["qty"] * sl["entry"] / (1 - sl.get("fee", OLD_COST))
            s["log"].insert(0, {"day": day, "coin": c, "side": "SELL", "price": close, **level, "pnl": round(pnl, 4),
                                "why": why_sell})
            notify(f"📉 {label} (paper): sold {c} at ${close:,.2f} ({'+' if pnl >= 0 else '-'}${abs(pnl):.2f}); "
                   f"{why_sell}")
            sl["cash"], sl["qty"], sl["entry"], sl["since"] = out, 0.0, None, None
            sl.pop("fee", None)
            notes.append(f"sold {c}")
    del s["log"][300:]
    s["last_day"] = day
    eq = equity(s, prices)
    held_list = [c for c, sl in s["slots"].items() if sl["qty"] > 0]
    s["history"].append({"day": day, "equity": round(eq, 4), "held": held_list})
    del s["history"][:-800]
    if len(s["slots"]) <= 5:
        held = ", ".join(held_list) or "all cash"
    else:
        held = f"{len(held_list)} of {len(s['slots'])} coins held"
    return f"{label.lower()} {day}: ${eq:.2f} ({held})" + (f"; {', '.join(notes)}" if notes else "")


def track_own_hold(s, closes):
    """REPORTING ONLY (added 2026-12-12 after the quant review, Wyatt OK): a wallet's own just-hold yardstick, used
    for the breakout basket, whose pass bar is "beat holding its own 20 coins" (crypto/BACKTEST.md). Before, the
    dashboard compared the basket with the 3-coin hold wallet. Holding means $SLOT in each of the wallet's coins,
    bought at its first decision close with one buy fee, the way the hold wallet holds BTC/ETH/SOL. Saves the buy
    prices as s["hold_ref"] and the yardstick's value at this close as history[-1]["hold_equity"]. A coin with no
    close on that first day counts as cash; a coin with no price today keeps its last one. Changes no trade and
    never raises. closes: {coin: [(day, close), ...] or None}, this run's download."""
    try:
        hist = s.get("history") or []
        if len(hist) < 2:                             # history[0] is the start record: no decision yet
            return
        ref = s.get("hold_ref")
        if not ref:
            day = hist[1]["day"]                      # the first decision close: when holding would have bought
            start = {}
            for c in s["slots"]:
                px = next((p for d, p in (closes.get(c) or []) if d == day), None)
                if px:
                    start[c] = px
            ref = s["hold_ref"] = {"day": day, "fee": OLD_COST if day < FEE_CHANGE_DAY else COST,
                                   "start": start, "last": dict(start)}
        today = hist[-1]["day"]
        for c in ref["start"]:
            series = closes.get(c) or []
            if series and series[-1][0] == today:
                ref["last"][c] = series[-1][1]
        eq = sum(SLOT * (1 - ref["fee"]) * ref["last"][c] / ref["start"][c] if c in ref["start"] else SLOT
                 for c in s["slots"])
        hist[-1]["hold_equity"] = round(eq, 4)
    except Exception:                                 # a yardstick must never break a wallet
        pass


def journal(s, label, path):
    """REPORTING ONLY (added 2026-12-18, Wyatt): append the trades a wallet made at its last close to a CSV trade log
    (crypto/state/trades.csv, next to the wallet's state file), one row per buy or sell with the reason. The wallet
    state keeps only its last 300 log entries; this file keeps every trade for the 2027 checks. Never raises."""
    try:
        done = [t for t in reversed(s["log"]) if t["day"] == s["last_day"]]
        if not done:
            return
        new = not os.path.exists(path)
        with open(path, "a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=JOURNAL_FIELDS)
            if new:
                w.writeheader()
            for t in done:
                w.writerow({"day": t["day"], "wallet": label, "coin": t["coin"], "side": t["side"],
                            "price": t["price"], "pnl": t.get("pnl", ""), "why": t.get("why", "")})
    except Exception:
        pass


def drawdown_alert(s, label, notify):
    """REPORTING ONLY (added 2026-12-18, Wyatt): one Discord warning each time a wallet's value falls another DD_STEP%
    below its highest daily value (10%, 20%, ...). It changes no trade and stops nothing: the rules keep running. The
    level already warned about is saved as s["dd_warned"] and resets when the wallet makes a new high. Never raises."""
    try:
        hist = s.get("history") or []
        if len(hist) < 2:
            return
        peak = max(h["equity"] for h in hist)
        now = hist[-1]["equity"]
        if peak <= 0 or now >= peak:
            s["dd_warned"] = 0
            return
        drop = (1 - now / peak) * 100
        level = int(drop // DD_STEP) * DD_STEP
        if level >= DD_STEP and level > s.get("dd_warned", 0):
            s["dd_warned"] = level
            notify(f"⚠️ {label} (paper) is down {drop:.0f}% from its high (${peak:.2f} → ${now:.2f}). Info only: "
                   f"nothing changes automatically and the rules keep running. Big drops are worth a look before "
                   f"any real money goes in.")
    except Exception:
        pass


def digest(s, label):
    """One short Discord message with everything a wallet bought and sold at its last close, or None."""
    done = [t for t in reversed(s["log"]) if t["day"] == s["last_day"]]   # log is newest first
    if not done:
        return None
    parts = []
    for side, word in (("BUY", "bought"), ("SELL", "sold")):
        items = []
        for t in done:
            if t["side"] != side:
                continue
            pnl = t.get("pnl")
            extra = f" ({'+' if pnl >= 0 else '-'}${abs(pnl):.2f})" if pnl is not None else ""
            price = f"{t['price']:,.2f}" if t["price"] >= 1 else f"{t['price']:.4g}"
            items.append(f"{t['coin']} at ${price}{extra}")
        if items:
            parts.append(f"{word} " + ", ".join(items))
    held = sum(1 for sl in s["slots"].values() if sl["qty"] > 0)
    return (f"🧺 {label} (paper, research): " + "; ".join(parts) + f". Now holding {held} of {len(s['slots'])} coins."
            f" (Breakout rule: buy a {BRK_HIGH}-day high, sell a {BRK_LOW}-day low.)")


def daily(notify, get=_get, path=STATE_FILE, rule="sma200"):
    """One wallet on BTC/ETH/SOL; acts once per completed day. Never raises."""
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


def daily_all(notify, get=_get, paths=None, wallets=None, today=None, sleep=None):
    """Called by every crypto bot run: all wallets from one Kraken download, only when a new daily close is ready.
    A wallet with no saved state yet starts quietly at the latest completed day (no trade at an old close), so its
    first decision is at the next daily close. A non-strict wallet (the basket) waits for the next run if more
    than a quarter of its coins have no prices. paths ({"sma200"|"breakout": file}) limits it to those wallets on
    BTC/ETH/SOL (tests). Real downloads are paced (fetch_closes); tests' fake ones are not. Never raises."""
    sleep = sleep or (time.sleep if get is _get else (lambda s: None))
    if wallets is None:
        if paths:
            wallets = {("trend" if r == "sma200" else r): dict(WALLETS["trend" if r == "sma200" else r], file=p)
                       for r, p in paths.items()}
        else:
            wallets = WALLETS
    today = today or dt.datetime.now(dt.timezone.utc).date()
    yday = (today - dt.timedelta(days=1)).isoformat()
    states = {}
    for k, w in wallets.items():
        if os.path.exists(w["file"]):
            states[k] = load(w["file"], w["coins"])
    if len(states) == len(wallets) and all(s["last_day"] >= yday for s in states.values()):
        return None                                   # every wallet already decided yesterday's close
    pairs = {}
    for w in wallets.values():
        pairs.update(w["coins"])
    try:
        closes = fetch_closes(pairs, get, sleep=sleep)
    except Exception as e:
        return " | ".join([f"trend wallets error: {type(e).__name__}"] + waiting(states, wallets, yday))
    lines = []
    for k, w in wallets.items():
        try:
            wc = {c: closes.get(c) for c in w["coins"]}
            avail = {c: v for c, v in wc.items() if v}
            if not avail or len(avail) < (len(wc) if w["strict"] else 0.75 * len(wc)):
                continue                                  # prices missing: try again next run
            if k not in states:
                s = new_state(w["coins"])
                day = max(v[-1][0] for v in avail.values())
                s["last_day"] = day
                s["history"].append({"day": day, "equity": SLOT * len(w["coins"]), "held": []})
                save(s, w["file"])
                states[k] = s
                lines.append(f"{w['label'].lower()} started (first decision after the next daily close)")
                continue
            s = states[k]
            quiet = w["loud"] == "digest"
            line = step(s, wc if w["strict"] else avail, (lambda m: None) if quiet else notify,
                        w["rule"], w["label"], w["strict"])
            if line:
                if w.get("own_hold"):
                    track_own_hold(s, wc)             # reporting only: the basket's own just-hold yardstick
                journal(s, w["label"], os.path.join(os.path.dirname(w["file"]), "trades.csv"))   # reporting only
                if w["rule"] != "hold":
                    drawdown_alert(s, w["label"], notify)     # reporting only: warns, changes no trade
                save(s, w["file"])
                lines.append(line)
                if quiet:
                    msg = digest(s, w["label"])
                    if msg:
                        notify(msg)
        except Exception as e:                        # a wallet must never break the main bot
            lines.append(f"{w['label'].lower()} error: {type(e).__name__}")
    return " | ".join(lines + waiting(states, wallets, yday)) or None


def waiting(states, wallets, yday):
    """The run-log note naming the wallets that still have no decision on yesterday's close (Kraken prices
    missing, late or mismatched), as a list of at most one line. Added 2026-12-11: before, a Kraken outage only
    showed as "no new daily close"; crypto/bot.py now alerts once a day when it lasts."""
    behind = [w["label"] for k, w in wallets.items() if states.get(k, {}).get("last_day", "") < yday]
    return [f"{WAITING} for the {yday} close: {', '.join(behind)}"] if behind else []
