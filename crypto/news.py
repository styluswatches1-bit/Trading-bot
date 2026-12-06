"""SECOND OPINION agent: a free scam scan from GoPlus Security (no key needed), run after the Rug
Checker passes a coin. It blocks the buy if GoPlus finds a way for the creator to trap or drain
holders. If GoPlus is down or has no data on the coin yet, the buy is not blocked (the Rug Checker
already passed it). The old paid Perplexity news check still runs too if PERPLEXITY_API_KEY is set."""

RISKS = [  # (GoPlus field, what it means) — any of these blocks the buy
    ("balance_mutable_authority", "creator can change wallet balances"),
    ("closable", "creator can close token accounts"),
    ("mintable", "creator can print more coins"),
    ("freezable", "creator can freeze wallets"),
]
MAX_FEE_PCT = 5


def _on(v):
    if isinstance(v, dict):
        return str(v.get("status")) == "1"
    return str(v) == "1"


def _fee_pct(fee):
    """Highest transfer-fee rate found in GoPlus's transfer_fee object, in %, or None."""
    best = None
    stack = [fee]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            for k, v in x.items():
                if isinstance(v, (dict, list)):
                    stack.append(v)
                elif "fee_rate" in str(k):
                    try:
                        r = float(v)
                        r = r / 100                            # Token-2022 fees are in basis points
                        best = r if best is None else max(best, r)
                    except (TypeError, ValueError):
                        pass
        elif isinstance(x, list):
            stack.extend(x)
    return best


def goplus_verdict(item):
    """(blocked, note) from one GoPlus Solana token_security result."""
    if not item:
        return False, "GoPlus has no data on it yet"
    bad = [why for field, why in RISKS if _on(item.get(field))]
    if str(item.get("non_transferable")) == "1":
        bad.append("coin can't be transferred")
    if item.get("transfer_hook"):
        bad.append("transfer hook can block sells")
    fee = _fee_pct(item.get("transfer_fee"))
    if fee is not None and fee > MAX_FEE_PCT:
        bad.append(f"{fee:.0f}% fee on every transfer")
    for field in ("mintable", "freezable", "closable", "balance_mutable_authority", "metadata_mutable"):
        auth = (item.get(field) or {}).get("authority") if isinstance(item.get(field), dict) else None
        if any(str((a or {}).get("malicious_address")) == "1" for a in (auth or []) if isinstance(a, dict)):
            bad.append("GoPlus flags the creator wallet as malicious")
            break
    if bad:
        return True, "GoPlus: " + "; ".join(bad)
    return False, "GoPlus: no red flags" + (" (trusted token)" if str(item.get("trusted_token")) == "1" else "")


def check(clients, symbol, mint):
    """(blocked, note)."""
    notes = []
    sec = getattr(clients, "security_check", None)
    item = sec(mint) if sec else None
    if item is None:
        notes.append("GoPlus check unavailable")
    else:
        blocked, note = goplus_verdict(item)
        if blocked:
            return True, note
        notes.append(note)
    res = clients.news_check(symbol, mint)
    if res is not None:
        verdict = str(res.get("verdict", "")).lower()
        reason = str(res.get("reason", ""))[:200]
        if verdict == "scam":
            return True, f"news: {reason}"
        notes.append(f"news {verdict or '?'}: {reason}")
    elif not sec:
        return False, "news check skipped"
    return False, "; ".join(notes)
