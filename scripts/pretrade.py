#!/usr/bin/env python3
"""Pre-trade check. A script decides, not an agent's judgment.

`scripts/alpaca.sh order` runs this automatically before sending ANY order. If it exits non-zero,
the order is NOT sent. You can also run it by hand as a dry run:

  scripts/pretrade.py '<OTO buy json>' --stop PRICE [--adv-cited]          # buy
     (buy json must carry "order_class":"oto" (or "bracket"), "time_in_force":"gtc" and
      "stop_loss":{"stop_price":"PRICE"}, the same PRICE as --stop)
  scripts/pretrade.py '<order json>'                                     # sell / stop order

Paper-trial mode (owner decision 2026-12-03): the Leader decides how many trades, which stocks and
when. This script enforces ONLY the hard rules below; everything else is the Leader's judgment.

BUY checks (all must pass):
  - market open; stock/ETF only; whole-share qty (no notional); universe = PASS; no leverage (cost <= cash)
  - a stop is attached TO THE ORDER: OTO/bracket with stop_loss.stop_price (no limit_price), GTC so
    it can't expire, equal to --stop, at most 7% below the live price (tighter allowed, but never
    within 3% of the price)
  - max loss: (price - stop) x qty <= 2% of current equity
  - emergency brake: no buys if equity is below $90,000 now, or was at any daily close after the
    latest "BRAKE-RESET: YYYY-MM-DD" line in WEEKLY-REVIEW.md (latched until a weekly review resets it)
  - market filter ON: SPY's last completed close above its 200-day average (hard rule 6)
  - PDT room if equity < $25k
  (--vix is still accepted for older instructions, but it is ignored.)
SELL checks (always allowed apart from these): market open; we hold the stock; qty <= shares held
  (never short); stop orders not within 3% of the price (stop_price <= 97% of price, trail_percent >= 3).

Exit code 0 = PASS (order may be sent), 1 = BLOCKED.
"""
import argparse, datetime as dt, json, os, re, subprocess, sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import indicators  # noqa: E402

ET = ZoneInfo("America/New_York")
BRAKE_EQUITY = 90_000.0          # emergency brake: 10% under the $100,000 start
MAX_RISK_PCT = 2.0               # max loss per trade if the stop is hit, % of current equity
STOP_MAX_PCT = 7.0               # attached stop at most 7% below the price (backtested version D)
STOP_MIN_GAP_PCT = 3.0           # never a stop within 3% of the price
REVIEW_FILE = os.path.join(ROOT, "memory", "WEEKLY-REVIEW.md")


def api(*args):
    r = subprocess.run([os.path.join(HERE, "alpaca.sh"), *args], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise RuntimeError(f"alpaca.sh {' '.join(args)} gave no JSON: {(r.stdout + r.stderr)[:200]}")


def brake_status(current):
    """Emergency brake. Returns (on, detail). On if equity is under $90k now, or closed under $90k on
    any day AFTER the latest BRAKE-RESET date (all history if there is no reset)."""
    since = None
    try:
        with open(REVIEW_FILE) as f:
            resets = re.findall(r"BRAKE-RESET:\s*(\d{4}-\d{2}-\d{2})", f.read())
        if resets:
            since = max(resets)
    except OSError:
        pass
    h = api("history", "1A")
    low, low_day = current, "now"
    for ts, eq in zip(h.get("timestamp") or [], h.get("equity") or []):
        if eq is None or eq <= 0:
            continue
        day = dt.datetime.fromtimestamp(ts, ET).date().isoformat()
        if since and day <= since:
            continue
        if eq < low:
            low, low_day = eq, day
    on = low < BRAKE_EQUITY
    detail = (f"equity now ${current:,.2f}; lowest checked ${low:,.2f} ({low_day}); brake level "
              f"${BRAKE_EQUITY:,.0f}" + (f"; last BRAKE-RESET {since}" if since else "; no BRAKE-RESET yet"))
    return on, detail


def live_price(sym):
    q = api("quote", sym).get("quote") or {}
    ap = float(q.get("ap") or 0)
    if ap > 0:
        return ap
    return float(indicators.bars(sym, 5)[-1]["c"])


def check(order, stop, adv_cited):
    results = []

    def add(name, ok, detail):
        results.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": detail})

    sym = str(order.get("symbol", "")).upper()
    side = order.get("side")
    add("order has symbol and side buy/sell", bool(sym) and side in ("buy", "sell"), f"{sym} {side}")
    qty_s = str(order.get("qty", ""))
    qty_ok = qty_s.isdigit() and int(qty_s) > 0 and "notional" not in order
    add("whole-share qty (no notional)", qty_ok, f"qty={qty_s!r}")
    if not (sym and side in ("buy", "sell") and qty_ok):
        return results
    qty = int(qty_s)
    otype = order.get("type")
    add("order type allowed", otype in ("market", "limit", "stop", "stop_limit", "trailing_stop"), str(otype))

    clock = api("clock")
    add("market is open", clock.get("is_open") is True, f"is_open={clock.get('is_open')}")

    positions = api("positions")
    held = {p["symbol"]: float(p["qty"]) for p in positions} if isinstance(positions, list) else {}
    price = live_price(sym)

    if side == "sell":
        add("sell is a plain order (no order_class)", order.get("order_class") in (None, "simple"),
            f"order_class={order.get('order_class')}")
        have = held.get(sym, 0)
        add("we hold this stock (no short selling)", have > 0, f"held={have}")
        add("sell qty <= shares held", qty <= have, f"qty={qty}, held={have}")
        if otype in ("stop", "stop_limit"):
            sp = float(order.get("stop_price") or 0)
            add("stop not within 3% of price", 0 < sp <= price * (1 - STOP_MIN_GAP_PCT / 100),
                f"stop={sp}, price={price}, max allowed={price * 0.97:.2f}")
        if otype == "trailing_stop":
            tp = float(order.get("trail_percent") or 0)
            add("trail not within 3% of price", tp >= STOP_MIN_GAP_PCT, f"trail_percent={tp}")
        return results

    # ---------------- BUY ----------------
    # A buy-stop or trailing buy fills ABOVE the ask (and can rest and fill on a later day, after the
    # market filter or brake changed), so the stop and 2% checks below would use too low an entry.
    add("buy is a market or limit order (no buy-stop / trailing buy)", otype in ("market", "limit"), str(otype))
    try:
        lim = float(order.get("limit_price") or 0) if otype == "limit" else 0.0
    except (TypeError, ValueError):
        lim = 0.0
    entry = max(price, lim)               # worst-case fill price the risk is sized on
    asset = api("asset", sym)
    add("stock or ETF (us_equity)", asset.get("class") == "us_equity", f"class={asset.get('class')}")
    u = indicators.universe(sym)
    uni_ok = u["verdict"] == "PASS" or (u["verdict"] == "UNVERIFIED" and adv_cited)
    add("universe check", uni_ok, f"{u['verdict']} {u['fails'] or u['notes'] or ''}".strip())

    acct = api("account")
    equity, cash = float(acct["equity"]), float(acct["cash"])

    # Hard rule 4: emergency brake (sells and stop changes are never blocked by it)
    on, detail = brake_status(equity)
    add("emergency brake off (equity has not fallen below $90,000 since the last BRAKE-RESET)", not on, detail)

    # Hard rule 6: market filter (SPY's last completed close above its 200-day average)
    try:
        mf = indicators.market_filter()
        add("market filter ON (SPY's last close above its 200-day average)", mf["on"],
            f"SPY {mf['spy_close']} on {mf['close_date']} vs 200d {mf['spy_sma200']} ({mf['pct_vs_sma200']:+.2f}%)")
    except (Exception, SystemExit) as e:
        add("market filter ON (SPY's last close above its 200-day average)", False, f"could not check: {e}")

    # Hard rule 2: stop attached to the order itself, equal to the approved --stop, <= 7% below
    oc, sl = order.get("order_class"), order.get("stop_loss") or {}
    try:
        leg_stop = float(sl.get("stop_price"))
    except (TypeError, ValueError):
        leg_stop = None
    add("stop-loss attached to the buy (order_class oto/bracket + stop_loss.stop_price)",
        oc in ("oto", "bracket") and leg_stop is not None and "limit_price" not in sl,
        f"order_class={oc}, stop_loss={sl}")
    add("attached stop is GTC (time_in_force gtc, so it can't expire tonight)",
        order.get("time_in_force") == "gtc", f"time_in_force={order.get('time_in_force')}")
    if stop is None:
        add("approved stop given (--stop PRICE)", False, "no --stop given; every buy needs a planned stop")
        return results
    add("attached stop == approved --stop", leg_stop is not None and abs(leg_stop - stop) < 0.005,
        f"stop_loss.stop_price={leg_stop}, --stop={stop}")
    dist = (entry - stop) / entry * 100
    gap = (price - stop) / price * 100
    add("stop at most 7% below entry (and not within 3% of price)",
        dist <= STOP_MAX_PCT + 0.005 and gap >= STOP_MIN_GAP_PCT - 0.005,
        f"stop={stop}, entry={entry}, price={price}, below entry {dist:.2f}%, below price {gap:.2f}%")

    # Hard rule 3: max loss per trade <= 2% of current equity
    risk = qty * (entry - stop)
    add(f"max loss at stop <= {MAX_RISK_PCT:g}% of equity", risk <= equity * MAX_RISK_PCT / 100 + 0.01,
        f"({entry} - {stop}) x {qty} = ${risk:,.2f} = {risk / equity * 100:.2f}% of ${equity:,.2f}")

    # Scope rules kept from CLAUDE.md: no leverage
    cost = qty * entry
    add("no leverage: cost <= cash", cost <= cash + 0.01, f"cost=${cost:,.2f}, cash=${cash:,.2f}")
    if equity < 25000:
        dtc = int(acct.get("daytrade_count") or 0)
        add("PDT room (equity < $25k)", dtc < 3, f"daytrade_count={dtc}")
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("order_json")
    ap.add_argument("--stop", type=float)
    ap.add_argument("--vix", type=float, help="ignored (kept so older instructions still parse)")
    ap.add_argument("--adv-cited", action="store_true",
                    help="universe was UNVERIFIED and a published avg volume clearing $20M is cited in the log")
    a = ap.parse_args()
    try:
        order = json.loads(a.order_json)
        res = check(order, a.stop, a.adv_cited)
        ok = bool(res) and all(r["result"] == "PASS" for r in res)
    except (Exception, SystemExit) as e:  # any error = no trade
        res, ok = [{"check": "pre-trade script ran", "result": "FAIL", "detail": str(e)[:300]}], False
    print(json.dumps({"verdict": "PASS" if ok else "BLOCKED", "checks": res}, indent=2))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
