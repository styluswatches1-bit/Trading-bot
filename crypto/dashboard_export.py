"""Writes crypto/state/dashboard.json for Wyatt's Crypto Bot Dashboard: the trend, breakout, hold and basket wallets.
Called at the end of every bot run. Only reads the wallets' own state files: no network, no keys. Values are at each
wallet's last daily close (the wallets only price coins once a day). PAPER ONLY.

Tables (each a list of rows):
  summary    one row: all wallets together, and when this file was written
  wallets    one row per wallet: value, change since start, coins held
  wallet     value history: one row per wallet per daily close
  positions  coins held now: wallet, coin, entry price, since
  trades     the wallets' buys and sells, newest first
"""
import datetime as dt
import json
import os

from crypto import trend

STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
OUT_FILE = os.path.join(STATE_DIR, "dashboard.json")
NOTES = {
    "trend": "Holds a coin while it closes above its 200-day average",
    "breakout": "Buys a 20-day high, sells a 10-day low",
    "hold": "Buys once, never sells: the yardstick",
    "basket": "Breakout rule on 20 big coins (research)",
}
MAX_TRADES = 300


def build(now, wallets=None):
    wallets = wallets or trend.WALLETS
    rows, history, positions, trades = [], [], [], []
    for key, w in wallets.items():
        start = trend.SLOT * len(w["coins"])
        started = os.path.exists(w["file"])
        s = trend.load(w["file"], w["coins"]) if started else trend.new_state(w["coins"])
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
            "started": started,
        })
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
    }
    return {"summary": [summary], "wallets": rows, "wallet": history, "positions": positions,
            "trades": trades[:MAX_TRADES]}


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
