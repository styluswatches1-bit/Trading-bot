"""Writes crypto/state/dashboard.json for Wyatt's Crypto Bot Dashboard: the trend, breakout, 50-day, hold and basket
wallets. Called at the end of every bot run. Only reads the bot's own state files: no network, no keys. Values are at
each wallet's last daily close (the wallets only price coins once a day). PAPER ONLY.

Tables (each a list of rows):
  summary    one row: all wallets together, and when this file was written
  wallets    one row per wallet: value, change since start, coins held, closed trades (win rate, average win and
             loss, expectancy = the average closed trade, in %), and points ahead of just holding over the same
             days (vs_hold_pts, from vs_hold_from; the basket against holding its own 20 coins)
  wallet     value history: one row per wallet per daily close
  positions  coins held now: wallet, coin, entry price, since
  trades     the wallets' buys and sells, newest first
  watch      how close each coin is to its wallet's buy or sell level, at the last daily close
  chart_read the last chart read for BTC/ETH/SOL (info only, added 2026-12-10; crypto/state/chart_read.json) or None
"""
import datetime as dt
import json
import os
import re

from crypto import trend

STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
OUT_FILE = os.path.join(STATE_DIR, "dashboard.json")
CHART_FILE = os.path.join(STATE_DIR, "chart_read.json")
NOTES = {
    "trend": "Holds a coin while it closes above its 200-day average",
    "breakout": "Buys a 20-day high, sells a 10-day low",
    "sma50": "Holds a coin while it closes above its 50-day average (the AI trading course's rule)",
    "hold": "Buys once, never sells: the yardstick",
    "basket": "Breakout rule on 20 big coins (research)",
}
MAX_TRADES = 300
FEE_CHANGE_DAY = trend.FEE_CHANGE_DAY   # trades decided on daily closes before this day paid trend.OLD_COST, later
                                # ones trend.COST (0.8% on the 2026-12-10 close, 0.5% after; no wallet traded on that
                                # close, so every trade from this day on is at trend.COST)


def closed_returns(log):
    """% return of each closed trade (sell vs the coin's buy before it, after the fee each side paid), oldest first.
    The log is newest first, as the wallets keep it."""
    fee = lambda day: trend.OLD_COST if day < FEE_CHANGE_DAY else trend.COST   # noqa: E731
    open_buy, out = {}, []
    for t in reversed(log):
        if t.get("side") == "BUY":
            open_buy[t["coin"]] = t
        elif t.get("side") == "SELL" and t["coin"] in open_buy:
            b = open_buy.pop(t["coin"])
            if b.get("price"):
                out.append((t["price"] / b["price"]) * (1 - fee(b["day"])) * (1 - fee(t["day"])) - 1)
    return out


def trade_stats(log):
    """Average win, average loss and expectancy (the average closed trade), in %, or None when there is none."""
    rets = closed_returns(log)
    wins, losses = [r for r in rets if r > 0], [r for r in rets if r <= 0]
    pct = lambda xs: round(100 * sum(xs) / len(xs), 2) if xs else None   # noqa: E731
    return {"avg_win_pct": pct(wins), "avg_loss_pct": pct(losses), "expectancy_pct": pct(rets)}


def chart_read(path=None):
    """The last chart read ({day, rows}) saved by crypto/bot.py, or None."""
    try:
        with open(path or CHART_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _value_on(history, day):
    """A wallet's value at the first daily close on or after day, or None."""
    for h in history:
        if h["day"] >= day:
            return h["equity"]
    return None


def _value_at(history, day):
    """A wallet's value at the last daily close on or before day, or None."""
    for h in reversed(history):
        if h["day"] <= day:
            return h["equity"]
    return None


def vs_hold(s, hold_state, own=False):
    """How far a wallet is ahead (+) or behind (-) just holding, in percentage points, over the SAME days, and the
    first of those days: (points, day), or (None, None) when there is nothing to compare yet.
    own (the basket): against holding its own coins (trend.track_own_hold), over its whole life. Others: against the
    hold wallet, from the later of the two first days to the earlier of the two last days.
    Since 2026-12-12 (quant review, Wyatt OK). Before, every wallet was compared with the hold wallet's change since
    the hold wallet started, so a wallet that started later (the 50-day wallet) was measured over different days,
    and the 20-coin basket was measured against 3 coins."""
    hist = s.get("history") or []
    if not hist:
        return None, None
    if own:
        yardstick, start = hist[-1].get("hold_equity"), hist[0]["equity"]
        if yardstick is None or not start:
            return None, None                         # tracked from the basket's first close after 2026-12-12
        return round((hist[-1]["equity"] - yardstick) / start * 100, 2), hist[0]["day"]
    hh = (hold_state or {}).get("history") or []
    if not hh:
        return None, None
    first, last = max(hist[0]["day"], hh[0]["day"]), min(hist[-1]["day"], hh[-1]["day"])
    if last < first:
        return None, None
    w0, w1, h0, h1 = _value_on(hist, first), _value_at(hist, last), _value_on(hh, first), _value_at(hh, last)
    if not (w0 and w1 and h0 and h1):
        return None, None
    return round((w1 / w0 - h1 / h0) * 100, 2), first


def watch_rows(label, s):
    """How far each coin is from its rule, at the last daily close. to_buy_pct: rise needed to buy (coins not held);
    to_sell_pct: fall that would sell (coins held). Breakout levels are the ones that day's decision used."""
    out = []
    for c, wt in (s.get("watch") or {}).items():
        sl = s["slots"].get(c)
        if not sl or not wt.get("close"):
            continue
        close, held = wt["close"], sl["qty"] > 0
        avg = wt.get("sma200", wt.get("sma50"))
        buy_at = avg if avg is not None else wt.get("high20")
        sell_at = avg if avg is not None else wt.get("low10")
        rule = "200-day average" if "sma200" in wt else "50-day average" if "sma50" in wt else "20-day high / 10-day low"
        out.append({"wallet": label, "coin": c, "day": wt["day"], "held": "yes" if held else "no", "close": close,
                    "rule": rule,
                    "buy_at": buy_at, "sell_at": sell_at,
                    "to_buy_pct": None if held or not buy_at else round((buy_at / close - 1) * 100, 2),
                    "to_sell_pct": None if not held or not sell_at else round((sell_at / close - 1) * 100, 2)})
    return out


def parse_review(text):
    """Splits a weekly review into (body, suggestions). Suggestions are the '- ' lines under a 'Suggestions' heading
    (e.g. '## Suggestions' or 'Suggestions:'); text after the colon on that heading line counts as one too."""
    lines, body, sugg, inside = (text or "").strip().splitlines(), [], [], False
    for line in lines:
        bare = line.strip().lstrip("#").strip()
        if re.match(r"(?i)suggestions\b", bare):
            inside = True
            rest = bare.split(":", 1)[1].strip() if ":" in bare else ""
            if rest:
                sugg.append(rest)
            continue
        if inside:
            if line.strip().startswith("#"):
                inside = False
            else:
                item = re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", line).strip()
                if item:
                    sugg.append(item)
                continue
        body.append(line)
    return "\n".join(body).strip(), sugg


def latest_review(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "outbox.md")):
    """This week's review (crypto/outbox.md, written by the Friday review): {date, text, suggestions} or None."""
    try:
        with open(path) as f:
            text = f.read().strip()
    except OSError:
        return None
    if not text:
        return None
    body, sugg = parse_review(text)
    hit = re.search(r"\d{4}-\d{2}-\d{2}", text.splitlines()[0])
    return {"date": hit.group(0) if hit else "", "text": body[:4000], "suggestions": sugg[:6]}


def build(now, wallets=None):
    wallets = wallets or trend.WALLETS
    rows, history, positions, trades, watch = [], [], [], [], []
    states = {}
    for key, w in wallets.items():
        started = os.path.exists(w["file"])
        states[key] = (trend.load(w["file"], w["coins"]) if started else trend.new_state(w["coins"]), started)
    hold = states.get("hold")
    hold_from = hold[0]["history"][0]["day"] if hold and hold[0]["history"] else None
    for key, w in wallets.items():
        start = trend.SLOT * len(w["coins"])
        s, started = states[key]
        last = s["history"][-1] if s["history"] else None
        value = last["equity"] if last else start
        held = [c for c, sl in s["slots"].items() if sl["qty"] > 0]
        sells = [t for t in s["log"] if t.get("side") == "SELL"]
        rows.append({
            "wallet": w["label"], "key": key, "rule": NOTES.get(key, ""),
            "value": round(value, 2), "start": round(start, 2),
            "change_pct": round((value / start - 1) * 100, 2),
            "held": len(held), "coins": len(s["slots"]),
            "held_list": ", ".join(held) if len(s["slots"]) <= 5 else f"{len(held)} of {len(s['slots'])}",
            "since": s["history"][0]["day"] if s["history"] else "",
            "last_close": s["last_day"] or "",
            "buys": sum(1 for t in s["log"] if t.get("side") == "BUY"),
            "sells": len(sells),
            "wins": sum(1 for t in sells if (t.get("pnl") or 0) > 0),
            "realized": round(sum(t.get("pnl") or 0 for t in sells), 2),
            "win_rate": round(100 * sum(1 for t in sells if (t.get("pnl") or 0) > 0) / len(sells), 1) if sells else None,
            **trade_stats(s["log"]),
            "vs_hold_pts": None,
            "vs_hold_from": "",                       # first day of that comparison (since 2026-12-12)
            "started": started,
        })
        if key != "hold":
            pts, first = vs_hold(s, hold[0] if hold else None, own=bool(w.get("own_hold")))
            rows[-1]["vs_hold_pts"], rows[-1]["vs_hold_from"] = pts, first or ""
        watch.extend(watch_rows(w["label"], s))
        for h in s["history"]:
            history.append({"day": h["day"], "wallet": w["label"], "value": round(h["equity"], 2),
                            "change_pct": round((h["equity"] / start - 1) * 100, 2)})
        for c, sl in s["slots"].items():
            if sl["qty"] > 0:
                positions.append({"wallet": w["label"], "coin": c, "entry": sl["entry"], "since": sl["since"] or "",
                                  "qty": sl["qty"]})
        for t in s["log"]:
            trades.append({"wallet": w["label"], "day": t["day"], "coin": t["coin"], "side": t["side"],
                           "price": t["price"], "pnl": t.get("pnl")})
    trades.sort(key=lambda t: t["day"], reverse=True)
    total = sum(r["value"] for r in rows)
    total_start = sum(r["start"] for r in rows)
    closes = [r["last_close"] for r in rows if r["last_close"]]
    summary = {
        "updated_at": now.astimezone(dt.timezone.utc).isoformat(timespec="minutes"),
        "mode": "paper",
        "total": round(total, 2), "start": round(total_start, 2),
        "change_pct": round((total / total_start - 1) * 100, 2) if total_start else 0.0,
        "wallets": len(rows), "held": sum(r["held"] for r in rows), "coins": sum(r["coins"] for r in rows),
        "trades": len(trades), "last_close": max(closes) if closes else "",
        "hold_from": hold_from or "",
    }
    watch.sort(key=lambda r: (r["to_buy_pct"] is None, r["to_buy_pct"] if r["to_buy_pct"] is not None else 0))
    return {"summary": [summary], "wallets": rows, "wallet": history, "positions": positions,
            "trades": trades[:MAX_TRADES], "watch": watch, "review": latest_review(), "chart_read": chart_read()}


def write(now=None, path=OUT_FILE, wallets=None):
    """Writes the file. Never raises: the dashboard must never break a bot run. Returns True if written."""
    try:
        data = build(now or dt.datetime.now(dt.timezone.utc), wallets)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w") as f:
            json.dump(data, f, indent=1)
        os.replace(path + ".tmp", path)
        return True
    except Exception:
        return False
