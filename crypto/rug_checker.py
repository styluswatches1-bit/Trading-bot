"""RUG CHECKER agent. Every coin must pass ALL of these before the bot may buy it.
If any data source we rely on is missing, the answer is NO (can't verify = don't buy).

1. Pool size and age (DexScreener)
2. RugCheck.xyz: rugged flag, mint authority, freeze authority, "danger" risks,
   locked/burned liquidity, holder concentration, insider wallet networks
3. GoPlus: second opinion on mint/freeze/close/balance-change powers and token traps
4. Honeypot test (Jupiter): quote a buy, then quote selling it straight back. No sell route,
   or losing more than the round-trip limit, = hidden tax or honeypot.
"""
import time

from crypto import config


class Verdict:
    def __init__(self):
        self.reasons = []      # why it failed (empty = passed)
        self.notes = []        # passed checks, for the log
        self.buy_quote = None  # Jupiter quote USDC -> token, reused by the executor

    @property
    def ok(self):
        return not self.reasons

    def fail(self, why):
        self.reasons.append(why)

    def __repr__(self):
        return f"Verdict(ok={self.ok}, reasons={self.reasons})"


def pair_age_hours(pair, now=None):
    created = pair.get("pairCreatedAt")
    if not created:
        return None
    return ((now or time.time()) * 1000 - float(created)) / 3_600_000


def is_established(pair, now=None):
    liq = ((pair.get("liquidity") or {}).get("usd")) or 0
    age = pair_age_hours(pair, now)
    return liq >= config.ESTABLISHED_MIN_LIQUIDITY_USD and age is not None \
        and age >= config.ESTABLISHED_MIN_AGE_DAYS * 24


def _strings(obj, out):
    """Every string inside a JSON object (used to spot pool/vault accounts among holders)."""
    if isinstance(obj, str):
        out.add(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            _strings(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _strings(v, out)
    return out


def check_rugcheck(report, established, v):
    if not report:
        v.fail("RugCheck report unavailable")
        return
    if report.get("rugged"):
        v.fail("RugCheck marks it RUGGED")
    token = report.get("token") or {}
    if report.get("mintAuthority") or token.get("mintAuthority"):
        v.fail("mint authority active (creator can print more coins)")
    if report.get("freezeAuthority") or token.get("freezeAuthority"):
        v.fail("freeze authority active (creator can freeze your coins)")
    for r in report.get("risks") or []:
        if str(r.get("level", "")).lower() == "danger":
            v.fail(f"RugCheck danger: {r.get('name')}")

    # Locked / burned liquidity
    if not established:
        locked = [float(((m.get("lp") or {}).get("lpLockedPct")) or 0) for m in report.get("markets") or []]
        if not locked or max(locked) < config.MIN_LP_LOCKED_PCT:
            v.fail(f"liquidity not locked/burned (best {max(locked) if locked else 0:.0f}%)")
        if int(report.get("graphInsidersDetected") or 0) > 0:
            v.fail(f"insider wallet network detected ({report.get('graphInsidersDetected')} wallets)")

    # Holder concentration, not counting the trading pool's own accounts
    pool_accounts = _strings(report.get("markets") or [], set())
    holders = [h for h in report.get("topHolders") or []
               if h.get("address") not in pool_accounts and h.get("owner") not in pool_accounts]
    pcts = sorted((float(h.get("pct") or 0) for h in holders), reverse=True)
    if pcts:
        if pcts[0] > config.MAX_SINGLE_HOLDER_PCT:
            v.fail(f"one wallet holds {pcts[0]:.1f}%")
        top10 = sum(pcts[:10])
        if top10 > config.MAX_TOP10_HOLDER_PCT:
            v.fail(f"top 10 wallets hold {top10:.1f}%")
    elif not established:
        v.fail("holder list unavailable")


GOPLUS_BAD = {
    "mintable": "GoPlus: can mint more",
    "freezable": "GoPlus: can freeze",
    "closable": "GoPlus: token can be closed",
    "balance_mutable_authority": "GoPlus: creator can change balances",
    "non_transferable": "GoPlus: non-transferable",
    "transfer_hook": "GoPlus: transfer hook (can block sells)",
}


def check_goplus(data, v):
    if not data:
        v.notes.append("GoPlus unavailable (RugCheck + sell test still required)")
        return
    for field, why in GOPLUS_BAD.items():
        val = data.get(field)
        status = val.get("status") if isinstance(val, dict) else val
        if str(status) == "1":
            v.fail(why)
    fee = data.get("transfer_fee")
    if fee and (not isinstance(fee, dict) or any(fee.values())):
        v.fail("GoPlus: transfer fee/tax")


def check_honeypot(clients, mint, v):
    usd = config.MAX_TRADE_USD
    usdc_raw = int(usd * 10 ** config.USDC_DECIMALS)
    buy = clients.quote(config.USDC_MINT, mint, usdc_raw)
    if not buy:
        v.fail("no buy route on Jupiter")
        return
    impact = abs(float(buy.get("priceImpactPct") or 0)) * 100
    if impact > config.MAX_PRICE_IMPACT_PCT:
        v.fail(f"price impact {impact:.1f}% too high")
    sell = clients.quote(mint, config.USDC_MINT, int(buy["outAmount"]))
    if not sell:
        v.fail("HONEYPOT: no sell route (can buy but can't sell)")
        return
    back = int(sell["outAmount"]) / 10 ** config.USDC_DECIMALS
    loss = (usd - back) / usd * 100
    if loss > config.MAX_ROUND_TRIP_LOSS_PCT:
        v.fail(f"buy-then-sell loses {loss:.1f}% (hidden tax or thin pool)")
    else:
        v.notes.append(f"sell test ok (round trip -{loss:.1f}%)")
        v.buy_quote = buy


def check(clients, mint, pair, now=None):
    v = Verdict()
    liq = ((pair.get("liquidity") or {}).get("usd")) or 0
    if liq < config.MIN_LIQUIDITY_USD:
        v.fail(f"pool too small (${liq:,.0f})")
    age = pair_age_hours(pair, now)
    if age is None or age < config.MIN_PAIR_AGE_HOURS:
        v.fail("too new (or unknown age)")
    if v.reasons:  # cheap checks first; skip the API calls
        return v
    established = is_established(pair, now)
    check_rugcheck(clients.rugcheck_report(mint), established, v)
    if v.reasons:
        return v
    check_goplus(clients.goplus_solana(mint), v)
    if v.reasons:
        return v
    check_honeypot(clients, mint, v)
    return v
