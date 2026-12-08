# VOID bot (24/7 memecoin paper trader)

The VOID Trader app's bot, moved to GitHub so it runs around the clock instead of only while the app
is open. **Paper only:** a fake $1,000, no wallet, no real trades.

- **Entry rule: buy the dip** (since 2026-12-05, `void/config.py`; why: `void/BACKTEST.md`): buys a coin
  when its 5-minute price change is between -10% and -25%, with the same safety checks as before:
  safety score 78+, not "do not buy", $30K+ pool, pair 60+ minutes old, fresh price. $50 buys, up to 4
  coins, 60-minute re-buy cooldown counted from the last buy or sell. (Old rule, retired: 5m rise +6% to +25% and more buyers than sellers.)
  Note: the safety score itself still gives +5 for more buyers and -10 when sellers outnumber buyers
  1.5 to 1, so a heavy sell-off can still fail the 78 score.
- **Falling knife check (dip-v2, since 2026-12-05, owner's request):** a dip only qualifies once it has
  stopped falling: price at least 1.5% above its lowest price of the last 3 minutes, and not lower than on
  the previous 15-second check (`bounce` / `knifeMin` in `void/config.py`). The first minute of each run only
  collects prices. Skips show up as "still falling" / "waiting for price history". Backtested 2026-12-07
  (v3, 1-minute prices, see `void/BACKTEST.md`): no rule passed. dip-v1 trades stay in the log (tagged `dip-v1`) for comparison.
- **Exits, unchanged:** +40% take profit, -20% stop loss (on value after fees), after 120 minutes, or if
  the coin turns unsafe. 1% fee each way plus a price-impact charge for small pools, like the app.
- **Learning is ON** (`LEARNING = True` in `void/config.py`; Wyatt turned it back on 2026-12-05). Every 20
  closed bot trades it tests making one entry rule a step stricter, then grades that change after 20 more.
  `LEARNING` is the one switch: each run sets `learn.on` in `state.json` to match it.
  Recheck: re-run `research/backtest_void_v3_live_like.py` on fresh prices around 2027-01-05 (rules may have moved by then).
- **Switch-over:** the first run on the new code resets `rules` in `state.json` to the dip rules, turns
  learning off, and saves `strategyStart` (time, cash, open coins). Cash and open coins are kept. Every
  buy and sell carries `rule` (`dip-v1`, or `momentum` for coins bought under the old rule).
- **How it runs:** `.github/workflows/void-bot.yml`. Each run checks prices every 15 seconds and new
  coins every 2 minutes for ~25 minutes, saves `void/state/state.json`, then starts the next run.
  A backup timer restarts the chain if it ever stops. It only runs while the repo is public.
- **Discord:** add the secret `VOID_DISCORD_WEBHOOK_URL` (repo Settings -> Secrets and variables ->
  Actions) for buy/sell, problem and 8 PM daily-summary messages (the summary names the dip rule).
- **Viewer:** the VOID Trader app reads `void/state/state.json` from this repo and shows it.
- **Weekly review (Friday evening):** a Claude scheduled task follows `void/REVIEW.md`. It writes the
  lessons to `void/LESSONS.md`, puts suggestions on the monitor app for Wyatt to approve, and leaves a
  report in `void/state/outbox.md`, which the bot posts in Discord at its next run and then deletes.
- **Approved rule changes:** `void/rule_changes.json` = `{"id": "...", "rules": {"minDip": 12}}`. The bot
  applies each id once at the start of a run and posts it in Discord. Avoid changing rules during the
  dip-rule test unless it is a safety fix.
- Tests: `python -m unittest tests.test_void`.

The rules started fresh on 2026-12-04 at the app's defaults; anything the app learned on the
Chromebook stays there.


## Pause switch (added 2026-12-08)
While the file `void/PAUSE` exists the bot makes **no new buys**, but keeps watching coins, re-checking RugCheck,
selling anything it holds (stop loss, take profit, max hold, unsafe) and saving its state. Discord gets one message
when it pauses and one when it resumes; each run's line in `state/runs.log` ends with "PAUSED". To resume, delete
`void/PAUSE` (or ask Claude). **Paused since 2026-12-08** (Wyatt OK'd): the dip rule lost money in every realistic
test and on paper; the Friday forward test (`research/backtest_void_v6_forward.py`) decides if a rule earns a comeback.
