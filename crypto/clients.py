"""Talking to the outside world: plain web downloads (Kraken prices, used by crypto/trend.py) and Discord (optional).
Nothing in here can place a real trade.

The memecoin wallet's services (DexScreener, RugCheck, GoPlus, Jupiter, Perplexity) were removed on 2026-12-08 with
that wallet; they are in git history before that date."""
import os
import time

import requests

UA = {"User-Agent": "trading-bot-crypto/2.0", "Accept": "application/json"}
TIMEOUT = 20


def _get(url, params=None, headers=None, tries=2):
    h = dict(UA, **(headers or {}))
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers=h, timeout=TIMEOUT)
            if r.status_code == 429 and i + 1 < tries:
                time.sleep(3)
                continue
            if r.status_code != 200:
                return None
            return r.json()
        except (requests.RequestException, ValueError):
            if i + 1 < tries:
                time.sleep(1)
    return None


def pieces(message, size=1900):
    """Splits a message into Discord-sized pieces at line breaks (a single line longer than `size` is cut).
    Since 2026-12-10; before, long messages were cut every 1900 characters, mid-line."""
    out, cur = [], ""
    for line in message.split("\n"):
        while len(line) > size:
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:size])
            line = line[size:]
        if cur and len(cur) + 1 + len(line) > size:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return out


def notify(message):
    """Posts to the crypto Discord (DISCORD_WEBHOOK_URL). Without a webhook it just prints. Returns True if Discord
    took every piece, else False (since 2026-12-17: the daily summary's SEC filings count as posted only after True)."""
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        print("[discord off] " + message)
        return False
    ok = True
    for part in pieces(message):
        try:
            r = requests.post(url, json={"content": part}, timeout=TIMEOUT)
            print(f"[discord] status {r.status_code}" + ("" if r.ok else f": {r.text[:200]}"))
            ok = ok and r.ok
        except requests.RequestException as e:
            print(f"[discord] failed: {type(e).__name__}")
            ok = False
    return ok
