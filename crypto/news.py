"""NEWS agent (optional). Asks Perplexity whether people are reporting this coin as a scam,
rug, hack or dump. Only runs if PERPLEXITY_API_KEY is set. A "scam" verdict blocks the buy;
"warn" is logged but doesn't block (news about tiny coins is often just noise)."""


def check(clients, symbol, mint):
    """(blocked, note)."""
    res = clients.news_check(symbol, mint)
    if res is None:
        return False, "news check skipped"
    verdict = str(res.get("verdict", "")).lower()
    reason = str(res.get("reason", ""))[:200]
    if verdict == "scam":
        return True, f"news: {reason}"
    return False, f"news {verdict or '?'}: {reason}"
