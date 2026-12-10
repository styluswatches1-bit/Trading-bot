"""Chart read: the AI trading course's chart analysis, written as plain code. INFO ONLY.

Added 2026-12-10, after Wyatt sent the Mind Math Money course "AI trading with Claude + TradingView" and said to add
everything that fits. In the course, Claude reads a daily chart four ways:
  1. market structure from swing highs and lows (uptrend, downtrend, break of structure, change of character)
  2. support and resistance zones that price has tested more than once
  3. indicators: the 50-day average and MACD with Linda Raschke's 3/10/16 settings
  4. a higher time frame for direction (here: weekly bars over daily bars)
This module does the same reading with fixed definitions (below), so it is the same every night and can be checked
later against what happened.

NOTHING HERE CHANGES A TRADE. No rule in rules/signals.py or crypto/trend.py reads it. The bots show it in their
Discord messages and on the Flow screen, and save it to chart_reads.csv. Pure Python on purpose: the crypto bot's
GitHub job only installs `requests`.

Definitions (fixed 2026-12-10; change them only with a CHANGELOG note):
- Swing high: a bar whose high is above the K bars before it and not below the K bars after it (K = 5 on daily bars,
  2 on weekly bars). Swing low: the same with lows. A swing is only known K bars later, so nothing looks ahead.
- Trend: the last two swing highs and the last two swing lows. Both higher = up, both lower = down, anything else =
  sideways. Fewer than two of either = unclear.
- Break: the close is above the last swing high or below the last swing low. With the trend it is a push to new highs
  or lows; against it, it is the course's "change of character" (a possible turn).
- Zones: every swing high and swing low of the last year, grouped when they lie within one typical day's move of each
  other (the 60-day standard deviation of daily changes, kept between 0.8% and 5%). Touches = swings in the zone.
  Support = the nearest zone below the close that price tested at least twice (the course's "strong" levels), else
  the nearest zone below; resistance = the same above. With no zone on a side: the 52-week low or high (the last
  `lookback` bars).
- MACD 3/10/16: TradingView's MACD with its lengths changed to 3 and 10 (exponential averages) and a 16-day signal
  line, as in the course. Up = MACD line above its signal line.
- 50-day: the close against its 50-day simple average (the course's first indicator).
- Weekly: the same swing trend on weekly bars (ISO weeks: Monday to Friday for stocks, Monday to Sunday for crypto;
  the current week counts as it stands so far).
"""
import csv
import datetime as dt
import math
import os

K_DAILY, K_WEEKLY = 5, 2
LOOKBACK = 252                       # daily bars in "the last year" for stocks; the crypto bot passes 365
TOL_MIN, TOL_MAX = 0.008, 0.05
MACD_FAST, MACD_SLOW, MACD_SIGNAL = 3, 10, 16
SMA_N = 50
TITLE = "📐 Chart read (info only, from the AI trading course; the bot's rules never use it)"
FIELDS = ["day", "asset", "close", "trend", "weekly", "note", "testing_lo", "testing_hi", "support_lo", "support_hi",
          "support_touches", "resistance_lo", "resistance_hi", "resistance_touches", "macd", "macd_cross", "sma50",
          "above_sma50"]


def _num(x):
    return x is not None and isinstance(x, (int, float)) and not math.isnan(x)


def ema(xs, n):
    """Exponential average like TradingView's ta.ema (alpha = 2 / (n + 1)), started at the first value."""
    a, out, e = 2.0 / (n + 1), [], None
    for x in xs:
        e = x if e is None else a * x + (1 - a) * e
        out.append(e)
    return out


def macd(closes, fast=MACD_FAST, slow=MACD_SLOW, signal=MACD_SIGNAL):
    """(MACD line, signal line) lists, TradingView's default MACD math with the course's 3/10/16 lengths."""
    line = [f - s for f, s in zip(ema(closes, fast), ema(closes, slow))]
    return line, ema(line, signal)


def swings(highs, lows, k):
    """([(index, price)] swing highs, [(index, price)] swing lows), oldest first. Needs k bars on each side."""
    hi, lo = [], []
    for i in range(k, len(highs) - k):
        h, l = highs[i], lows[i]
        if all(h > highs[j] for j in range(i - k, i)) and all(h >= highs[j] for j in range(i + 1, i + k + 1)):
            hi.append((i, h))
        if all(l < lows[j] for j in range(i - k, i)) and all(l <= lows[j] for j in range(i + 1, i + k + 1)):
            lo.append((i, l))
    return hi, lo


def trend_of(hi, lo):
    if len(hi) < 2 or len(lo) < 2:
        return "unclear"
    (_, h1), (_, h2), (_, l1), (_, l2) = hi[-2], hi[-1], lo[-2], lo[-1]
    if h2 > h1 and l2 > l1:
        return "up"
    if h2 < h1 and l2 < l1:
        return "down"
    return "sideways"


def break_note(trend, close, hi, lo):
    """'' or a few words on where the close sits against the last swing high and low."""
    if not hi or not lo:
        return ""
    if close > hi[-1][1]:
        return {"up": "pushing to new highs", "down": "broke its last lower high: possible turn up"}.get(
            trend, "broke out above its last swing high")
    if close < lo[-1][1]:
        return {"down": "pushing to new lows", "up": "broke its last higher low: possible turn down"}.get(
            trend, "broke down below its last swing low")
    return ""


def typical_move(closes, n=60):
    """Standard deviation of the last n daily changes, kept between TOL_MIN and TOL_MAX."""
    rets = [closes[i] / closes[i - 1] - 1 for i in range(max(1, len(closes) - n), len(closes)) if closes[i - 1]]
    if len(rets) < 10:
        return 0.02
    m = sum(rets) / len(rets)
    sd = math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1))
    return min(TOL_MAX, max(TOL_MIN, sd))


def zones(levels, tol):
    """Groups prices that lie within tol of the lowest price in their group: [{lo, hi, touches}], low to high."""
    out = []
    for p in sorted(levels):
        if out and p <= out[-1]["lo"] * (1 + tol):
            out[-1]["hi"], out[-1]["touches"] = p, out[-1]["touches"] + 1
        else:
            out.append({"lo": p, "hi": p, "touches": 1})
    return out


def nearest(close, zs, hi52, lo52):
    """(support, resistance, testing). Support/resistance: the nearest zone below/above the close that price tested
    at least twice (the course's "strong" levels), else the nearest zone, else the 52-week low/high. testing: the
    zone the close sits in, or None."""
    testing = next((dict(z) for z in zs if z["lo"] <= close <= z["hi"]), None)
    above = sorted((z for z in zs if z["lo"] > close), key=lambda z: z["lo"])
    below = sorted((z for z in zs if z["hi"] < close), key=lambda z: -z["hi"])
    pick = lambda side: next((z for z in side if z["touches"] >= 2), side[0] if side else None)   # noqa: E731
    res, sup = pick(above), pick(below)
    res = dict(res) if res else ({"lo": hi52, "hi": hi52, "touches": 1} if hi52 > close else None)
    sup = dict(sup) if sup else ({"lo": lo52, "hi": lo52, "touches": 1} if lo52 < close else None)
    if res and res["hi"] >= hi52:
        res["note"] = "52-wk high"
    if sup and sup["lo"] <= lo52:
        sup["note"] = "52-wk low"
    return sup, res, testing


def weekly_bars(days, highs, lows, closes):
    """Daily bars grouped into ISO weeks: [(week_start_day, high, low, close)], oldest first."""
    out = []
    for d, h, l, c in zip(days, highs, lows, closes):
        key = dt.date.fromisoformat(d).isocalendar()[:2]
        if out and out[-1][0] == key:
            out[-1][2], out[-1][3], out[-1][4] = max(out[-1][2], h), min(out[-1][3], l), c
        else:
            out.append([key, d, h, l, c])
    return [(w[1], w[2], w[3], w[4]) for w in out]


def read(asset, days, highs, lows, closes, lookback=LOOKBACK):
    """The chart read for one asset from its completed daily bars (oldest first), or None with under 60 bars.
    Days are 'YYYY-MM-DD'. Missing highs/lows fall back to the close; bars without a close are skipped."""
    rows = [(d, h if _num(h) else c, l if _num(l) else c, c)
            for d, h, l, c in zip(days, highs, lows, closes) if _num(c) and c > 0]
    if len(rows) < 60:
        return None
    days, highs, lows, closes = (list(x) for x in zip(*rows))
    close = closes[-1]
    hi, lo = swings(highs, lows, K_DAILY)
    trend = trend_of(hi, lo)
    wk = weekly_bars(days, highs, lows, closes)
    whi, wlo = swings([w[1] for w in wk], [w[2] for w in wk], K_WEEKLY)
    start = max(0, len(closes) - lookback)
    zs = zones([p for i, p in hi + lo if i >= start], typical_move(closes))
    sup, res, testing = nearest(close, zs, max(highs[start:]), min(lows[start:]))
    line, sig = macd(closes)
    up = line[-1] > sig[-1]
    was_up = line[-2] > sig[-2]
    sma50 = sum(closes[-SMA_N:]) / SMA_N if len(closes) >= SMA_N else None
    r = {"asset": asset, "day": days[-1], "close": round(close, 6), "trend": trend, "weekly": trend_of(whi, wlo),
         "note": break_note(trend, close, hi, lo),
         "swing_high": round(hi[-1][1], 6) if hi else None, "swing_low": round(lo[-1][1], 6) if lo else None,
         "support": _round(sup), "resistance": _round(res), "testing": _round(testing),
         "macd": "up" if up else "down", "macd_cross": ("up" if up else "down") if up != was_up else "",
         "sma50": round(sma50, 6) if sma50 else None, "above_sma50": bool(sma50 and close > sma50)}
    r["agree"] = r["trend"] in ("up", "down") and r["trend"] == r["weekly"]
    r["text"] = text(r)
    return r


def _round(z):
    if not z:
        return None
    return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in z.items()}


def px(p):
    if p >= 1000:
        return f"${p:,.0f}"
    if p >= 1:
        return f"${p:,.2f}"
    return f"${p:.4g}"


def zone_text(z):
    s = px(z["lo"]) if z["hi"] <= z["lo"] * 1.001 else f"{px(z['lo'])}-{px(z['hi'])}"
    extra = ([f"{z['touches']} touches"] if z.get("touches", 1) > 1 else []) + ([z["note"]] if z.get("note") else [])
    return s + (f" ({', '.join(extra)})" if extra else "")


TREND_WORDS = {"up": "uptrend", "down": "downtrend", "sideways": "sideways", "unclear": "no clear trend yet"}


def text(r):
    """One line for Discord, e.g. 'QQQ $612.30: uptrend (weekly too) · support $598.10-$603.40 (3 touches) · ...'."""
    t, w = r["trend"], r["weekly"]
    head = TREND_WORDS[t]
    if r.get("agree"):
        head += " (weekly too)"
    else:
        head += f", weekly {'unclear' if w == 'unclear' else w}"
    parts = [f"{r['asset']} {px(r['close'])}: {head}" + (f", {r['note']}" if r.get("note") else "")]
    if r.get("testing"):
        parts.append(f"testing {zone_text(r['testing'])}")
    parts.append(f"support {zone_text(r['support'])}" if r.get("support") else "no support below (at a 52-wk low)")
    parts.append(f"resistance {zone_text(r['resistance'])}" if r.get("resistance")
                 else "no resistance above (at a 52-wk high)")
    parts.append(f"MACD 3/10/16 {r['macd']}" + (f" (crossed {r['macd_cross']} today)" if r.get("macd_cross") else ""))
    if r.get("sma50"):
        parts.append(f"{'above' if r['above_sma50'] else 'below'} 50-day avg")
    return " · ".join(parts)


def block(reads):
    """The Discord block: a title line and one line per asset, or None."""
    lines = [r["text"] for r in reads or [] if r and r.get("text")]
    return "\n".join([TITLE] + lines) if lines else None


def history_row(r):
    z = lambda k, f: (r.get(k) or {}).get(f, "")   # noqa: E731
    return {"day": r["day"], "asset": r["asset"], "close": r["close"], "trend": r["trend"], "weekly": r["weekly"],
            "note": r["note"], "testing_lo": z("testing", "lo"), "testing_hi": z("testing", "hi"),
            "support_lo": z("support", "lo"), "support_hi": z("support", "hi"), "support_touches": z("support", "touches"),
            "resistance_lo": z("resistance", "lo"), "resistance_hi": z("resistance", "hi"),
            "resistance_touches": z("resistance", "touches"), "macd": r["macd"], "macd_cross": r["macd_cross"],
            "sma50": r["sma50"] if r["sma50"] is not None else "", "above_sma50": r["above_sma50"]}


def append_history(path, reads):
    """Adds one CSV row per (day, asset) not saved yet, so a later review can check the reads against what happened.
    Returns how many rows were added."""
    path = str(path)
    seen = set()
    if os.path.exists(path):
        with open(path, newline="") as f:
            seen = {(r.get("day"), r.get("asset")) for r in csv.DictReader(f)}
    new_rows = [history_row(r) for r in reads or [] if r and (r["day"], r["asset"]) not in seen]
    if not new_rows:
        return 0
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fresh = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if fresh:
            w.writeheader()
        w.writerows(new_rows)
    return len(new_rows)
