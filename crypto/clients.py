"""Talking to the outside world: DexScreener (prices), RugCheck + GoPlus (scam checks),
Jupiter (swap quotes), GoPlus (free scam scan), Perplexity (news, optional) and Discord (alerts, optional).

Every call returns None when the service fails, and the agents treat None as "can't verify",
which means NO BUY. Nothing in here can place a real trade."""
import json
import os
import time

import requests

from crypto import config

UA = {"User-Agent": "trading-bot-crypto/1.0", "Accept": "application/json"}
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


import re

MINT_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def any_mints(data, keys=("mint", "tokenAddress", "address", "id")):
    """Token addresses from a plain list of token objects (RugCheck, Jupiter), or a {"data": [...]} wrapper."""
    if isinstance(data, dict):
        data = data.get("data") or data.get("tokens") or []
    out = []
    for item in data if isinstance(data, list) else []:
        if isinstance(item, str):
            m = item
        elif isinstance(item, dict):
            m = next((item[k] for k in keys if isinstance(item.get(k), str) and MINT_RE.match(item[k])), "")
        else:
            m = ""
        if MINT_RE.match(m or ""):
            out.append(m)
    return list(dict.fromkeys(out))


def gecko_mints(data):
    """Pulls each pool's base-token address out of a GeckoTerminal pools answer ("solana_<mint>")."""
    out = []
    for pool in (data or {}).get("data") or [] if isinstance(data, dict) else []:
        tid = ((((pool or {}).get("relationships") or {}).get("base_token") or {}).get("data") or {}).get("id") or ""
        if tid.startswith("solana_") and len(tid) > 7:
            out.append(tid[7:])
    return list(dict.fromkeys(out))


class Clients:
    """Real network clients. Tests swap this for a fake with the same methods."""

    # ---------- DexScreener ----------
    def trending_tokens(self):
        """Solana token addresses that are boosted / newly profiled / top boosted on DexScreener."""
        out = []
        for path in ("token-boosts/latest/v1", "token-boosts/top/v1", "token-profiles/latest/v1"):
            data = _get(f"https://api.dexscreener.com/{path}")
            if isinstance(data, dict):
                data = [data]
            for item in data or []:
                if item.get("chainId") == "solana" and item.get("tokenAddress"):
                    out.append(item["tokenAddress"])
        return out

    # ---------- GeckoTerminal ----------
    def gecko_trending(self, pages=None):
        """Solana token addresses from GeckoTerminal's trending pools (free, no key). [] on failure."""
        out = []
        for page in range(1, (pages or config.GECKO_PAGES) + 1):
            data = _get("https://api.geckoterminal.com/api/v2/networks/solana/trending_pools",
                        params={"page": page})
            out += gecko_mints(data)
        return list(dict.fromkeys(out))

    def more_coins(self):
        """All the extra coin lists: {list name: [token addresses]}. A list that fails is []."""
        gt = "https://api.geckoterminal.com/api/v2/networks/solana"
        lists = {
            "GeckoTerminal trending": self.gecko_trending(),
            "GeckoTerminal top volume": gecko_mints(_get(f"{gt}/pools", params={"sort": "h24_volume_usd_desc"})),
            "RugCheck trending": any_mints(_get("https://api.rugcheck.xyz/v1/stats/trending")),
        }
        key = os.environ.get("JUPITER_API_KEY", "").strip()
        lists["Jupiter organic"] = any_mints(_get("https://api.jup.ag/tokens/v2/toporganicscore/1h",
                                                  params={"limit": 50}, headers={"x-api-key": key})) if key else []
        return {name: [m for m in mints if m not in config.SKIP_MINTS] for name, mints in lists.items()}

    def pairs_for_tokens(self, mints):
        """All trading pairs for up to 30 token addresses per call."""
        pairs = []
        mints = list(dict.fromkeys(mints))
        for i in range(0, len(mints), 30):
            chunk = ",".join(mints[i:i + 30])
            data = _get(f"https://api.dexscreener.com/tokens/v1/solana/{chunk}")
            if isinstance(data, list):
                pairs.extend(data)
        return pairs

    # ---------- Scam checks ----------
    def rugcheck_report(self, mint):
        return _get(f"https://api.rugcheck.xyz/v1/tokens/{mint}/report")

    def goplus_solana(self, mint):
        data = _get("https://api.gopluslabs.io/api/v1/solana/token_security",
                    params={"contract_addresses": mint})
        if not data or data.get("code") != 1:
            return None
        res = data.get("result") or {}
        return res.get(mint) or (next(iter(res.values())) if res else None)

    # ---------- Jupiter ----------
    def quote(self, input_mint, output_mint, amount_raw):
        """Best swap route for amount_raw (smallest units) of input_mint. None = no route."""
        key = os.environ.get("JUPITER_API_KEY", "").strip()
        base = "https://api.jup.ag/swap/v1/quote" if key else "https://lite-api.jup.ag/swap/v1/quote"
        params = {"inputMint": input_mint, "outputMint": output_mint, "amount": str(int(amount_raw)),
                  "slippageBps": config.SLIPPAGE_BPS, "restrictIntermediateTokens": "true"}
        q = _get(base, params=params, headers={"x-api-key": key} if key else None)
        if not q or not q.get("outAmount") or int(q["outAmount"]) <= 0:
            return None
        return q

    # ---------- Second opinion (free) ----------
    def security_check(self, mint):
        """GoPlus Security's free Solana scam scan (no key). The coin's result dict ({} if GoPlus has
        no data on it yet), or None if GoPlus is down."""
        j = _get("https://api.gopluslabs.io/api/v1/solana/token_security", params={"contract_addresses": mint})
        if not isinstance(j, dict) or str(j.get("code")) != "1":
            return None
        res = j.get("result") or {}
        if mint in res:
            return res[mint] or {}
        return next(iter(res.values()), {}) if len(res) == 1 else {}

    # ---------- News (optional) ----------
    def news_check(self, symbol, mint):
        """Asks Perplexity whether there are scam/rug/hack reports. None if no key or it fails."""
        key = os.environ.get("PERPLEXITY_API_KEY", "").strip()
        if not key:
            return None
        prompt = (f"Solana token {symbol} (mint {mint}). Search recent news and crypto social posts. "
                  "Are there credible reports that it is a scam, rug pull, honeypot, hack, exploit, "
                  "or that the team is dumping? Reply with ONLY JSON: "
                  '{"verdict": "ok" | "warn" | "scam", "reason": "<one sentence>"}')
        try:
            r = requests.post("https://api.perplexity.ai/chat/completions", timeout=60,
                              headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                              json={"model": "sonar", "messages": [{"role": "user", "content": prompt}]})
            if r.status_code != 200:
                return None
            text = r.json()["choices"][0]["message"]["content"]
            start, end = text.find("{"), text.rfind("}")
            return json.loads(text[start:end + 1])
        except (requests.RequestException, ValueError, KeyError, IndexError):
            return None

    # ---------- Discord ----------
    def notify(self, message):
        url = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
        print("[notify]", message)
        if not url:
            return
        try:
            requests.post(url, json={"content": message[:1900]}, timeout=TIMEOUT)
        except requests.RequestException:
            pass
