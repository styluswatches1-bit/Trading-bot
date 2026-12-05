"""SCOUT agent: finds coins worth a look. Trending Solana coins from DexScreener plus the
watchlist of bigger coins. For each coin it keeps its single deepest USD trading pair."""
from crypto import config


def best_pairs(pairs):
    """One pair per token: the one with the most USD liquidity, where our coin is the base token."""
    best = {}
    for p in pairs:
        if p.get("chainId") != "solana":
            continue
        mint = (p.get("baseToken") or {}).get("address")
        if not mint or mint in config.SKIP_MINTS:
            continue
        liq = ((p.get("liquidity") or {}).get("usd")) or 0
        if not p.get("priceUsd"):
            continue
        if mint not in best or liq > ((best[mint].get("liquidity") or {}).get("usd") or 0):
            best[mint] = p
    return best


last_sources = {}       # how many NEW coins each extra list added last time (for the run log)
_extra = {"at": None, "lists": {}}   # the extra lists, re-fetched at most every EXTRA_LISTS_EVERY_SEC


def _more_coins(clients):
    import time
    now = time.monotonic()
    if _extra["at"] is None or now - _extra["at"] >= config.EXTRA_LISTS_EVERY_SEC:
        _extra["lists"] = clients.more_coins() or {}
        _extra["at"] = now
    return _extra["lists"]


def scout(clients):
    global last_sources
    mints = list(config.WATCHLIST) + list(clients.trending_tokens() or [])
    last_sources = {}
    if config.USE_EXTRA_SOURCES and hasattr(clients, "more_coins"):
        for name, found in _more_coins(clients).items():
            extra = [m for m in dict.fromkeys(found or []) if m not in mints]
            last_sources[name] = len(extra)
            mints += extra
    mints = [m for m in dict.fromkeys(mints) if m not in config.SKIP_MINTS]
    return best_pairs(clients.pairs_for_tokens(mints) or [])
