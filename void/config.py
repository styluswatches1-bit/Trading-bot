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
# Extra coin lists (GeckoTerminal trending + top volume, RugCheck trending, Jupiter organic score; see
# crypto/config.py). Turned on 2026-12-05. Re-fetched on every 2-minute coin scan since 2026-12-05
# (owner's choice; was every 10 min). Both bots together ask GeckoTerminal about 2 times a minute,
# well under its free limit of ~30. Up to EXTRA_MAX extra coins are added to the DexScreener list.
USE_EXTRA_SOURCES = True
EXTRA_SEC = 110                 # just under DISCOVER_SEC, so every scan gets fresh lists
EXTRA_MAX = 45

# The run loop: prices every 15 s, new coins every 2 minutes (same as the app). Each GitHub run loops
# for MAX_RUN_MIN minutes, then the workflow starts the next run right away.
REFRESH_SEC = 15
DISCOVER_SEC = 120
MAX_RUN_MIN = float(os.environ.get("VOID_MAX_RUN_MIN", "25") or 25)
SAVE_EVERY_SEC = 300

# Daily summary on Discord after 8 PM Central (the app used 8 PM on the computer's clock).
DAILY_HOUR = 20
TIMEZONE = "America/Chicago"

# Entry rule: "buy the dip" (switched 2026-12-05 after the backtest in void/BACKTEST.md). A coin qualifies
# when its 5-minute price change is between -minDip% and -maxDip% (a 10% to 25% drop), plus the same
# safety checks as before. The old rule (5m rise +6% to +25%, more buyers than sellers) is retired.
# dip-v2 (2026-12-05, owner's request): adds a FALLING KNIFE check. The dip alone isn't enough: the coin
# must have stopped falling, i.e. its price is at least `bounce`% above its lowest price of the last
# `knifeMin` minutes and didn't drop on the latest 15-second check. Needs ~4 price checks (about a minute)
# of history, so the first minute of each run only watches. Not backtested (the backtest data has no
# 15-second prices); dip-v1 trades stay in the log for comparison.
STRATEGY = "dip-v2"
RULES = {
    "size": 50, "maxPos": 4, "minScore": 78, "minLiq": 30000, "minAge": 60, "minDip": 10, "maxDip": 25,
    "tp": 40, "sl": 20, "maxHold": 120, "cool": 60, "bounce": 1.5, "knifeMin": 3,
}
# Allowed range for each rule when an approved change (rule_changes.json) sets it. A value outside its
# range is ignored and reported, so a typo like "sl": 0.5 or "size": 1000 can't reach the bot.
RULE_LIMITS = {
    "size": (5, 100), "maxPos": (1, 10), "minScore": (50, 100), "minLiq": (10000, 10000000),
    "minAge": (10, 100000), "minDip": (1, 50), "maxDip": (2, 80), "tp": (5, 500), "sl": (3, 50),
    "maxHold": (10, 2880), "cool": (1, 10080), "bounce": (0.1, 20), "knifeMin": (1, 30),
}
WHOLE_NUMBER_RULES = ("maxPos", "knifeMin")
DIP_TEXT = "buy the dip: 5m change between -10% and -25%, and only once it stops falling (+1.5% off its 3-min low)"
KNIFE_POINTS = 4                 # price checks needed before the falling-knife check can pass
LABELS = {
    "size": "Buy size ($)", "maxPos": "Max open positions", "minScore": "Min safety score",
    "minLiq": "Min liquidity ($)", "minAge": "Min pair age (min)", "minDip": "Min 5m dip (%)",
    "maxDip": "Max 5m dip (%)", "tp": "Take profit (%)", "sl": "Stop loss (%)",
    "maxHold": "Max hold (min)", "cool": "Re-buy cooldown (min)",
    "bounce": "Bounce off the low needed (%)", "knifeMin": "Low lookback (min)",
}

# Learning (same as the app): every 20 closed bot trades, test making one entry rule a step stricter.
# LEARNING = True: turned back ON by Wyatt on 2026-12-05 (it was OFF at the start of the dip-rule test).
# This is the one switch: on every run the state file's learn.on is set to match it.
LEARNING = True
REVIEW = 20
MIN_SKIPPED = 5
TUNE = [
    ("minScore", "safety score", lambda v: min(95, v + 5), "score"),
    ("minLiq", "liquidity", lambda v: round(v * 1.5), "liq"),
    ("minAge", "pair age (min)", lambda v: v + 30, "age"),
]

LOG_KEEP = 400                   # trade log entries kept in the state file
