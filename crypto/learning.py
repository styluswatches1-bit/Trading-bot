"""Learning helpers. The bot itself never changes its own rules. It only:
  1. records every coin the Rug Checker / News agent turned down (crypto/state/rejects.csv),
  2. every Friday afternoon, checks what happened AFTER each sell and each rejection and writes
     crypto/state/weekly_data.md for the Friday Claude review (crypto/REVIEW.md) to learn from
     (the review rebuilds it first with `python3 -m crypto.learning weekly`),
  3. sends the Friday review's report (crypto/outbox.md) to the crypto Discord once.
"""
import csv
import datetime as dt
import hashlib
import os
from zoneinfo import ZoneInfo

from crypto import config

STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")
REJECTS_CSV = os.path.join(STATE_DIR, "rejects.csv")
TRADES_CSV = os.path.join(STATE_DIR, "trades.csv")
WEEKLY_FILE = os.path.join(STATE_DIR, "weekly_data.md")
OUTBOX_FILE = os.path.join(os.path.dirname(STATE_DIR), "outbox.md")
REJECT_FIELDS = ["time", "symbol", "mint", "price", "liquidity", "stage", "reason"]
CENTRAL = ZoneInfo("America/Chicago")
WEEKLY_DAY = 4          # Friday
WEEKLY_HOUR = 15        # first bot run after 3 PM Central builds the report
DEAD_LIQUIDITY_USD = 1_000


def log_reject(now, symbol, mint, pair, stage, reason, path=None, keep=5000):
    path = path or REJECTS_CSV
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rows = read_csv(path)
    rows.append({"time": now.isoformat(), "symbol": symbol, "mint": mint, "price": pair.get("priceUsd", ""),
                 "liquidity": ((pair.get("liquidity") or {}).get("usd")) or "", "stage": stage, "reason": reason})
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=REJECT_FIELDS)
        w.writeheader()
        for r in rows[-keep:]:
            w.writerow({k: r.get(k, "") for k in REJECT_FIELDS})


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def send_outbox(clients, state, path=None):
    """Sends crypto/outbox.md (written by the Friday review) once: the bot remembers which version it
    already sent, so the file is never edited by the bot. Returns True if sent."""
    path = path or OUTBOX_FILE
    if not os.path.exists(path):
        return False
    with open(path) as f:
        text = f.read().strip()
    if not text:
        return False
    digest = hashlib.sha256(text.encode()).hexdigest()[:16]
    if state.get("outbox_sent") == digest:
        return False
    for i in range(0, len(text), 1900):
        clients.notify(text[i:i + 1900])
    state["outbox_sent"] = digest
    return True


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _change(then, now_price):
    then, now_price = _num(then), _num(now_price)
    if not then or now_price is None:
        return None
    return (now_price / then - 1) * 100


def _category(reason):
    first = reason.split(";")[0].strip()
    for cut in (" (", " $", ":"):
        if cut in first and not first.startswith("RugCheck danger") and not first.startswith("news"):
            first = first.split(cut)[0]
    return first[:60]


def weekly_due(state, now):
    local = now.astimezone(CENTRAL)
    return (local.weekday() == WEEKLY_DAY and local.hour >= WEEKLY_HOUR
            and state.get("last_weekly") != local.date().isoformat())


def build_weekly_data(clients, state, now, trades_path=None, rejects_path=None):
    """Markdown report of the last 7 days: trades, what each sold coin did afterward, and what
    each rejected coin did afterward (did the rejection save us, or miss a winner?)."""
    since = now - dt.timedelta(days=7)
    trades = [r for r in read_csv(trades_path or TRADES_CSV) if dt.datetime.fromisoformat(r["time"]) >= since]
    rejects = [r for r in read_csv(rejects_path or REJECTS_CSV) if dt.datetime.fromisoformat(r["time"]) >= since]
    first_reject = {}
    for r in rejects:
        first_reject.setdefault(r["mint"], r)
    sells = [t for t in trades if t["action"] == "SELL"]
    mints = list({t["mint"] for t in sells} | set(first_reject))
    from crypto import scout
    now_pairs = scout.best_pairs(clients.pairs_for_tokens(mints) or []) if mints else {}

    def now_info(mint):
        p = now_pairs.get(mint)
        if not p or (((p.get("liquidity") or {}).get("usd")) or 0) < DEAD_LIQUIDITY_USD:
            return None, "DEAD (no pool left / delisted)"
        return p.get("priceUsd"), None

    st = state["stats"]
    lines = [f"# Crypto weekly data, week ending {now.astimezone(CENTRAL).date()}",
             "", "Built automatically by the bot for the Friday review. Prices are USD from DexScreener.", "",
             "## Wallet",
             f"- Wallet now ${sum([state['cash']] + [p.get('last_value', p['cost_usd']) for p in state['positions'].values()]):.2f} "
             f"(started ${state['start_balance']:.2f}); cash ${state['cash']:.2f}",
             f"- All-time closed trades: {st['trades']}, wins {st['wins']}, result ${st['realized']:+.2f}",
             f"- Buying halted: {state.get('halted') or 'no'}",
             f"- Settings changed by past reviews (crypto/tuning.json): {config.TUNING_APPLIED or 'none'}", ""]

    lines += ["## Trades this week", ""]
    if not trades:
        lines.append("No trades this week.")
    for t in trades:
        if t["action"] == "BUY":
            lines.append(f"- {t['time'][:16]} BUY {t['symbol']} ${t['usd']} at {t['price']}. Why: {t['reason']}")
        else:
            price_now, dead = now_info(t["mint"])
            after = dead or (f"{_change(t['price'], price_now):+.0f}% since we sold"
                             if _change(t["price"], price_now) is not None else "unknown since sold")
            lines.append(f"- {t['time'][:16]} SELL {t['symbol']}: {t['pnl_pct']}% (${t['pnl_usd']}), best point "
                         f"{t.get('peak_pct') or '?'}%, reason: {t['reason']}. AFTER: {after}")
    lines.append("")

    lines += ["## Rejected coins: what happened after", "",
              f"{len(first_reject)} different coins were rejected ({len(rejects)} rejections).", ""]
    groups = {}
    for mint, r in first_reject.items():
        price_now, dead = now_info(mint)
        ch = _change(r["price"], price_now)
        g = groups.setdefault(_category(r["reason"]), {"n": 0, "dead": 0, "up50": 0, "down50": 0, "changes": [],
                                                      "examples": []})
        g["n"] += 1
        if dead:
            g["dead"] += 1
        elif ch is not None:
            g["changes"].append(ch)
            g["up50"] += ch >= 50
            g["down50"] += ch <= -50
        if len(g["examples"]) < 3:
            g["examples"].append(f"{r['symbol']} {'DEAD' if dead else (f'{ch:+.0f}%' if ch is not None else '?')}")
    if not groups:
        lines.append("No coins were rejected by the Rug Checker or News agent this week.")
    lines.append("| Reason | Coins | Died/rugged | Fell 50%+ | Rose 50%+ | Median change | Examples |")
    lines.append("|---|---|---|---|---|---|---|")
    for name, g in sorted(groups.items(), key=lambda kv: -kv[1]["n"]):
        ch = sorted(g["changes"])
        med = f"{ch[len(ch) // 2]:+.0f}%" if ch else "-"
        lines.append(f"| {name} | {g['n']} | {g['dead']} | {g['down50']} | {g['up50']} | {med} | "
                     f"{', '.join(g['examples'])} |")
    lines += ["", "## Open positions", ""]
    if not state["positions"]:
        lines.append("None.")
    for m, p in state["positions"].items():
        lines.append(f"- {p['symbol']}: cost ${p['cost_usd']:.2f}, now ${p.get('last_value', p['cost_usd']):.2f}, "
                     f"opened {p['opened_at'][:16]}")
    return "\n".join(lines) + "\n"


def maybe_weekly(clients, state, now, trades_path=None, rejects_path=None, out_path=None):
    if not weekly_due(state, now):
        return False
    rebuild_weekly(clients, state, now, trades_path, rejects_path, out_path)
    state["last_weekly"] = now.astimezone(CENTRAL).date().isoformat()
    return True


def rebuild_weekly(clients, state, now, trades_path=None, rejects_path=None, out_path=None):
    """(Re)write weekly_data.md now, whatever the day. Read-only for the bot's state: the Friday
    review runs it first so the file covers every trade up to the review."""
    text = build_weekly_data(clients, state, now, trades_path, rejects_path)
    with open(out_path or WEEKLY_FILE, "w") as f:
        f.write(text)
    return out_path or WEEKLY_FILE


def main(argv=None):
    """python3 -m crypto.learning weekly  -> rebuild crypto/state/weekly_data.md (used by REVIEW.md)."""
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if argv != ["weekly"]:
        print("usage: python3 -m crypto.learning weekly")
        return 2
    from crypto import bot
    from crypto.clients import Clients
    path = rebuild_weekly(Clients(), bot.load_state(), dt.datetime.now(dt.timezone.utc))
    print(f"rebuilt {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
