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


def notify(message):
    """Posts to the crypto Discord (DISCORD_WEBHOOK_URL). Without a webhook it just prints."""
    url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    if not url:
        print("[discord off] " + message)
        return
    for i in range(0, len(message), 1900):
        try:
            r = requests.post(url, json={"content": message[i:i + 1900]}, timeout=TIMEOUT)
            print(f"[discord] status {r.status_code}" + ("" if r.ok else f": {r.text[:200]}"))
        except requests.RequestException as e:
            print(f"[discord] failed: {type(e).__name__}")
