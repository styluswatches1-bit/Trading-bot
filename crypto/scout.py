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


last_gecko = 0          # how many coins GeckoTerminal added last time (for the run log)


def scout(clients):
    global last_gecko
    mints = list(config.WATCHLIST) + list(clients.trending_tokens() or [])
    last_gecko = 0
    if config.USE_GECKO_TRENDING and hasattr(clients, "gecko_trending"):
        extra = [m for m in (clients.gecko_trending() or []) if m not in mints]
        last_gecko = len(extra)
        mints += extra
    mints = [m for m in dict.fromkeys(mints) if m not in config.SKIP_MINTS]
    return best_pairs(clients.pairs_for_tokens(mints) or [])
