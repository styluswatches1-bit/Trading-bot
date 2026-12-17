"""SpaceX watcher (SPCX): INFO ONLY. Each weekday after the US market close it posts SpaceX's new SEC filings and its
daily close and % change to the stock bot's Discord channel.

Added 2026-12-17 at Wyatt's request. NO ORDERS AND NO WALLET: it only reads SEC EDGAR (filings/) and Alpaca's market
data (data.alpaca.markets), never Alpaca's trading API, so it can't trade, and no bot or rule reads what it posts.
- Filings (SEC CIK 1181412): 8-K (with a plain label for its items), 10-Q, 10-K, Form 4 insider trades, Form 144,
  S-1 / S-3 / 424B (share sales) and 13D / 13G (owners of 5%+), amendments included (filings.SPACEX_FORMS).
  A filing counts as new for filings.MAX_AGE_DAYS days.
- Price: SPCX's latest daily close from Alpaca (all US exchanges; IEX only if that fails) and its change from the
  close before, posted once per trading day. Today's bar counts only after 4:20 PM Eastern (the close plus the free
  plan's 15-minute delay), so a run during market hours never posts a half-day price as the close.
- State: spacex/state/state.json (filings already posted, the last close posted), saved only after Discord took the
  post, so nothing posts twice and nothing is lost when Discord is down.
Run: python -m spacex.watch    (GitHub: .github/workflows/spacex-watch.yml, weekdays 4:47 PM Central)
Secrets: the stock bot's existing Discord webhook, and its Alpaca keys for market data only.
"""
import datetime as dt
import os
import pathlib
import sys
import time
import traceback

import filings

SYMBOL = "SPCX"
HERE = pathlib.Path(__file__).resolve().parent
STATE = HERE / "state" / "state.json"
DATA_URL = "https://data.alpaca.markets"     # market data only: this file never calls Alpaca's trading API
ET = filings.ET
READY = dt.time(16, 20)                      # Eastern time after which today's daily bar is the close
ONE_POST = 1900                              # characters: each run is one Discord message (Discord's limit is 2,000)
TITLE = "🚀 SpaceX (SPCX) after the close · info only: no orders, no wallet"


def _http_get(url, **kw):
    import requests
    return requests.get(url, **kw)


def closes(key, secret, now, get=None):
    """[(day, close)] of SPCX's recent daily bars from Alpaca's market data, oldest first, and the feed used: all US
    exchanges (SIP; the free plan serves bars that end 15+ minutes ago), IEX only if that request fails or has no
    bars. Raises with a short reason when neither has any, so the post says the price is missing."""
    get = get or _http_get
    url = f"{DATA_URL}/v2/stocks/bars"
    params = {"symbols": SYMBOL, "timeframe": "1Day", "adjustment": "all", "limit": 1000,
              "start": (now - dt.timedelta(days=20)).astimezone(ET).date().isoformat(),
              "end": (now - dt.timedelta(minutes=16)).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    headers = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}
    why = "no answer"
    for feed in ("sip", "iex"):
        try:
            r = get(url, params=dict(params, feed=feed), headers=headers, timeout=20)
            if r.status_code == 200:
                bars = (r.json().get("bars") or {}).get(SYMBOL) or []
                rows = [(b["t"][:10], float(b["c"])) for b in bars if b.get("t") and b.get("c")]
                if rows:
                    return rows, feed
                why = f"Alpaca sent no {SYMBOL} prices"
                continue
            why = f"Alpaca answered {r.status_code}"
        except Exception as e:  # noqa: BLE001 - try the next feed
            why = type(e).__name__
    raise RuntimeError(why)


def price_line(bars, last_day, now):
    """(text, day) for the newest finished daily close not posted yet, or (None, None)."""
    local = now.astimezone(ET)
    if bars and bars[-1][0] == local.date().isoformat() and local.time() < READY:
        bars = bars[:-1]                                    # today's bar isn't the close yet
    if not bars or (last_day and bars[-1][0] <= last_day):
        return None, None
    day, close = bars[-1]
    d = dt.date.fromisoformat(day)
    text = f"Close {d:%a %b} {d.day}: ${close:,.2f}"
    if len(bars) > 1 and bars[-2][1] > 0:
        text += f", {close / bars[-2][1] - 1:+.2%} on the day"
    return text, day


def pieces(msg, limit=1900):
    """Splits a message into Discord-sized parts (2,000 characters max), at line breaks where it can."""
    out, cur = [], ""
    for ln in msg.split("\n"):
        while len(ln) > limit:
            if cur:
                out.append(cur)
                cur = ""
            out.append(ln[:limit])
            ln = ln[limit:]
        if cur and len(cur) + 1 + len(ln) > limit:
            out.append(cur)
            cur = ln
        else:
            cur = f"{cur}\n{ln}" if cur else ln
    if cur:
        out.append(cur)
    return out


def discord(msg, url=None, http_post=None, sleep=time.sleep):
    """Posts msg to the stock bot's Discord channel. True if Discord took every part, False if not, None when no
    webhook is set (then it only prints). Never prints the webhook address (it's a secret)."""
    url = (url if url is not None else os.environ.get("DISCORD_WEBHOOK_URL", "")).strip()
    if not url:
        print("[discord off] " + msg)
        return None
    if http_post is None:
        import requests
        http_post = requests.post
    ok = True
    for part in pieces(msg):
        good = False
        for attempt in (1, 2):
            try:
                r = http_post(url, json={"content": part}, timeout=20)
                good = 200 <= r.status_code < 300
                print(f"[discord] status {r.status_code}" + ("" if good else f": {(r.text or '')[:200]}"))
                if r.status_code == 429 and attempt == 1:              # Discord's rate limit: wait and try once more
                    try:
                        wait = float(r.json().get("retry_after", 2))
                    except Exception:  # noqa: BLE001
                        wait = 2.0
                    sleep(min(max(wait, 0.5), 10))
                    continue
            except Exception as e:  # noqa: BLE001
                print(f"[discord] failed: {type(e).__name__}")
            break
        ok = ok and good
    return ok


def message(price, new, problems):
    """The post: title, close line and filings block, always ONE Discord message (at most ONE_POST characters), so
    Discord takes all of it or none of it and a retry can't post a part twice. When many filings come at once (a wave
    of Form 4s), fewer are listed one by one and the rest are counted in the last line with a link to all of them."""
    head = [TITLE] + ([price] if price else [])
    for max_lines in range(filings.MAX_LINES, -1, -1):
        msg = "\n".join(head + [filings.block(new, problems, len(filings.SPACEX), max_lines=max_lines,
                                              nothing="no new SpaceX filings since the last post")])
        if len(msg) <= ONE_POST:
            return msg
    return msg[:ONE_POST]


def run(now=None, state_path=STATE, env=None, sec=None, get=None, post=None):
    """One run: posts what's new and saves it as posted. Returns (log line, exit code). The exit code is 1 only when
    Discord didn't take the post; nothing is saved then, so the next run posts it again."""
    now = now or dt.datetime.now(dt.timezone.utc)
    env = os.environ if env is None else env
    post = post or discord
    state = filings.load(state_path)

    price, close_day = None, None
    key, secret = env.get("ALPACA_API_KEY", "").strip(), env.get("ALPACA_SECRET_KEY", "").strip()
    if key and secret:
        try:
            bars, feed = closes(key, secret, now, get)
            price, close_day = price_line(bars, state.get("last_close_day"), now)
            if price and feed != "sip":
                price += " (IEX prices only: the all-exchange feed didn't answer)"
        except Exception as e:  # noqa: BLE001 - a price problem never stops the filings
            price = f"Close: couldn't get SPCX prices from Alpaca ({str(e)[:80]})"
    else:
        price = "Close: no Alpaca keys set, so no price"
    try:
        new, problems = filings.check(filings.SPACEX, state["seen"], filings.SPACEX_FORMS, now, sec)
    except Exception as e:  # noqa: BLE001
        new, problems = [], [(SYMBOL, type(e).__name__)]

    price_problem = bool(price) and not close_day
    if not new and not close_day and not problems and not price_problem:
        return "nothing new: no new SEC filing and no new close", 0

    msg = message(price, new, problems)
    print(msg)
    sent = post(msg)
    if sent is None:
        return "no Discord webhook set: printed only, nothing saved", 0
    if not sent:
        return "Discord didn't take the post: nothing saved, so the next run posts it again", 1
    filings.remember(state, new, now)
    if close_day:
        state["last_close_day"] = close_day
    filings.save(state_path, state)
    return (f"posted to Discord: {len(new)} new filing{'' if len(new) == 1 else 's'}"
            + (f", the {close_day} close" if close_day else "")), 0


def main():
    try:
        line, code = run()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        return 1
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
