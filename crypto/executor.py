"""EXECUTOR + EXIT agent, paper (simulation) version.

Fills use REAL Jupiter quotes, so price impact and pool fees are real; a network/priority fee
estimate is subtracted on every swap. Selling values the position by quoting a sale of the whole
amount, so a coin you can't actually sell is worth nothing here too.
There is no live-trading code: this file cannot move real money."""
import csv
import datetime as dt
import os

from crypto import config

TRADES_CSV = os.path.join(os.path.dirname(__file__), "state", "trades.csv")
FIELDS = ["time", "action", "symbol", "mint", "usd", "price", "pnl_usd", "pnl_pct", "peak_pct", "reason", "url"]


def log_trade(row, path=None):
    path = path or TRADES_CSV
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})


def buy(clients, state, mint, pair, size_usd, quote, why, now, trades_path=None):
    if quote is None or abs(size_usd - config.MAX_TRADE_USD) > 0.005:
        quote = clients.quote(config.USDC_MINT, mint, int(size_usd * 10 ** config.USDC_DECIMALS))
    if not quote:
        return None
    sym = (pair.get("baseToken") or {}).get("symbol") or mint[:6]
    cost = round(size_usd + config.FEE_USD_PER_SWAP, 4)
    state["cash"] = round(state["cash"] - cost, 6)
    state["positions"][mint] = {
        "symbol": sym, "qty_raw": str(quote["outAmount"]), "cost_usd": cost,
        "opened_at": now.isoformat(), "peak_value": cost, "last_value": cost,
        "entry_liq": ((pair.get("liquidity") or {}).get("usd")) or 0,
        "url": pair.get("url", ""), "sell_fails": 0, "entry_price": pair.get("priceUsd", ""),
    }
    log_trade({"time": now.isoformat(), "action": "BUY", "symbol": sym, "mint": mint, "usd": f"{cost:.2f}",
               "price": pair.get("priceUsd", ""), "reason": why, "url": pair.get("url", "")}, trades_path)
    return state["positions"][mint]


def _implied_price(p, value_usd):
    """Sell price when no live pair price is at hand (watch loop): entry price scaled by the
    position's value change. Empty if the entry price is unknown or the value is zero."""
    try:
        entry = float(p.get("entry_price") or 0)
        bought = p["cost_usd"] - config.FEE_USD_PER_SWAP
        if entry > 0 and bought > 0 and value_usd > 0:
            return f"{entry * value_usd / bought:.10g}"
    except (TypeError, ValueError):
        pass
    return ""


def close(state, mint, value_usd, reason, now, trades_path=None, price=""):
    p = state["positions"].pop(mint)
    if not price:
        price = _implied_price(p, value_usd)
    proceeds = max(0.0, value_usd - config.FEE_USD_PER_SWAP) if value_usd > 0 else 0.0
    pnl = proceeds - p["cost_usd"]
    state["cash"] = round(state["cash"] + proceeds, 6)
    state["daily"]["realized"] = round(state["daily"]["realized"] + pnl, 6)
    st = state["stats"]
    st["trades"] += 1
    st["wins"] += 1 if pnl > 0 else 0
    st["realized"] = round(st["realized"] + pnl, 6)
    state["cooldown"][mint] = (now + dt.timedelta(hours=config.COOLDOWN_HOURS)).isoformat()
    pct = pnl / p["cost_usd"] * 100
    log_trade({"time": now.isoformat(), "action": "SELL", "symbol": p["symbol"], "mint": mint,
               "usd": f"{proceeds:.2f}", "price": price, "pnl_usd": f"{pnl:+.2f}", "pnl_pct": f"{pct:+.1f}",
               "peak_pct": f"{(max(p.get('peak_value', p['cost_usd']), value_usd) / p['cost_usd'] - 1) * 100:+.1f}",
               "reason": reason, "url": p.get("url", "")}, trades_path)
    return p, pnl, pct


def exit_reason(p, value, pair, report, now):
    """Why to sell this position now, or None to keep holding."""
    cost = p["cost_usd"]
    pct = (value - cost) / cost * 100
    peak = max(p.get("peak_value", cost), value)
    if report and report.get("rugged"):
        return "RugCheck now marks it rugged"
    if pair is not None:
        liq = ((pair.get("liquidity") or {}).get("usd")) or 0
        if p.get("entry_liq") and liq < p["entry_liq"] * (1 - config.LIQUIDITY_DROP_EXIT_PCT / 100):
            return f"pool money dropped {100 - liq / p['entry_liq'] * 100:.0f}% since buy (possible rug)"
    if pct <= -config.STOP_LOSS_PCT:
        return f"stop-loss ({pct:+.1f}%)"
    if pct >= config.TAKE_PROFIT_PCT:
        return f"take profit ({pct:+.1f}%)"
    if (peak - cost) / cost * 100 >= config.TRAIL_START_PCT and value <= peak * (1 - config.TRAIL_PCT / 100):
        return f"trailing stop (fell {100 - value / peak * 100:.0f}% from best, now {pct:+.1f}%)"
    held = (now - dt.datetime.fromisoformat(p["opened_at"])).total_seconds() / 3600
    if held >= config.MAX_HOLD_HOURS:
        return f"held {held:.0f}h (time limit, {pct:+.1f}%)"
    return None


def manage_exits(clients, state, pairs, now, notify, trades_path=None, quick=False, count_fails=True):
    """Checks every open coin; sells when an exit rule fires. In the watch loop between runs,
    quick=True skips the RugCheck call, and count_fails=False keeps a failed quote from counting
    toward a write-off (write-offs stay "3 full runs in a row")."""
    for mint in list(state["positions"]):
        p = state["positions"][mint]
        q = clients.quote(mint, config.USDC_MINT, int(p["qty_raw"]))
        if not q and not count_fails:
            continue
        if not q:
            p["sell_fails"] = p.get("sell_fails", 0) + 1
            p.setdefault("fail_since", now.isoformat())
            failing_min = (now - dt.datetime.fromisoformat(p["fail_since"])).total_seconds() / 60
            # Nonstop mode calls this every 2 minutes, so a count alone would write a coin off after a
            # ~5-minute quote outage. It must also have failed for SELL_FAIL_MIN_MINUTES straight.
            if p["sell_fails"] >= config.SELL_FAIL_WRITE_OFF and failing_min >= config.SELL_FAIL_MIN_MINUTES:
                _, pnl, _ = close(state, mint, 0.0, f"no sell route {p['sell_fails']} runs in a row: written off",
                                  now, trades_path)
                state["stats"]["writeoffs"] = state["stats"].get("writeoffs", 0) + 1
                notify(f"🚨 {p['symbol']}: can't sell it anymore (honeypot or rug). Counted as lost: ${pnl:+.2f}")
            continue
        p["sell_fails"] = 0
        p.pop("fail_since", None)
        value = int(q["outAmount"]) / 10 ** config.USDC_DECIMALS
        p["last_value"] = round(value, 6)
        report = None if quick else clients.rugcheck_report(mint)
        pair = pairs.get(mint)
        why = exit_reason(p, value, pair, report, now)
        p["peak_value"] = max(p.get("peak_value", p["cost_usd"]), value)
        if why:
            _, pnl, pct = close(state, mint, value, why, now, trades_path,
                                price=(pair or {}).get("priceUsd", ""))
            icon = "🟢" if pnl > 0 else "🔴"
            notify(f"{icon} SOLD {p['symbol']}: {why}. Result ${pnl:+.2f} ({pct:+.1f}%). "
                   f"Cash ${state['cash']:.2f} [paper]")
