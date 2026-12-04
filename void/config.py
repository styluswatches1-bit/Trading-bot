"""VOID bot settings. The rules, safety score and learning are copied from the VOID Trader app
(styluswatches1-bit/void-trader, index.html) so the 24/7 bot behaves like the app's bot did."""
import os

MODE = os.environ.get("VOID_MODE", "paper").strip().lower()   # only "paper" exists: no wallet, no real money

START_CASH = 1000.0
FEE = 0.01                      # 1% per buy and per sell, as in the app
STALE_SEC = 45                  # never act on a price older than this
RUG_RECHECK_SEC = 30 * 60       # re-ask RugCheck about a coin every 30 minutes
RUG_RETRY_SEC = 5 * 60          # after a failed RugCheck answer, retry after 5 minutes
RUG_SPACING_SEC = 1.3           # pause between RugCheck calls
MAX_DISCOVERED = 45

# The run loop: prices every 15 s, new coins every 2 minutes (same as the app). Each GitHub run loops
# for MAX_RUN_MIN minutes, then the workflow starts the next run right away.
REFRESH_SEC = 15
DISCOVER_SEC = 120
MAX_RUN_MIN = float(os.environ.get("VOID_MAX_RUN_MIN", "25") or 25)
SAVE_EVERY_SEC = 300

# Daily summary on Discord after 8 PM Central (the app used 8 PM on the computer's clock).
DAILY_HOUR = 20
TIMEZONE = "America/Chicago"

# The app's bot rules and their starting values. Learning can only raise the four entry rules in TUNE.
RULES = {
    "size": 50, "maxPos": 4, "minScore": 78, "minLiq": 30000, "minAge": 60, "minM5": 6, "maxM5": 25,
    "tp": 40, "sl": 20, "maxHold": 120, "cool": 60,
}
LABELS = {
    "size": "Buy size ($)", "maxPos": "Max open positions", "minScore": "Min safety score",
    "minLiq": "Min liquidity ($)", "minAge": "Min pair age (min)", "minM5": "Min 5m change (%)",
    "maxM5": "Max 5m change (%)", "tp": "Take profit (%)", "sl": "Stop loss (%)",
    "maxHold": "Max hold (min)", "cool": "Re-buy cooldown (min)",
}

# Learning (same as the app): every 20 closed bot trades, test making one entry rule a step stricter.
REVIEW = 20
MIN_SKIPPED = 5
TUNE = [
    ("minScore", "safety score", lambda v: min(95, v + 5), "score"),
    ("minLiq", "liquidity", lambda v: round(v * 1.5), "liq"),
    ("minAge", "pair age (min)", lambda v: v + 30, "age"),
    ("minM5", "5m momentum (%)", lambda v: v + 1, "m5"),
]

LOG_KEEP = 400                   # trade log entries kept in the state file
