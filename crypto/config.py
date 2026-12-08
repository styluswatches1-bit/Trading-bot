"""All the bot's numbers in one place. Change a value here (or set the matching environment
variable / GitHub secret) to change how the bot behaves. Money amounts are US dollars."""
import json
import os


def _num(name, default):
    v = os.environ.get(name, "")
    return float(v) if v.strip() else default


# Pause switch (added 2026-12-08, Wyatt OK'd): while the file crypto/PAUSE exists the main memecoin wallet makes NO new
# buys (like the kill switch). Selling held coins, watching, the trend wallet and the breakout wallet all keep running.
PAUSE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PAUSE")

# ---- Mode -------------------------------------------------------------------------------
# "paper" = simulation with fake money and real live prices. Live trading is NOT built yet:
# the bot refuses to start in any other mode.
MODE = os.environ.get("CRYPTO_MODE", "paper").strip().lower()

# ---- Money limits (Risk agent) ----------------------------------------------------------
START_BALANCE_USD = _num("CRYPTO_START_BALANCE", 20.0)   # fake wallet size
MAX_TRADE_USD = _num("CRYPTO_MAX_TRADE_USD", 2.0)        # most money in any one coin
MAX_OPEN_POSITIONS = int(_num("CRYPTO_MAX_OPEN", 5))     # most coins held at once
# 2026-12-08 (Wyatt asked, from TJR's risk-management video): daily loss limit $5 -> $1 (5% of the wallet) and
# kill switch $10 -> $17 (a 15% max drop from the $20 start, was 50%). "Live to trade another day."
DAILY_LOSS_LIMIT_USD = _num("CRYPTO_DAILY_LOSS", 1.0)    # no new buys for the rest of the day after this
KILL_SWITCH_EQUITY_USD = _num("CRYPTO_KILL_SWITCH", 17.0)  # wallet worth less than this = stop buying for good
# Losing-streak cooldown (2026-12-08, same video: no "revenge trading"): after this many losing trades in a
# row, no new buys for LOSS_STREAK_PAUSE_HOURS. A win resets the count.
LOSS_STREAK_LIMIT = int(_num("CRYPTO_LOSS_STREAK", 3))
LOSS_STREAK_PAUSE_HOURS = _num("CRYPTO_LOSS_STREAK_HOURS", 4)
COOLDOWN_HOURS = 24                                      # don't rebuy a coin within this long of selling it
FEE_USD_PER_SWAP = 0.02                                  # network + priority fee estimate per swap
SLIPPAGE_BPS = 300                                       # 3% slippage allowed on quotes

# ---- Rug Checker (every rule must pass, and missing data = no buy) ----------------------
MIN_LIQUIDITY_USD = 25_000          # money in the trading pool
MIN_PAIR_AGE_HOURS = 2              # most rugs happen in the first hours
MIN_LP_LOCKED_PCT = 80              # pool money must be locked or burned
MAX_TOP10_HOLDER_PCT = 35           # top 10 wallets (not counting the pool) may hold at most this
MAX_SINGLE_HOLDER_PCT = 15          # any one wallet (not counting the pool)
MAX_ROUND_TRIP_LOSS_PCT = 8         # buy-then-sell test: more loss than this = hidden tax / honeypot
MAX_PRICE_IMPACT_PCT = 2            # our order may not move the price more than this
# Big, long-lived coins: lots of liquidity and many liquidity providers, so the "locked
# liquidity" and "insider wallet" rules are skipped for them (they would wrongly reject JUP, BONK...).
ESTABLISHED_MIN_LIQUIDITY_USD = 1_000_000
ESTABLISHED_MIN_AGE_DAYS = 60

# ---- Signal agent -------------------------------------------------------------------------
MIN_VOLUME_H1_USD = 10_000
MIN_CHANGE_H1_PCT = 1.0      # needs to be going up
MAX_CHANGE_H1_PCT = 80.0     # but not already pumped (chasing tops)
MAX_CHANGE_H24_PCT = 300.0
MIN_CHANGE_M5_PCT = -3.0     # not dumping right now
MIN_BUY_SELL_RATIO = 1.2     # more buys than sells in the last hour

# ---- Exit agent ---------------------------------------------------------------------------
STOP_LOSS_PCT = 15           # sell if down 15%
TRAIL_START_PCT = 20         # once up 20%, start a trailing stop...
TRAIL_PCT = 12               # ...that sells if it falls 12% from its best value
TAKE_PROFIT_PCT = 60         # sell everything if up 60%
MAX_HOLD_HOURS = 48          # sell anything held longer than this
LIQUIDITY_DROP_EXIT_PCT = 40  # pool money dropped this much since we bought = possible rug, sell now
SELL_FAIL_WRITE_OFF = 3      # can't get a sell quote this many runs in a row = counted as lost

# ---- Watching held coins between runs ------------------------------------------------------
# While the bot holds a coin, each run stays open and re-checks the exits every WATCH_EVERY_SEC
# seconds (instead of only every 30 minutes), until just before the next run is due. Needs a PUBLIC
# repo (free GitHub run-time): the workflow turns it on by itself once the repo is public.
WATCH_EVERY_SEC = _num("CRYPTO_WATCH_EVERY", 30)
WATCH_MAX_MIN = _num("CRYPTO_WATCH_MAX_MIN", 0)    # minutes; 0 = off. The workflow sets 12 only when the repo is public
RUN_EVERY_MIN = 15                                  # runs start every 15 min (:00/:15/:30/:45 slots); was 30 until 2026-12-05
# Nonstop mode (2026-12-05, owner's choice): each GitHub run loops for LOOP_MAX_MIN minutes, scouting
# for new coins every SCOUT_EVERY_SEC and watching held coins every WATCH_EVERY_SEC in between, then
# the workflow starts the next run right away (like the VOID bot). 0 = off (one scout per run).
LOOP_MAX_MIN = _num("CRYPTO_LOOP_MIN", 0)          # the workflow sets 25 only when the repo is public
SCOUT_EVERY_SEC = _num("CRYPTO_SCOUT_EVERY", 120)  # new coins every 2 minutes
EXTRA_LISTS_EVERY_SEC = 110                         # extra free coin lists re-fetched on every 2-minute scout (was 10 min)
WATCH_END_BEFORE_SLOT_SEC = 120                     # stop this long before the next run slot
WATCH_RUG_EVERY = 10                                # RugCheck + pool size re-checked every 10th look

# ---- Server mode ------------------------------------------------------------------------
REJECT_CACHE_MIN = 30        # a coin the Rug Checker rejected isn't re-checked for this long
EQUITY_EVERY_MIN = 10        # wallet history point at most this often

# ---- How much work per run ----------------------------------------------------------------
MAX_RUG_CHECKS_PER_RUN = 10
MAX_NEWS_CHECKS_PER_RUN = 30  # second-opinion checks per GitHub run (shared by all scouts in a nonstop loop).
                              # Free GoPlus scan since 2026-12-05 (was 3 for the paid Perplexity key, which isn't set)
SUMMARY_HOUR_CENTRAL = 20    # daily Discord summary on the first run after 8 PM Central

# ---- Coins ----------------------------------------------------------------------------------
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDC_DECIMALS = 6
SOL_MINT = "So11111111111111111111111111111111111111112"
# Extra coin lists beyond DexScreener's boosts (turned on 2026-12-05 for both bots; VOID has its own switch
# in void/config.py). Each is free; a list that fails just adds nothing:
#   GeckoTerminal trending pools (2 pages) and top Solana pools by 24h volume - real trading activity
#   RugCheck trending - coins people are checking on RugCheck right now
#   Jupiter top organic score (1h) - Jupiter's "real, not bot-faked" trading ranking. Needs the free
#     JUPITER_API_KEY secret (portal.jup.ag); without it this list is skipped.
USE_EXTRA_SOURCES = True
GECKO_PAGES = 2                         # 20 pools per page
# Bigger coins the Scout always looks at, alongside whatever is trending.
WATCHLIST = [
    "DezXAZ8z7PeRBVQDeSLQs1GPWAHZqTKoPSnZq7hp9oM1",  # BONK
    "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",   # JUP
    "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",  # WIF
]
# Never trade these (stablecoins and SOL itself are not trades).
SKIP_MINTS = {USDC_MINT, SOL_MINT, "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}  # + USDT

# ---- Learning: settings the weekly review may tune -----------------------------------------
# The Friday review (crypto/REVIEW.md) can change ONLY these, and only inside these limits, by
# editing crypto/tuning.json. Any value outside the limits is pulled back inside them here, in code.
# Money limits, the rug checks (mint/freeze/honeypot/holders/locked liquidity) and paper mode are
# NOT on this list, so learning can never loosen them. Pool size and pool age can only get stricter.
TUNABLE = {
    "STOP_LOSS_PCT": (8, 25),
    "TRAIL_START_PCT": (10, 40),
    "TRAIL_PCT": (6, 20),
    "TAKE_PROFIT_PCT": (25, 150),
    "MAX_HOLD_HOURS": (6, 96),
    "LIQUIDITY_DROP_EXIT_PCT": (20, 50),
    "MIN_VOLUME_H1_USD": (5_000, 200_000),
    "MIN_CHANGE_H1_PCT": (0, 10),
    "MAX_CHANGE_H1_PCT": (20, 150),
    "MAX_CHANGE_H24_PCT": (50, 500),
    "MIN_CHANGE_M5_PCT": (-10, 0),
    "MIN_BUY_SELL_RATIO": (1.0, 2.5),
    "MIN_LIQUIDITY_USD": (25_000, 1_000_000),
    "MIN_PAIR_AGE_HOURS": (2, 168),
}
TUNING_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tuning.json")
DEFAULTS = {name: globals()[name] for name in TUNABLE}   # values before tuning, for the dashboard


def apply_tuning(path=TUNING_FILE):
    """Loads crypto/tuning.json {"values": {NAME: number}} and applies each value, clamped to its
    limits. Unknown names are ignored. Returns what was applied."""
    for name, val in DEFAULTS.items():   # start from the defaults, so a removed change is undone
        globals()[name] = val
    try:
        with open(path) as f:
            values = (json.load(f) or {}).get("values") or {}
    except (OSError, ValueError, AttributeError):
        return {}
    applied = {}
    for name, val in values.items():
        if name not in TUNABLE or isinstance(val, bool) or not isinstance(val, (int, float)):
            continue
        lo, hi = TUNABLE[name]
        val = min(max(float(val), lo), hi)
        globals()[name] = int(val) if name == "MAX_HOLD_HOURS" else val
        applied[name] = globals()[name]
    return applied


TUNING_APPLIED = apply_tuning()
