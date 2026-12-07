#!/usr/bin/env python3
"""Real math so the agents don't have to guess numbers.

Usage:
  scripts/indicators.py SYM            # trend, moves, volume, ATR for one stock (needs 250 bars)
  scripts/indicators.py --regime       # market regime (SPY trend) -- context for the Leader
  scripts/indicators.py --market-filter # HARD RULE 6: is SPY's last completed close above its 200-day avg?
  scripts/indicators.py --size EQUITY ENTRY STOP [RISK_PCT]
                                       # shares for a chosen % of equity at risk (default and HARD MAX 2%)
  scripts/indicators.py --universe SYM # universe check: US exchange (not OTC), price >= $5,
                                       # 20-day average daily dollar volume >= $20M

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
    if r["atr14_pct"] and r["atr14_pct"] * 2 > 7:
        flags.append("VOLATILE: normal 2-day swings could hit a 7% stop")
    r["flags"] = flags
    return r


def regime():
    r = analyze(bars("SPY", 250))
    risk_on = r["above_sma200"] and r["above_sma50"]
    caution = r["above_sma200"] and not r["above_sma50"]
    state = "RISK-ON" if risk_on else ("CAUTION" if caution else "RISK-OFF")
    meaning = {"RISK-ON": "SPY above its 50- and 200-day averages: trend-following tailwind.",
               "CAUTION": "SPY above its 200-day but below its 50-day: choppier, trends fail more often.",
               "RISK-OFF": "SPY below its 200-day: falling market, long trades fight the tide."}[state]
    return {"SPY": r, "regime": state, "meaning": meaning,
            "note": "Context only: the Leader weighs it (with VIX) and logs it. It does not block buys."}


def market_filter():
    """Hard rule 6 (backtested 2026-12-03, version D). ON = SPY's last COMPLETED daily close is above
    its 200-day average. OFF = no new buys (pretrade.py blocks them) and the next market-open run
    sells every position. Today's bar is ignored until 4:00 PM ET, so the answer is the same all day."""
    import datetime as dt
    from zoneinfo import ZoneInfo
    now = dt.datetime.now(ZoneInfo("America/New_York"))
    b = bars("SPY", 260)
    if now.hour < 16:
        b = [x for x in b if not str(x.get("t", "")).startswith(now.date().isoformat())]
    c = [x["c"] for x in b]
    s200 = sma(c, 200)
    if not s200:
        raise RuntimeError(f"only {len(c)} SPY closes; need 200")
    on = c[-1] > s200
    return {"market_filter": "ON" if on else "OFF", "on": on,
            "spy_close": c[-1], "close_date": str(b[-1].get("t", ""))[:10],
            "spy_sma200": round(s200, 2), "pct_vs_sma200": round((c[-1] / s200 - 1) * 100, 2),
            "rule": "ON: buys allowed. OFF: no new buys; the next market-open run sells all positions."}


MAX_RISK_PCT = 2.0   # hard limit, enforced again by pretrade.py


def size(equity, entry, stop, risk_pct=MAX_RISK_PCT):
    """Shares so that (entry - stop) x shares <= risk_pct% of equity. risk_pct is the Leader's
    choice, but never above the 2% hard limit. Cash is not checked here (pretrade.py does that)."""
    risk_per_share = entry - stop
    if risk_per_share <= 0:
        sys.exit("Stop must be below entry.")
    risk_pct = min(float(risk_pct), MAX_RISK_PCT)
    qty = max(0, int((equity * risk_pct / 100) // risk_per_share))
    dist = risk_per_share / entry * 100
    warning = ("stop is more than 7% below entry: pretrade will BLOCK it (hard rule 2)" if dist > 7.005 else
               "stop is within 3% of entry: pretrade will BLOCK it" if dist < 2.995 else "")
    return {"qty": qty, "warning": warning, "risk_pct_used": risk_pct, "cost": round(qty * entry, 2),
            "cost_pct_of_equity": round(qty * entry / equity * 100, 2),
            "stop_distance_pct": round(risk_per_share / entry * 100, 2),
            "max_loss_at_stop": round(qty * risk_per_share, 2),
            "max_loss_pct_of_equity": round(qty * risk_per_share / equity * 100, 2)}


US_EXCHANGES = {"NYSE", "NASDAQ", "ARCA", "NYSEARCA", "AMEX", "BATS"}   # Alpaca names; "OTC" = pink sheets
MIN_PRICE = 5.0
MIN_DOLLAR_VOLUME = 20_000_000


def run_json(*args):
    out = subprocess.run([os.path.join(HERE, "alpaca.sh"), *args],
                         capture_output=True, text=True).stdout
    try:
        return json.loads(out)
    except ValueError:
        return {"error": out[:200]}


def universe(sym):
    fails, notes = [], []
    a = run_json("asset", sym)
    exch, cls = a.get("exchange"), a.get("class")
    if exch not in US_EXCHANGES or cls != "us_equity":
        fails.append(f"NOT A US-LISTED STOCK/ETF: exchange={exch}, class={cls} (OTC/pink sheets not allowed)")
    if not a.get("tradable"):
        fails.append("Alpaca says not tradable")
    b = run_json("liquidity", sym).get("bars") or []
    source = "SIP (whole market)"
    if not b:
        # IEX volume is only a small slice of total market volume, so it cannot prove the $20M rule.
        b, source = bars(sym, 20)[-20:], "IEX ONLY (understates volume)"
    b = b[-20:]
    price = b[-1]["c"]
    adv = sum(x["c"] * x["v"] for x in b) / len(b)
    if price < MIN_PRICE:
        fails.append(f"PRICE UNDER $5: {price}")
    if adv < MIN_DOLLAR_VOLUME:
        if source.startswith("IEX"):
            notes.append("Dollar volume UNVERIFIED: SIP data unavailable. Use a cited published average "
                         "volume (e.g. nasdaq.com) x this price; if you can't, skip the trade.")
        else:
            fails.append(f"ILLIQUID: 20-day avg dollar volume ${adv:,.0f} < $20,000,000")
    verdict = "FAIL" if fails else ("UNVERIFIED" if notes else "PASS")
    return {"symbol": sym, "verdict": verdict, "exchange": exch, "price": price,
            "avg_dollar_volume_20d": round(adv), "volume_source": source,
            "fails": fails, "notes": notes}


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__); sys.exit(1)
    if a[0] == "--regime":
        print(json.dumps(regime(), indent=2))
    elif a[0] == "--market-filter":
        print(json.dumps(market_filter(), indent=2))
    elif a[0] == "--universe":
        print(json.dumps(universe(a[1].upper()), indent=2))
    elif a[0] == "--size":
        print(json.dumps(size(float(a[1]), float(a[2]), float(a[3]),
                              float(a[4]) if len(a) > 4 else MAX_RISK_PCT), indent=2))
    else:
        print(json.dumps(analyze(bars(a[0].upper(), 250)), indent=2))
