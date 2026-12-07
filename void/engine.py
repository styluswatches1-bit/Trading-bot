"""VOID trading logic, ported from the VOID Trader app (index.html) to run 24/7 on GitHub.

State keeps the app's shape (cash, pos, log, rules, last, learn) so the app can show it.
Times are milliseconds since 1970, like the app. PAPER ONLY: there is no wallet and no real trade."""
import datetime as dt
import re
import zoneinfo

from void import config

ADDR = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def new_state():
    return {"cash": config.START_CASH, "pos": {}, "log": [], "rules": dict(config.RULES), "last": {},
            "bot": True, "learn": {"on": config.LEARNING, "since": 0, "hist": []}, "rug": {}, "dailyDay": "",
            "strategy": config.STRATEGY,
            "stats": {"runs": 0, "priceFails": 0, "staleSkips": 0}, "updated": 0}


def fix_state(s):
    """Fills in anything missing (older file, new setting)."""
    base = new_state()
    s.setdefault("strategy", "momentum")       # a state file from before the dip rule
    for k, v in base.items():
        s.setdefault(k, v)
    for k, v in config.RULES.items():
        s["rules"].setdefault(k, v)
    for k, v in base["learn"].items():
        s["learn"].setdefault(k, v)
    # Running count of closed bot trades. The log is capped at LOG_KEEP entries, so counting the log
    # stops growing after ~200 trades and learning would never run again.
    s["learn"].setdefault("n", len(_bot_trades(s)))
    s["learn"]["on"] = config.LEARNING         # config.LEARNING is the one on/off switch
    for k, v in base["stats"].items():
        s["stats"].setdefault(k, v)
    return s


def switch_strategy(s, now_ms, notify):
    """Moves an older state file to the current entry rule once: rules back to config.RULES (the old
    minM5/maxM5 go away), learning off, and a dated marker so reviews can count only dip-rule trades.
    Cash and open positions are kept; open coins still sell by the unchanged exit rules."""
    if s.get("strategy") == config.STRATEGY:
        return False
    old = s.get("strategy")
    s["rules"] = dict(config.RULES)
    s["learn"]["on"] = config.LEARNING
    s["strategy"] = config.STRATEGY
    s["strategyStart"] = {"t": now_ms, "id": config.STRATEGY, "from": old, "cash": round(s["cash"], 2),
                          "open": len(s["pos"])}
    s.setdefault("strategyHist", []).append(dict(s["strategyStart"]))   # every switch, oldest first
    was = {"momentum": "5m rise +6% to +25% with more buyers than sellers",
           "dip-v1": "buy the dip with no falling-knife check"}.get(old, old)
    msg = (f"🔄 VOID switched its entry rule to {config.DIP_TEXT} (was: {was}). Same safety checks, "
           f"same exits (+40% / -20% / 120 min / unsafe), learning {'ON' if config.LEARNING else 'OFF'}. Paper only.")
    _log(s, {"t": now_ms, "side": "LEARN", "sym": "-", "why": msg})
    notify("learn", msg)
    return True


def usd(v):
    a = abs(v)
    sign = "-" if v < 0 else ""
    if a >= 1e6:
        return f"{sign}${a / 1e6:.2f}M"
    if a >= 1e3:
        return f"{sign}${a / 1e3:.1f}K"
    return f"{sign}${a:.2f}"


def fmt_price(p):
    if not p:
        return "-"
    if p >= 1:
        return f"${p:.3f}"
    import math
    z = -math.floor(math.log10(p)) - 1
    return f"${p:.{min(z + 4, 12)}f}"


# ---------------------------------------------------------------- market data

def ingest(coins, mint, pair, now_ms):
    """One DexScreener pair -> the coin record the rules use (same fields as the app)."""
    try:
        px = float(pair.get("priceUsd") or 0)
    except (TypeError, ValueError):
        px = 0.0
    if not px > 0:
        if mint in coins:
            coins[mint]["at"] = 0          # keep the coin, but its price is now "old"
        return
    base = pair.get("baseToken") or {}
    hist = [(t, q) for t, q in (coins.get(mint) or {}).get("hist", []) if now_ms - t <= 10 * 60000]
    if not hist or hist[-1][0] != now_ms:
        hist.append((now_ms, px))
    coins[mint] = {"hist": hist,
        "a": mint, "at": now_ms, "sym": base.get("symbol") or "?", "price": px,
        "ch": pair.get("priceChange") or {}, "liq": float((pair.get("liquidity") or {}).get("usd") or 0),
        "mcap": float(pair.get("marketCap") or pair.get("fdv") or 0), "tx": pair.get("txns") or {},
        "created": pair.get("pairCreatedAt"), "url": pair.get("url"),
    }


def best_pairs(pairs, wanted):
    best = {}
    for p in pairs or []:
        a = (p.get("baseToken") or {}).get("address")
        if not a or a not in wanted:
            continue
        if a not in best or ((p.get("liquidity") or {}).get("usd") or 0) > ((best[a].get("liquidity") or {}).get("usd") or 0):
            best[a] = p
    return best


def fresh(c, now_ms):
    return bool(c and c.get("price") and c.get("at") and now_ms - c["at"] <= config.STALE_SEC * 1000)


def checks(c, rug, now_ms):
    r = rug.get(c["a"])
    known = isinstance(r, dict) and not r.get("err")
    risks = (r or {}).get("risks") or [] if known else []
    names = [str(x.get("name") or "").lower() for x in risks]
    has = lambda k: any(k in n for n in names)
    age = (now_ms - c["created"]) / 60000 if c.get("created") else None
    h1 = (c.get("tx") or {}).get("h1") or {}
    b, s = int(h1.get("buys") or 0), int(h1.get("sells") or 0)
    if known:
        lp_pct = r.get("lpLockedPct")
        lp = f"{round(lp_pct)}% locked" if lp_pct is not None else ("Unlocked" if has("lp unlocked") else "OK")
    return {
        "known": known, "age": age, "b": b, "s": s,
        "mint": ("ENABLED" if has("mint authority") else "Revoked") if known else "Unknown",
        "freeze": ("ENABLED" if has("freeze authority") else "Revoked") if known else "Unknown",
        "lp": lp if known else "Unknown",
        "top": ("Concentrated" if (has("top 10") or has("single holder") or has("high ownership")) else "Spread")
               if known else "Unknown",
        "danger": sum(1 for x in risks if x.get("level") == "danger"),
    }


def score_coin(c, rug, now_ms):
    """The app's 0-100 safety score and tag (low / watch / danger / dnb = do not buy)."""
    k = checks(c, rug, now_ms)
    s = 50
    liq = c["liq"]
    if liq < 5000:
        s -= 30
    elif liq < 20000:
        s -= 10
    elif liq >= 200000:
        s += 15
    elif liq >= 50000:
        s += 10
    if k["age"] is not None:
        if k["age"] < 30:
            s -= 15
        elif k["age"] < 180:
            s -= 5
        elif k["age"] > 1440:
            s += 10
    if k["s"] > k["b"] * 1.5:
        s -= 10
    elif k["b"] > k["s"]:
        s += 5
    if liq and c["mcap"] / liq > 50:
        s -= 10
    if k["known"]:
        if k["mint"] == "ENABLED":
            s -= 30
        if k["freeze"] == "ENABLED":
            s -= 30
        if k["top"] == "Concentrated":
            s -= 15
        if k["lp"] == "Unlocked":
            s -= 15
        s -= 5 * max(0, k["danger"] - 2)
        if not k["danger"]:
            s += 10
    else:
        s -= 10
    c["score"] = max(0, min(100, round(s)))
    c["tag"] = ("dnb" if (k["mint"] == "ENABLED" or k["freeze"] == "ENABLED" or c["score"] < 35)
                else "low" if c["score"] >= 75 else "watch" if c["score"] >= 55 else "danger")
    c["k"] = k
    return c


def rug_summary(report):
    """Keeps only what the score needs from a RugCheck summary (small state file)."""
    if not isinstance(report, dict):
        return None
    risks = [{"name": x.get("name"), "level": x.get("level")} for x in (report.get("risks") or [])]
    return {"risks": risks, "lpLockedPct": report.get("lpLockedPct")}


# ---------------------------------------------------------------- paper trading

def impact(amount, liq):
    return min(0.5, amount / (liq / 2) if liq else 0.5)


def value(s, coins, a):
    p, c = s["pos"][a], coins.get(a)
    return p["tokens"] * c["price"] * (1 - config.FEE) if c and c.get("price") else p["cost"]


def equity(s, coins):
    return s["cash"] + sum(value(s, coins, a) for a in s["pos"])


def _log(s, entry):
    s["log"].insert(0, entry)
    del s["log"][config.LOG_KEEP:]


def buy(s, coins, a, amount, why, now_ms):
    c = coins.get(a)
    if not c or not c.get("price"):
        return "No price yet."
    if amount > s["cash"]:
        return "Not enough paper cash."
    eff = c["price"] * (1 + impact(amount, c["liq"]))
    tokens = amount * (1 - config.FEE) / eff
    k = c.get("k") or {}
    p = s["pos"].get(a) or {"sym": c["sym"], "tokens": 0.0, "cost": 0.0, "opened": now_ms, "bot": True,
                            "rule": s.get("strategy"),
                            "f": {"score": c.get("score"), "liq": c["liq"], "age": k.get("age"),
                                  "m5": float((c.get("ch") or {}).get("m5") or 0)}}
    p["tokens"] += tokens
    p["cost"] += amount
    s["pos"][a] = p
    s["cash"] -= amount
    s["last"][a] = now_ms
    _log(s, {"t": now_ms, "side": "BUY", "sym": c["sym"], "usd": amount, "price": eff, "why": why, "a": a})
    return f"Bought {usd(amount)} of {c['sym']} at {fmt_price(eff)}."


def sell(s, coins, a, why, now_ms):
    p, c = s["pos"].get(a), coins.get(a)
    if not p:
        return "No position."
    if not c or not c.get("price"):
        return "No price yet."
    gross = p["tokens"] * c["price"]
    imp = impact(gross, c["liq"])
    out = gross * (1 - imp) * (1 - config.FEE)
    pnl = out - p["cost"]
    s["cash"] += out
    del s["pos"][a]
    s["last"][a] = now_ms              # the re-buy cooldown counts from the sell, not only the buy
    _log(s, {"t": now_ms, "side": "SELL", "sym": p["sym"], "usd": out, "price": c["price"] * (1 - imp),
             "pnl": pnl, "why": why, "cost": p["cost"], "f": p["f"], "bot": p.get("bot", True), "a": a,
             "rule": p.get("rule", "momentum"),
             "held_min": round((now_ms - p["opened"]) / 60000)})
    if p.get("bot", True) and p.get("f") and p["cost"]:          # same test as _bot_trades
        L = s["learn"]
        L["n"] = L["n"] + 1 if "n" in L else len(_bot_trades(s))
    return f"Sold {p['sym']} for {usd(out)} ({'+' if pnl >= 0 else ''}{usd(pnl)})."


def skip_reason(s, c, now_ms, avoid=()):
    """The first entry rule a coin fails (same rules as the app), or None if it qualifies.
    avoid: coins the crypto bot already holds, so the two bots never double up on one coin."""
    R, k = s["rules"], c.get("k") or {}
    m5 = (c.get("ch") or {}).get("m5")
    m5 = None if m5 is None else float(m5)
    if c["a"] in s["pos"]:
        return "held"
    if c["a"] in avoid:
        return "crypto bot holds it"
    if not fresh(c, now_ms):
        return "old price"
    if not k.get("known"):
        return "no RugCheck answer"
    if c.get("tag") == "dnb":
        return "do not buy"
    if m5 is None or m5 > -R["minDip"]:
        return "5m dip too small"
    if m5 < -R["maxDip"]:
        return "5m dip too big"
    if c.get("score", 0) < R["minScore"]:
        return "safety score too low"
    if c["liq"] < R["minLiq"]:
        return "pool too small"
    if k.get("age") is None or k["age"] < R["minAge"]:
        return "too new"
    if s["last"].get(c["a"]) and now_ms - s["last"][c["a"]] < R["cool"] * 60000:
        return "cooldown"
    return knife(c, now_ms, R)


def bounce_pct(c, now_ms, R):
    """How far (%) the price is above its lowest point of the last knifeMin minutes, or None."""
    pts = [q for t, q in c.get("hist", []) if now_ms - t <= R.get("knifeMin", 3) * 60000]
    if len(pts) < config.KNIFE_POINTS or not min(pts) > 0:
        return None
    return (pts[-1] / min(pts) - 1) * 100


def knife(c, now_ms, R):
    """FALLING KNIFE check: None if the coin has stopped falling, else why not yet."""
    if "bounce" not in R:
        return None                                   # rules without the check (older rule set)
    b = bounce_pct(c, now_ms, R)
    if b is None:
        return "waiting for price history"
    pts = [q for t, q in c["hist"] if now_ms - t <= R["knifeMin"] * 60000]
    if b < R["bounce"] or pts[-1] < pts[-2]:
        return "still falling"
    return None


def step(s, coins, rug, now_ms, notify, skips=None, avoid=()):
    """The app's bot(): sells first, then buys the safest candidates. Only called on fresh data."""
    learn(s, coins, now_ms, notify)
    R = s["rules"]
    for a in list(s["pos"]):
        c = coins.get(a)
        if not c or not c.get("price"):
            continue
        if not fresh(c, now_ms):
            s["stats"]["staleSkips"] += 1          # never sell on an old price; wait for a fresh one
            continue
        p = s["pos"][a]
        ch = (value(s, coins, a) / p["cost"] - 1) * 100
        why = ("Take profit" if ch >= R["tp"] else "Stop loss" if ch <= -R["sl"]
               else "Max hold" if now_ms - p["opened"] > R["maxHold"] * 60000
               else "Turned unsafe" if c.get("tag") == "dnb" else None)
        if why:
            m = sell(s, coins, a, why, now_ms)
            notify("trades", ("✅" if "(+" in m else "🔴") + f" VOID bot ({why}): {m}")
            learn(s, coins, now_ms, notify)
    cands = []
    for c in coins.values():
        why = skip_reason(s, c, now_ms, avoid)
        if why:
            if skips is not None and why != "held":
                skips[why] = skips.get(why, 0) + 1
            continue
        cands.append(c)
    for c in sorted(cands, key=lambda c: -c["score"]):
        if len(s["pos"]) >= R["maxPos"] or s["cash"] < R["size"]:
            break
        age_s = round((now_ms - c["at"]) / 1000)
        b = bounce_pct(c, now_ms, R)
        bounced = f", bounced +{b:.1f}% off its {R.get('knifeMin', 3)}-min low" if b is not None and "bounce" in R else ""
        m = buy(s, coins, c["a"], R["size"], f"Dip: 5m {float(c['ch']['m5']):.1f}%, score {c['score']}, price {age_s}s old{bounced}", now_ms)
        notify("trades", "🟢 VOID bot: " + m)


# ---------------------------------------------------------------- learning (same as the app)

def _bot_trades(s):
    return [x for x in s["log"] if x.get("side") == "SELL" and x.get("bot") and x.get("f") and x.get("cost")]


def _ret(x):
    return x["pnl"] / x["cost"] * 100


def _avg(a):
    return sum(_ret(x) for x in a) / len(a) if a else 0.0


def _fmt(a):
    w = round(sum(1 for x in a if x["pnl"] > 0) / len(a) * 100) if a else 0
    v = _avg(a)
    return f"{len(a)} trades, avg {'+' if v >= 0 else ''}{v:.1f}%, {w}% wins"


def _grade(s, now_ms, notify):
    L = s["learn"]
    h = next((x for x in L["hist"] if x.get("k") and not x.get("undone") and not x.get("verdict")), None)
    if not h:
        return
    allt = _bot_trades(s)
    after = [x for x in allt if x["t"] > h["t"]][-config.REVIEW:]
    before = [x for x in allt if x["t"] <= h["t"]][:config.REVIEW]
    if len(after) < config.REVIEW:
        return
    a, b, name = _avg(after), _avg(before), config.LABELS[h["k"]]
    if a > b + 1:
        v, extra = "improved", "✅ Keeping it."
    elif a < b - 2:
        v, extra = "worse", f"❌ Undoing it: {name} is back to {h['from']}."
        if s["rules"][h["k"]] == h["to"]:
            s["rules"][h["k"]] = h["from"]
        h["undone"] = True
    else:
        v, extra = "no clear change", "➖ Keeping it for now; the difference is too small to call."
    h["verdict"] = v
    msg = f"📊 Rule check: {name} {h['from']} → {h['to']}\nBefore: {_fmt(before)}\nAfter: {_fmt(after)}\nVerdict: {v}. {extra}"
    _log(s, {"t": now_ms, "side": "LEARN", "sym": "-", "why": msg.replace("\n", " · ")})
    notify("learn", msg)


def learn(s, coins, now_ms, notify):
    L = s["learn"]
    if not (config.LEARNING and L["on"]):
        return
    _grade(s, now_ms, notify)
    allt = _bot_trades(s)
    n = L.get("n", len(allt))
    if n - L["since"] < config.REVIEW:
        return
    L["since"] = n
    recent = allt[:40]
    best = None
    for k, name, stepf, fk in config.TUNE:
        cur = s["rules"][k]
        nxt = stepf(cur)
        if nxt == cur:
            continue
        skip = [x for x in recent if x["f"].get(fk) is not None and x["f"][fk] < nxt]
        keep = [x for x in recent if not (x["f"].get(fk) is not None and x["f"][fk] < nxt)]
        if len(skip) < config.MIN_SKIPPED or len(keep) < config.MIN_SKIPPED:
            continue
        a, b = _avg(skip), _avg(keep)
        if a >= 0 or b <= a:
            continue
        gain = -a * len(skip)
        if not best or gain > best["gain"]:
            best = {"k": k, "cur": cur, "nxt": nxt, "gain": gain,
                    "why": f"{len(skip)} of the last {len(recent)} bot trades had {name} under {nxt} and "
                           f"averaged {a:.1f}%; the other {len(keep)} averaged {b:.1f}%."}
    head = (f"Review after {n} bot trades · last {min(config.REVIEW, len(allt))}: "
            f"{_fmt(allt[:config.REVIEW])} · equity {usd(equity(s, coins))}.")
    if best:
        s["rules"][best["k"]] = best["nxt"]
        msg = (f"{head} Raised {config.LABELS[best['k']]} from {best['cur']} to {best['nxt']}. {best['why']} "
               f"I'll grade this after 20 more trades.")
    else:
        msg = f"{head} No rule change clearly helps yet, so nothing changed."
    L["hist"].insert(0, {"t": now_ms, "k": best and best["k"], "from": best and best["cur"],
                         "to": best and best["nxt"], "msg": msg, "at": n})
    _log(s, {"t": now_ms, "side": "LEARN", "sym": "-", "why": msg})
    notify("learn", "🧠 VOID learned: " + msg)


# ---------------------------------------------------------------- daily summary

def daily(s, coins, now_ms, notify):
    local = dt.datetime.fromtimestamp(now_ms / 1000, zoneinfo.ZoneInfo(config.TIMEZONE))
    day = local.date().isoformat()
    if s["dailyDay"] == day or local.hour < config.DAILY_HOUR:
        return
    s["dailyDay"] = day
    start = local.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000
    sells = [x for x in s["log"] if x.get("side") == "SELL" and x["t"] >= start]
    pl = sum(x["pnl"] for x in sells)
    wins = sum(1 for x in sells if x["pnl"] > 0)
    eq = equity(s, coins)
    msg = (f"**VOID daily summary · {day}**\nEquity {usd(eq)} ({'+' if eq >= config.START_CASH else ''}"
           f"{usd(eq - config.START_CASH)} all-time)\nToday: {len(sells)} closed trade{'' if len(sells) == 1 else 's'}, "
           f"{'+' if pl >= 0 else ''}{usd(pl)}" + (f", {round(wins / len(sells) * 100)}% wins" if sells else "") +
           f"\nOpen positions: {len(s['pos'])} · runs 24/7 on GitHub · Rule: {config.DIP_TEXT} · "
           f"Learning {'on' if config.LEARNING and s['learn']['on'] else 'off'}")
    notify("daily", msg)
