"""SIGNAL agent: is this a good moment to buy? Simple momentum rules on DexScreener data.
Safety is NOT its job (that's the Rug Checker); it only judges the entry."""
import math

from crypto import config


def _f(d, k):
    try:
        return float((d or {}).get(k) or 0)
    except (TypeError, ValueError):
        return 0.0


def evaluate(pair):
    """Returns (score, reasons). score None = no buy signal."""
    pc = pair.get("priceChange") or {}
    m5, h1, h24 = _f(pc, "m5"), _f(pc, "h1"), _f(pc, "h24")
    vol_h1 = _f(pair.get("volume"), "h1")
    tx = (pair.get("txns") or {}).get("h1") or {}
    buys, sells = int(tx.get("buys") or 0), int(tx.get("sells") or 0)
    ratio = buys / max(sells, 1)

    no = []
    if vol_h1 < config.MIN_VOLUME_H1_USD:
        no.append(f"low volume ${vol_h1:,.0f}/h")
    if h1 < config.MIN_CHANGE_H1_PCT:
        no.append(f"not rising (1h {h1:+.1f}%)")
    if h1 > config.MAX_CHANGE_H1_PCT or h24 > config.MAX_CHANGE_H24_PCT:
        no.append(f"already pumped (1h {h1:+.0f}%, 24h {h24:+.0f}%)")
    if m5 < config.MIN_CHANGE_M5_PCT:
        no.append(f"dumping now (5m {m5:+.1f}%)")
    if ratio < config.MIN_BUY_SELL_RATIO:
        no.append(f"sellers winning ({buys} buys / {sells} sells)")
    if no:
        return None, no

    score = min(h1, 40) + 10 * min(ratio, 3) + 5 * math.log10(max(vol_h1, 1))
    why = [f"1h {h1:+.1f}%", f"{buys} buys / {sells} sells", f"vol ${vol_h1:,.0f}/h"]
    return round(score, 1), why
