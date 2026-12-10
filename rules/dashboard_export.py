"""Writes rules/state/dashboard.json for the Flow screen (docs/flow.html). REPORTING ONLY: it reads the bot's own files
(state.json, trades.csv, runs.log, approved.json) and changes no trade, no rule and no state. No network, no keys.
The rules-bot workflow runs it after each nightly run (python -m rules.dashboard_export); a failure never stops the bot.

Tables:
  summary    equity, start, P&L, peak, worst drop, paused?, last run, closed trades / wins / losses
  equity     [date, equity] for every run that reported it
  trades     every fill and every closed sleeve trade (newest first)
  holdings   what the bot holds now, plus orders waiting for the open
  watch      what the bot checks each night (core engine/safe asset, each approved sleeve) and what it said last
  last_run   the last run's messages, split into lines
  bench      [date, value] of the starting money held in plain SPY (the yardstick, added 2026-12-10)
  chart_read the last night's chart read (info only, added 2026-12-10): {day, rows} from state["chart_read"], one row
             per asset (trend daily/weekly, support, resistance, MACD 3/10/16, 50-day average, text), or None
  summary also carries spy_* fields (yardstick value, change, worst drop, bot minus SPY) and backtest
  (the locked backtest's yearly return and worst drop, bot vs SPY, from research/results/rules_<version>_results.md)
"""
import csv
import datetime as dt
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
STATE_DIR = ROOT / "state"
CHECKPOINTS = [("3-month", 91), ("6-month", 182), ("12-month", 365)]   # same as rules/bot.py (kept here: no network imports)


def _load(path, default):
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def parse_runs(text):
    """runs.log lines 'DATE STATUS | msg | msg' -> list of {date, status, msgs}."""
    out = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(" | ")]
        if not parts or not re.match(r"\d{4}-\d{2}-\d{2} ", parts[0] + " "):
            continue
        out.append({"date": parts[0][:10], "status": parts[0][11:].strip(), "msgs": [p for p in parts[1:] if p]})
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


def latest_review(state_dir):
    """Newest rules/state/review-YYYY-MM-DD.md, written by the Friday review: {date, text, suggestions} or None."""
    files = sorted(pathlib.Path(state_dir).glob("review-*.md"))
    if not files:
        return None
    body, sugg = parse_review(files[-1].read_text())
    return {"date": files[-1].stem[len("review-"):], "text": body[:4000], "suggestions": sugg[:6]}


def spy_bench(state, start):
    """[[date, value]] of `start` dollars held in SPY from the bot's start (state["bench"], saved by rules/bot.py)."""
    closes = (state.get("bench") or {}).get("closes") or {}
    if not closes or not start:
        return []
    days = sorted(closes)
    c0 = closes[days[0]]
    return [[d, round(start * closes[d] / c0, 2)] for d in days]


def worst_drop(series):
    peak, worst = None, 0.0
    for _, v in series:
        peak = v if peak is None else max(peak, v)
        worst = min(worst, v / peak - 1)
    return worst


def backtest_numbers(version, results_dir=ROOT.parent / "research" / "results"):
    """The locked backtest line: 'LOCKED: account +12.2%/yr, max drop -18.9% | SPY +12.3%/yr, max drop -19.8%'."""
    try:
        text = (pathlib.Path(results_dir) / f"rules_{version}_results.md").read_text()
    except (OSError, TypeError):
        return None
    hit = re.search(r"LOCKED: account ([+-]?[\d.]+)%/yr, max drop ([+-]?[\d.]+)% \| SPY ([+-]?[\d.]+)%/yr, max drop ([+-]?[\d.]+)%", text)
    if not hit:
        return None
    a, ad, sp, sd = map(float, hit.groups())
    return {"version": version, "bot_yearly": a, "bot_worst_drop": ad, "spy_yearly": sp, "spy_worst_drop": sd}


def build(state_dir=STATE_DIR, approved_path=ROOT / "approved.json", pause_path=ROOT / "PAUSE", now=None,
          results_dir=ROOT.parent / "research" / "results"):
    state_dir = pathlib.Path(state_dir)
    state = _load(state_dir / "state.json", {})
    ap = _load(approved_path, {}) or {}
    runs_path = state_dir / "runs.log"
    runs = parse_runs(runs_path.read_text()) if runs_path.exists() else []
    eq = {}
    for r in runs:
        for m in r["msgs"]:
            hit = re.match(r"Equity \$([\d,]+(?:\.\d+)?)", m)
            if hit:
                eq[r["date"]] = float(hit.group(1).replace(",", ""))
    equity = sorted(eq.items())
    trades = []
    tpath = state_dir / "trades.csv"
    if tpath.exists():
        with tpath.open(newline="") as fh:
            for r in csv.DictReader(fh):
                row = dict(r)
                for k in ("qty", "price", "ret"):
                    try:
                        row[k] = float(row[k]) if row.get(k) not in (None, "") else None
                    except ValueError:
                        row[k] = None
                trades.append(row)
    trades.reverse()
    closed = [t for t in trades if t.get("ret") is not None]
    wins = sum(1 for t in closed if t["ret"] > 0)
    start = float(state.get("start_equity") or (equity[0][1] if equity else 0) or 0)
    last_eq = equity[-1][1] if equity else start
    last = runs[-1] if runs else {"date": state.get("last_run", ""), "status": state.get("last_status", ""), "msgs": []}
    holdings = []
    core = state.get("core") or {}
    if core.get("symbol") and core.get("qty"):
        holdings.append({"symbol": core["symbol"], "qty": core["qty"], "role": "core", "since": "", "entry": None})
    for sid, rec in (state.get("sleeves") or {}).items():
        holdings.append({"symbol": rec.get("symbol"), "qty": rec.get("qty"), "role": f"sleeve {sid}",
                         "since": rec.get("entry_date", ""), "entry": rec.get("entry_px")})
    for p in state.get("pending") or []:
        holdings.append({"symbol": p.get("symbol"), "qty": p.get("qty"), "role": f"{p.get('role')} {p.get('side')} (waiting for the open)",
                         "since": p.get("date", ""), "entry": None, "pending": True})
    said = last.get("msgs", [])
    watch = []
    c = ap.get("core") or {}
    if c:
        core_msg = next((m for m in said if m.startswith("Core:")), "")
        watch.append({"symbol": c.get("engine"), "role": "core engine", "rule": f"hold it while above its {c.get('n', 200)}-day average",
                      "said": core_msg})
        watch.append({"symbol": c.get("safe"), "role": "core safe asset", "rule": f"hold it while {c.get('engine')} is below its 200-day",
                      "said": core_msg})
    for s in ap.get("sleeves") or []:
        msg = next((m for m in said if m.startswith(f"Sleeve {s.get('id')}")), "")
        rule = {"dip": "buys a sharp dip in an uptrend", "cross": "buys when the 20-day crosses above the 50-day",
                "breakout": "buys a new 50-day high"}.get(s.get("kind"), s.get("kind", ""))
        watch.append({"symbol": s.get("ticker"), "role": f"sleeve {s.get('id')}", "rule": rule, "said": msg or "no signal tonight"})
    if ap:
        watch.append({"symbol": "SPY", "role": "market check", "rule": "half-size sleeve buys on volatile days", "said": ""})
    summary = {
        "updated_at": (now or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone.utc).isoformat(timespec="minutes"),
        "mode": "paper", "start": start, "equity": last_eq, "pnl": round(last_eq - start, 2) if start else 0.0,
        "change_pct": round((last_eq / start - 1) * 100, 2) if start else 0.0,
        "peak": state.get("peak"), "worst_drop": state.get("worst_drop", 0.0), "paused": pathlib.Path(pause_path).exists(),
        "last_run": last.get("date", ""), "last_status": last.get("status", ""),
        "closed": len(closed), "wins": wins, "losses": len(closed) - wins,
        "win_rate": round(100 * wins / len(closed), 1) if closed else None,
        "approved": bool(ap and not ap.get("synthetic") and ap.get("backtester_ok") and ap.get("core_ok")),
        "fingerprint": ap.get("fingerprint", ""),
    }
    bench = spy_bench(state, start)
    if bench:
        spy_eq = bench[-1][1]
        summary.update({"spy_equity": spy_eq, "spy_change_pct": round((spy_eq / start - 1) * 100, 2),
                        "vs_spy_pts": round(summary["change_pct"] - (spy_eq / start - 1) * 100, 2),
                        "spy_worst_drop": worst_drop(bench), "bench_since": bench[0][0]})
    cps, done = [], state.get("checkpoints") or {}
    sd = (state.get("bench") or {}).get("start_date")
    if sd:
        for name, days in CHECKPOINTS:
            cps.append({"name": name, "due": (dt.date.fromisoformat(sd) + dt.timedelta(days=days)).isoformat(),
                        "days": days, **({"result": done[name]} if name in done else {})})
    summary["checkpoints"] = cps
    summary["backtest"] = backtest_numbers(ap.get("version"), results_dir) if ap else None
    return {"summary": summary, "equity": [[d, v] for d, v in equity], "trades": trades[:300], "holdings": holdings,
            "watch": watch, "last_run": last, "bench": bench, "review": latest_review(state_dir),
            "chart_read": state.get("chart_read")}


def write(path=STATE_DIR / "dashboard.json", **kw):
    """Writes the file. Never raises: the dashboard must never break a bot run. Returns True if written."""
    try:
        data = build(**kw)
        path = pathlib.Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1))
        tmp.replace(path)
        return True
    except Exception:  # noqa: BLE001 - reporting must never break anything
        return False


if __name__ == "__main__":
    print("dashboard written" if write() else "dashboard NOT written (reporting only, bot unaffected)")
