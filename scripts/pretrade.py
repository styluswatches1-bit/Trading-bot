#!/usr/bin/env python3
"""Pre-trade check. A script decides, not an agent's judgment.

`scripts/alpaca.sh order` runs this automatically before sending ANY order. If it exits non-zero,
the order is NOT sent. You can also run it by hand as a dry run:

  scripts/pretrade.py '<OTO buy json>' --stop PRICE --vix N [--adv-cited]   # buy
     (buy json must carry "order_class":"oto" (or "bracket"), "time_in_force":"gtc" and
      "stop_loss":{"stop_price":"PRICE"}, the same PRICE as --stop)
  scripts/pretrade.py '<order json>'                                     # sell / stop order

BUY checks (all must pass):
  - market open; stock/ETF only; whole-share qty (no notional); universe = PASS
  - a stop is attached TO THE ORDER: OTO/bracket with stop_loss.stop_price (no limit_price), GTC so
    it can't expire, equal to --stop, 7-10% below the live price
  - risk at most 1% of equity (0.5% when half size applies) and cost at most 20% of equity
  - open positions after this buy <= 5 (pending buy orders count)
  - cash after buy >= 15% of equity; new trades this week < 3; PDT room if equity < $25k
  - market regime not RISK-OFF (VIX > 25 makes it one step worse); CAUTION = half size, max 1 buy/day
  - circuit breakers: day loss >= 2%, drawdown >= 5% from peak, 3 losses in a row = half size
SELL checks: market open; we hold the stock; qty <= shares held (never short);
  stop orders not within 3% of the price (stop_price <= 97% of price, trail_percent >= 3).

Exit code 0 = PASS (order may be sent), 1 = BLOCKED.
"""
import argparse, datetime as dt, json, os, re, subprocess, sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import indicators  # noqa: E402

ET = ZoneInfo("America/New_York")
MAX_POSITIONS = 5
MAX_RISK_PCT = 1.0
MAX_NEW_TRADES_WEEK = 3
MIN_CASH_PCT = 15.0
DAY_LOSS_BREAKER_PCT = -2.0
DRAWDOWN_BREAKER_PCT = -5.0
STOP_MIN_PCT, STOP_MAX_PCT = 7.0, 10.0
STOP_MIN_GAP_PCT = 3.0


def api(*args):
    r = subprocess.run([os.path.join(HERE, "alpaca.sh"), *args], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise RuntimeError(f"alpaca.sh {' '.join(args)} gave no JSON: {(r.stdout + r.stderr)[:200]}")


def all_fills():
    out, token = [], ""
    while True:
        page = api("activities", token) if token else api("activities")
        if not isinstance(page, list) or not page:
            return out
        out += page
        if len(page) < 100:
            return out
        token = page[-1]["id"]


def et_time(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(ET)


def closed_trade_results(fills):
    """Round trips per symbol (flat -> flat), oldest first: list of realized P&L."""
    held, cost, pnl, results = {}, {}, {}, []
    for f in sorted(fills, key=lambda x: x["transaction_time"]):
        s, q, p = f["symbol"], float(f["qty"]), float(f["price"])
        if f["side"] == "buy":
            held[s] = held.get(s, 0) + q
            cost[s] = cost.get(s, 0) + q * p
        else:
            avg = cost.get(s, 0) / held[s] if held.get(s) else p
            pnl[s] = pnl.get(s, 0) + (p - avg) * q
            held[s] = held.get(s, 0) - q
            cost[s] = avg * held[s]
            if held[s] <= 1e-9:
                results.append(pnl.pop(s, 0)); held[s] = 0; cost[s] = 0
    return results


def peak_equity(current):
    """Highest equity since the last DRAWDOWN-RESET: YYYY-MM-DD line in WEEKLY-REVIEW.md (if any)."""
    since = None
    try:
        resets = re.findall(r"DRAWDOWN-RESET:\s*(\d{4}-\d{2}-\d{2})",
                            open(os.path.join(ROOT, "memory", "WEEKLY-REVIEW.md")).read())
        if resets:
            since = max(resets)
    except OSError:
        pass
    h = api("history", "1A")
    peak = current
    for ts, eq in zip(h.get("timestamp") or [], h.get("equity") or []):
        if eq is None:
            continue
        if since and dt.datetime.fromtimestamp(ts, ET).date().isoformat() < since:
            continue
        peak = max(peak, eq)
    return peak, since


def live_price(sym):
    q = api("quote", sym).get("quote") or {}
    ap = float(q.get("ap") or 0)
    if ap > 0:
        return ap
    return float(indicators.bars(sym, 5)[-1]["c"])


def check(order, stop, vix, adv_cited):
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
    asset = api("asset", sym)
    add("stock or ETF (us_equity)", asset.get("class") == "us_equity", f"class={asset.get('class')}")
    u = indicators.universe(sym)
    uni_ok = u["verdict"] == "PASS" or (u["verdict"] == "UNVERIFIED" and adv_cited)
    add("universe check", uni_ok, f"{u['verdict']} {u['fails'] or u['notes'] or ''}".strip())

    acct = api("account")
    equity, last_eq = float(acct["equity"]), float(acct["last_equity"])
    cash = float(acct["cash"])

    # Stop attached to the order itself (Alpaca OTO/bracket stop_loss leg), equal to the approved --stop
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
    dist = (price - stop) / price * 100
    add("stop attached and 7-10% below price", STOP_MIN_PCT - 0.05 <= dist <= STOP_MAX_PCT + 0.05,
        f"stop={stop}, price={price}, distance={dist:.2f}%")

    # Regime (+ VIX) and breakers
    if vix is None:
        add("VIX given (--vix N)", False, "look up today's VIX and pass it")
        return results
    reg = indicators.regime()["regime"]
    if vix > 25:
        reg = {"RISK-ON": "CAUTION", "CAUTION": "RISK-OFF", "RISK-OFF": "RISK-OFF"}[reg]
    add("regime not RISK-OFF", reg != "RISK-OFF", f"regime={reg} (VIX {vix})")

    day_pct = (equity / last_eq - 1) * 100 if last_eq else 0
    add("circuit breaker: not down 2% today", day_pct > DAY_LOSS_BREAKER_PCT, f"today={day_pct:.2f}%")
    peak, since = peak_equity(equity)
    dd = (equity / peak - 1) * 100
    add("circuit breaker: not down 5% from peak", dd > DRAWDOWN_BREAKER_PCT,
        f"drawdown={dd:.2f}% from peak ${peak:,.2f}" + (f" (since reset {since})" if since else ""))

    fills = all_fills()
    results_hist = closed_trade_results(fills)
    streak = 0
    for r in reversed(results_hist):
        if r < 0:
            streak += 1
        else:
            break
    half = reg == "CAUTION" or streak >= 3
    why_half = ", ".join(x for x in (["CAUTION regime"] if reg == "CAUTION" else []) +
                         ([f"{streak} losses in a row"] if streak >= 3 else []))

    # New trades this week / today (filled buys + pending buy orders)
    now = dt.datetime.now(ET)
    monday = (now - dt.timedelta(days=now.weekday())).date()
    open_orders = api("orders", "open")
    open_orders = open_orders if isinstance(open_orders, list) else []
    week_ids = {f["order_id"] for f in fills if f["side"] == "buy" and et_time(f["transaction_time"]).date() >= monday}
    today_ids = {f["order_id"] for f in fills if f["side"] == "buy" and et_time(f["transaction_time"]).date() == now.date()}
    pending = {o["id"] for o in open_orders if o.get("side") == "buy"}
    add("new trades this week < 3", len(week_ids | pending) < MAX_NEW_TRADES_WEEK,
        f"{len(week_ids | pending)} this week (incl. pending)")
    if reg == "CAUTION":
        add("CAUTION: max 1 new trade today", len(today_ids | pending) < 1, f"{len(today_ids | pending)} today")

    # Positions <= 5 after this buy
    syms_after = set(held) | {o["symbol"] for o in open_orders if o.get("side") == "buy"} | {sym}
    add("open positions after buy <= 5", len(syms_after) <= MAX_POSITIONS,
        f"{len(syms_after)} after buy: {sorted(syms_after)}")

    # Size: 1% risk (half size when required), 20% cap
    sz = indicators.size(equity, price, stop)
    allowed = sz["qty"] // 2 if half else sz["qty"]
    risk = qty * (price - stop)
    max_risk_pct = MAX_RISK_PCT / 2 if half else MAX_RISK_PCT
    add(f"risk <= {max_risk_pct}% of equity" + (f" (half size: {why_half})" if half else ""),
        qty <= allowed and risk <= equity * max_risk_pct / 100 + 0.01,
        f"qty={qty}, allowed={allowed}, risk=${risk:,.2f} = {risk / equity * 100:.2f}% of equity")
    cost = qty * price
    add("cost <= 20% of equity", cost <= equity * 0.20, f"cost=${cost:,.2f} = {cost / equity * 100:.1f}%")
    add("cash after buy >= 15% of equity", cash - cost >= equity * MIN_CASH_PCT / 100,
        f"cash after=${cash - cost:,.2f} = {(cash - cost) / equity * 100:.1f}%")
    if equity < 25000:
        dtc = int(acct.get("daytrade_count") or 0)
        add("PDT room (equity < $25k)", dtc < 3, f"daytrade_count={dtc}")
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("order_json")
    ap.add_argument("--stop", type=float)
    ap.add_argument("--vix", type=float)
    ap.add_argument("--adv-cited", action="store_true",
                    help="universe was UNVERIFIED and a published avg volume clearing $20M is cited in the log")
    a = ap.parse_args()
    try:
        order = json.loads(a.order_json)
        res = check(order, a.stop, a.vix, a.adv_cited)
        ok = bool(res) and all(r["result"] == "PASS" for r in res)
    except (Exception, SystemExit) as e:  # any error = no trade
        res, ok = [{"check": "pre-trade script ran", "result": "FAIL", "detail": str(e)[:300]}], False
    print(json.dumps({"verdict": "PASS" if ok else "BLOCKED", "checks": res}, indent=2))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
