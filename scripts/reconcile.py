#!/usr/bin/env python3
"""Compare what Alpaca actually holds with what memory/TRADE-LOG.md says. Run every routine.

  scripts/reconcile.py

Checks:
  1. Positions: Alpaca's shares per symbol == net shares from TRADE-LOG rows (BUY adds; SELL, CLOSE,
     TRIM and STOP-HIT subtract).
  2. Fills: Alpaca's bought / sold shares per symbol since Day 0 == logged bought / sold shares.
     (A trailing stop that fired on its own shows up here until someone logs a STOP-HIT row.)
  3. Stops: every position has open sell stop / trailing-stop orders covering all its shares, and
     the trail % matches the last stop logged for it.

First line of output is one line for the notification:
  "RECONCILE OK" or "RECONCILE MISMATCH: <issue>; <issue>; ..."
Exit code 0 = OK, 1 = mismatch, 2 = could not check.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(os.path.dirname(HERE), "memory", "TRADE-LOG.md")
SUBTRACT = ("SELL", "CLOSE", "TRIM", "STOP-HIT")


def api(*args):
    r = subprocess.run([os.path.join(HERE, "alpaca.sh"), *args], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise RuntimeError(f"alpaca.sh {' '.join(args)} gave no JSON: {(r.stdout + r.stderr)[:200]}")


def num(s):
    m = re.search(r"-?\d+(?:\.\d+)?", s.replace(",", ""))
    return float(m.group()) if m else 0.0


def read_log():
    text = open(LOG).read()
    day0 = re.search(r"Date:\s*(\d{4}-\d{2}-\d{2})", text)
    section = text.split("## Trades", 1)[-1].split("\n## ", 1)[0]
    bought, sold, last_stop = {}, {}, {}
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7 or cells[0] in ("Date", "") or set(cells[0]) <= set("-: "):
            continue
        action, sym, qty, stop = cells[1].upper(), cells[2].upper(), num(cells[4]), cells[6]
        if action.startswith("BUY"):
            bought[sym] = bought.get(sym, 0) + qty
        elif action.startswith(SUBTRACT):
            sold[sym] = sold.get(sym, 0) + qty
        if stop and stop not in ("-", "—") and not action.startswith("SKIP"):
            last_stop[sym] = stop
    return (day0.group(1) if day0 else None), bought, sold, last_stop


def fills_since(day0):
    out, token = [], ""
    while True:
        args = ["activities", token] if token else ["activities"]
        page = api(*args)
        if not isinstance(page, list) or not page:
            break
        out += page
        if len(page) < 100:
            break
        token = page[-1]["id"]
    return [f for f in out if not day0 or f["transaction_time"][:10] >= day0]


def main():
    issues = []
    try:
        day0, log_bought, log_sold, last_stop = read_log()
        positions = api("positions")
        orders = api("orders", "open")
        fills = fills_since(day0)
    except Exception as e:
        print(f"RECONCILE ERROR: could not check ({str(e)[:150]})")
        sys.exit(2)
    if not isinstance(positions, list) or not isinstance(orders, list):
        print(f"RECONCILE ERROR: unexpected broker reply: {str(positions)[:100]} {str(orders)[:100]}")
        sys.exit(2)

    held = {p["symbol"]: float(p["qty"]) for p in positions}
    a_bought, a_sold = {}, {}
    for f in fills:
        d = a_bought if f["side"] == "buy" else a_sold
        d[f["symbol"]] = d.get(f["symbol"], 0) + float(f["qty"])

    syms = set(held) | set(log_bought) | set(log_sold) | set(a_bought) | set(a_sold)
    for s in sorted(syms):
        log_net = log_bought.get(s, 0) - log_sold.get(s, 0)
        if abs(held.get(s, 0) - log_net) > 1e-6:
            issues.append(f"{s} Alpaca holds {held.get(s, 0):g} sh, log says {log_net:g}")
        if abs(a_bought.get(s, 0) - log_bought.get(s, 0)) > 1e-6:
            issues.append(f"{s} bought: Alpaca {a_bought.get(s, 0):g} vs log {log_bought.get(s, 0):g}")
        if abs(a_sold.get(s, 0) - log_sold.get(s, 0)) > 1e-6:
            issues.append(f"{s} sold: Alpaca {a_sold.get(s, 0):g} vs log {log_sold.get(s, 0):g}"
                          " (stop fired? log a STOP-HIT row)")

    for s, q in held.items():
        stops = [o for o in orders if o["symbol"] == s and o["side"] == "sell"
                 and o["type"] in ("stop", "stop_limit", "trailing_stop")]
        covered = sum(float(o["qty"]) for o in stops)
        if not stops:
            issues.append(f"{s} has NO stop order")
        elif covered + 1e-6 < q:
            issues.append(f"{s} stop covers {covered:g} of {q:g} sh")
        logged = last_stop.get(s, "")
        trails = [float(o["trail_percent"]) for o in stops if o.get("trail_percent")]
        m = re.search(r"(\d+(?:\.\d+)?)\s*%", logged)
        if m and trails and abs(float(m.group(1)) - trails[0]) > 1e-6:
            issues.append(f"{s} stop: Alpaca trail {trails[0]:g}% vs log '{logged}'")

    print("RECONCILE OK" if not issues else "RECONCILE MISMATCH: " + "; ".join(issues))
    print(json.dumps({"positions": held,
                      "open_stop_orders": [{k: o.get(k) for k in ("symbol", "qty", "type", "trail_percent", "stop_price", "id")}
                                           for o in orders if o["side"] == "sell"],
                      "fills_since_day0": len(fills), "day0": day0}, indent=2))
    sys.exit(1 if issues else 0)


if __name__ == "__main__":
    main()
