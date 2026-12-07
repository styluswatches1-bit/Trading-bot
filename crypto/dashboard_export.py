"""Writes crypto/state/dashboard.json for the dashboard app, and keeps crypto/state/equity.csv
(the wallet's value after every run). Called at the end of every bot run. Only reads the bot's
own files: no network, no keys."""
import csv
import datetime as dt
import json
import os
import re

from crypto import config, learning, risk

STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
OUT_FILE = os.path.join(STATE_DIR, "dashboard.json")
EQUITY_CSV = os.path.join(STATE_DIR, "equity.csv")
RUN_LOG = os.path.join(STATE_DIR, "runs.log")
LABELS = {
    "STOP_LOSS_PCT": "Stop-loss (%)", "TRAIL_START_PCT": "Trailing stop starts at (+%)",
    "TRAIL_PCT": "Trailing stop distance (%)", "TAKE_PROFIT_PCT": "Take profit (+%)",
    "MAX_HOLD_HOURS": "Max hold (hours)", "LIQUIDITY_DROP_EXIT_PCT": "Sell if pool drops (%)",
    "MIN_VOLUME_H1_USD": "Min volume per hour ($)", "MIN_CHANGE_H1_PCT": "Min 1h rise (%)",
    "MAX_CHANGE_H1_PCT": "Max 1h rise (%)", "MAX_CHANGE_H24_PCT": "Max 24h rise (%)",
    "MIN_CHANGE_M5_PCT": "Min 5m change (%)", "MIN_BUY_SELL_RATIO": "Min buyers per seller",
    "MIN_LIQUIDITY_USD": "Min pool size ($)", "MIN_PAIR_AGE_HOURS": "Min coin age (hours)",
}
TARGET_DAYS, TARGET_TRADES = 28, 30


def record_equity(state, now, path=EQUITY_CSV, keep=4000):
    rows = learning.read_csv(path)
    if rows:
        try:
            last = dt.datetime.fromisoformat(rows[-1]["time"])
            if (now - last).total_seconds() < config.EQUITY_EVERY_MIN * 60 - 30:
                return
        except ValueError:
            pass
    rows.append({"time": now.isoformat(timespec="minutes"), "wallet": f"{risk.equity(state):.4f}",
                 "cash": f"{state['cash']:.4f}", "holding": str(len(state["positions"]))})
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["time", "wallet", "cash", "holding"])
        w.writeheader()
        w.writerows(rows[-keep:])


def _t(iso):
    """ISO time to the minute, keeping its UTC offset (so the dashboard shows the right local time)."""
    try:
        return dt.datetime.fromisoformat(iso).isoformat(timespec="minutes")
    except (TypeError, ValueError):
        return iso or ""


def _f(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


RUN_RE = re.compile(r"^(\S+) equity")


def funnel_and_skips(now, path=RUN_LOG):
    """Totals over the last 24 hours of runs, from runs.log."""
    since = now - dt.timedelta(hours=24)
    t = {"runs": 0, "scouted": 0, "signal": 0, "rejected": 0, "bought": 0}
    skips = {}
    if os.path.exists(path):
        with open(path) as f:
            lines = f.read().splitlines()
        for line in lines:
            m = RUN_RE.match(line)
            if not m:
                continue
            try:
                when = dt.datetime.fromisoformat(m.group(1))
            except ValueError:
                continue
            if when < since:
                continue
            t["runs"] += 1
            # Nonstop runs end with "| all scouts: ..." totals for every scout in the run; older lines
            # only have the first scout's counts. Extra coin lists add "(extra lists: ...)" (Dec 5+).
            part = line.split("| all scouts: ", 1)[1] if "| all scouts: " in line else line
            s = re.search(r"scouted (\d+) coins(?: \([^)]*\))?, (\d+) with a buy signal", part)
            if s:
                t["scouted"] += int(s.group(1))
                t["signal"] += int(s.group(2))
            t["rejected"] += line.count("| REJECT ")
            t["bought"] += line.count("| BUY ")
            k = re.search(r"\(skipped: ([^)]*)\)", part)
            if k:
                for part in k.group(1).split(", "):
                    name, _, n = part.rpartition(" x")
                    if name and n.isdigit():
                        skips[name] = skips.get(name, 0) + int(n)
    funnel = [
        {"step": 1, "stage": "Coin checks (Scout)", "coins": t["scouted"]},
        {"step": 2, "stage": "Had a buy signal", "coins": t["signal"]},
        {"step": 3, "stage": "Blocked by Rug Checker / News", "coins": t["rejected"]},
        {"step": 4, "stage": "Bought", "coins": t["bought"]},
    ]
    skip_rows = [{"reason": k, "count": v} for k, v in sorted(skips.items(), key=lambda kv: -kv[1])]
    return funnel, skip_rows, t["runs"]


def build(state, now, trades_path=None, rejects_path=None, equity_path=EQUITY_CSV, runlog_path=RUN_LOG):
    st = state["stats"]
    wallet = risk.equity(state)
    start = state["start_balance"]
    started = state.get("started") or now.date().isoformat()
    days = (now.astimezone(learning.CENTRAL).date() - dt.date.fromisoformat(started)).days + 1
    equity = [{"time": r["time"], "wallet": _f(r["wallet"]), "cash": _f(r["cash"]), "holding": int(r["holding"])}
              for r in learning.read_csv(equity_path)]
    positions = []
    for mint, p in state["positions"].items():
        value = p.get("last_value", p["cost_usd"])
        positions.append({"symbol": p["symbol"], "cost": round(p["cost_usd"], 4), "value": round(value, 4),
                          "pnl_pct": round((value / p["cost_usd"] - 1) * 100, 2),
                          "best_pct": round((p.get("peak_value", p["cost_usd"]) / p["cost_usd"] - 1) * 100, 2),
                          "opened": _t(p["opened_at"]), "url": p.get("url", "")})
    trades = []
    for r in learning.read_csv(trades_path or learning.TRADES_CSV)[-300:]:
        trades.append({"time": _t(r["time"]), "action": r["action"], "symbol": r["symbol"], "usd": _f(r["usd"]),
                       "pnl_usd": _f(r.get("pnl_usd")), "pnl_pct": _f(r.get("pnl_pct")),
                       "reason": r.get("reason", "")[:200], "url": r.get("url", "")})
    week_ago = now - dt.timedelta(days=7)
    rejects = []
    for r in learning.read_csv(rejects_path or learning.REJECTS_CSV):
        if dt.datetime.fromisoformat(r["time"]) >= week_ago:
            rejects.append({"time": _t(r["time"]), "symbol": r["symbol"], "stage": r["stage"],
                            "category": learning._category(r["reason"]), "reason": r["reason"][:200]})
    funnel, skips, runs_24h = funnel_and_skips(now, runlog_path)
    writeoffs = st.get("writeoffs", 0)
    checklist = [
        {"item": "Days in simulation", "current": min(days, TARGET_DAYS), "target": TARGET_DAYS,
         "progress": round(min(days / TARGET_DAYS, 1), 3), "status": "met" if days >= TARGET_DAYS else "not yet"},
        {"item": "Closed trades", "current": st["trades"], "target": TARGET_TRADES,
         "progress": round(min(st["trades"] / TARGET_TRADES, 1), 3),
         "status": "met" if st["trades"] >= TARGET_TRADES else "not yet"},
        {"item": "Write-offs (coins it couldn't sell)", "current": writeoffs, "target": 0,
         "progress": 1.0 if writeoffs == 0 else 0.0, "status": "on track" if writeoffs == 0 else "failed"},
        {"item": "Beat holding SOL", "current": None, "target": None, "progress": None,
         "status": "checked Fridays"},
    ]
    settings = [{"setting": k, "label": LABELS.get(k, k), "default": float(config.DEFAULTS[k]),
                 "current": float(getattr(config, k)), "changed": float(getattr(config, k)) != float(config.DEFAULTS[k])}
                for k in config.TUNABLE]
    summary = [{
        "updated_at": now.isoformat(timespec="minutes"), "mode": config.MODE, "wallet": round(wallet, 4),
        "cash": round(state["cash"], 4), "start": start, "change_pct": round((wallet / start - 1) * 100, 2),
        "realized": round(st["realized"], 4), "trades": st["trades"], "wins": st["wins"],
        "win_rate": round(st["wins"] / st["trades"] * 100, 1) if st["trades"] else None,
        "writeoffs": writeoffs, "open_count": len(state["positions"]), "max_open": config.MAX_OPEN_POSITIONS,
        "halted": state.get("halted") or "", "days": days, "runs_24h": runs_24h,
        "today_realized": round(state["daily"]["realized"], 4),
    }]
    return {"summary": summary, "equity": equity, "positions": positions, "trades": trades, "rejects": rejects,
            "funnel": funnel, "skips": skips, "checklist": checklist, "settings": settings}


def write(state, now, out=OUT_FILE, **kw):
    equity_path = kw.pop("equity_path", EQUITY_CSV)
    record_equity(state, now, equity_path)
    data = build(state, now, equity_path=equity_path, **kw)
    with open(out, "w") as f:
        json.dump(data, f, indent=1)
    return data
