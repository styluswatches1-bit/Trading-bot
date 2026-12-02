#!/usr/bin/env python3
"""Real math so the agents don't have to guess numbers.

Usage:
  scripts/indicators.py SYM            # trend, moves, volume, ATR for one stock (needs 250 bars)
  scripts/indicators.py --regime       # market regime check using SPY
  scripts/indicators.py --size EQUITY ENTRY STOP   # position size from the 1%-risk rule

Agents must use these numbers, not their own estimates. If a number here disagrees with
what an agent "thinks", this script wins.
"""
import json, subprocess, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))


def bars(sym, n=250):
    out = subprocess.run([os.path.join(HERE, "alpaca.sh"), "bars", sym, str(n)],
                         capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    b = data.get("bars") or []
    if not b:
        sys.exit(f"No bars returned for {sym}: {out[:200]}")
    return b


def sma(vals, n):
    return sum(vals[-n:]) / n if len(vals) >= n else None


def analyze(b):
    c = [x["c"] for x in b]; h = [x["h"] for x in b]; l = [x["l"] for x in b]; v = [x["v"] for x in b]
    price = c[-1]
    trs = [max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1])) for i in range(1, len(c))]
    atr = sum(trs[-14:]) / 14 if len(trs) >= 14 else None
    pct = lambda a, b_: round((a / b_ - 1) * 100, 2) if b_ else None
    s20, s50, s200 = sma(c, 20), sma(c, 50), sma(c, 200)
    r = {
        "price": price,
        "sma20": round(s20, 2) if s20 else None,
        "sma50": round(s50, 2) if s50 else None,
        "sma200": round(s200, 2) if s200 else None,
        "above_sma20": bool(s20 and price > s20),
        "above_sma50": bool(s50 and price > s50),
        "above_sma200": bool(s200 and price > s200),
        "pct_above_sma20": pct(price, s20),
        "move_5d_pct": pct(price, c[-6]) if len(c) > 5 else None,
        "move_20d_pct": pct(price, c[-21]) if len(c) > 20 else None,
        "high_52w": max(h[-252:]),
        "pct_from_52w_high": pct(price, max(h[-252:])),
        "volume_vs_20d_avg": round(v[-1] / sma(v, 20), 2) if sma(v, 20) else None,
        "atr14": round(atr, 2) if atr else None,
        "atr14_pct": round(atr / price * 100, 2) if atr else None,
        "bars_used": len(c),
    }
    flags = []
    if r["move_5d_pct"] is not None and r["move_5d_pct"] > 8:
        flags.append("CHASING: up more than 8% in 5 days")
    if r["pct_above_sma20"] is not None and r["pct_above_sma20"] > 10:
        flags.append("EXTENDED: more than 10% above the 20-day average")
    if r["atr14_pct"] and r["atr14_pct"] * 2 > 10:
        flags.append("VOLATILE: normal 2-day swings could hit a 10% stop")
    r["flags"] = flags
    return r


def regime():
    r = analyze(bars("SPY", 250))
    risk_on = r["above_sma200"] and r["above_sma50"]
    caution = r["above_sma200"] and not r["above_sma50"]
    state = "RISK-ON" if risk_on else ("CAUTION" if caution else "RISK-OFF")
    rule = {"RISK-ON": "New buys allowed (normal size).",
            "CAUTION": "New buys allowed at HALF size, max 1 new trade today.",
            "RISK-OFF": "NO new buys. Manage existing positions only."}[state]
    return {"SPY": r, "regime": state, "rule": rule,
            "note": "Also check VIX by web search: if VIX > 25, treat RISK-ON as CAUTION and CAUTION as RISK-OFF."}


def size(equity, entry, stop):
    risk_per_share = entry - stop
    if risk_per_share <= 0:
        sys.exit("Stop must be below entry.")
    by_risk = int((equity * 0.01) // risk_per_share)   # lose at most 1% of equity if stopped out
    by_cap = int((equity * 0.20) // entry)              # never more than 20% of equity
    qty = max(0, min(by_risk, by_cap))
    return {"qty": qty, "cost": round(qty * entry, 2), "max_loss_at_stop": round(qty * risk_per_share, 2),
            "max_loss_pct_of_equity": round(qty * risk_per_share / equity * 100, 2),
            "limited_by": "1% risk rule" if by_risk <= by_cap else "20% position cap"}


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__); sys.exit(1)
    if a[0] == "--regime":
        print(json.dumps(regime(), indent=2))
    elif a[0] == "--size":
        print(json.dumps(size(float(a[1]), float(a[2]), float(a[3])), indent=2))
    else:
        print(json.dumps(analyze(bars(a[0].upper(), 250)), indent=2))
