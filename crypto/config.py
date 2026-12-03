"""All the bot's numbers in one place. Change a value here (or set the matching environment
variable / GitHub secret) to change how the bot behaves. Money amounts are US dollars."""
import os


def _num(name, default):
    v = os.environ.get(name, "")
    return float(v) if v.strip() else default


# ---- Mode -------------------------------------------------------------------------------
# "paper" = simulation with fake money and real live prices. Live trading is NOT built yet:
# the bot refuses to start in any other mode.
MODE = os.environ.get("CRYPTO_MODE", "paper").strip().lower()

# ---- Money limits (Risk agent) ----------------------------------------------------------
START_BALANCE_USD = _num("CRYPTO_START_BALANCE", 20.0)   # fake wallet size
MAX_TRADE_USD = _num("CRYPTO_MAX_TRADE_USD", 2.0)        # most money in any one coin
MAX_OPEN_POSITIONS = int(_num("CRYPTO_MAX_OPEN", 3))     # most coins held at once
DAILY_LOSS_LIMIT_USD = _num("CRYPTO_DAILY_LOSS", 5.0)    # no new buys for the rest of the day after this
KILL_SWITCH_EQUITY_USD = _num("CRYPTO_KILL_SWITCH", 10.0)  # wallet worth less than this = stop buying for good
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

# ---- How much work per run ----------------------------------------------------------------
MAX_RUG_CHECKS_PER_RUN = 10
MAX_NEWS_CHECKS_PER_RUN = 3
SUMMARY_HOUR_CENTRAL = 20    # daily Discord summary on the first run after 8 PM Central

# ---- Coins ----------------------------------------------------------------------------------
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDC_DECIMALS = 6
SOL_MINT = "So11111111111111111111111111111111111111112"
# Bigger coins the Scout always looks at, alongside whatever is trending.
WATCHLIST = [
    "DezXAZ8z7PeRBVQDeSLQs1GPWAHZqTKoPSnZq7hp9oM1",  # BONK
    "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",   # JUP
    "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",  # WIF
]
# Never trade these (stablecoins and SOL itself are not trades).
SKIP_MINTS = {USDC_MINT, SOL_MINT, "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}  # + USDT
