# VOID bot (24/7 memecoin paper trader)

The VOID Trader app's bot, moved to GitHub so it runs around the clock instead of only while the app
is open. **Paper only:** a fake $1,000, no wallet, no real trades.

- **Same rules as the app** (`void/config.py`): $50 buys, up to 4 coins, safety score 78+, $30K+ pool,
  pair 60+ minutes old, 5-minute rise between +6% and +25%, more buyers than sellers.
  Sells at +40% take profit, -20% stop loss, after 120 minutes, or if the coin turns unsafe.
  1% fee each way plus a price-impact charge for small pools, like the app.
- **Same learning:** every 20 closed trades it tests making one entry rule stricter and keeps the
  change only if the losing trades would have been skipped; it grades each change after 20 more.
- **How it runs:** `.github/workflows/void-bot.yml`. Each run checks prices every 15 seconds and new
  coins every 2 minutes for ~25 minutes, saves `void/state/state.json`, then starts the next run.
  A backup timer restarts the chain if it ever stops. It only runs while the repo is public.
- **Discord:** add the secret `VOID_DISCORD_WEBHOOK_URL` (repo Settings -> Secrets and variables ->
  Actions) for buy/sell, learning, problem and 8 PM daily-summary messages.
- **Viewer:** the VOID Trader app reads `void/state/state.json` from this repo and shows it.
- **Weekly review (Friday evening):** a Claude scheduled task follows `void/REVIEW.md`. It writes the
  lessons to `void/LESSONS.md`, puts suggestions on the monitor app for Wyatt to approve, and leaves a
  report in `void/state/outbox.md`, which the bot posts in Discord at its next run and then deletes.
- **Approved rule changes:** `void/rule_changes.json` = `{"id": "...", "rules": {"minM5": 4}}`. The bot
  applies each id once at the start of a run and posts it in Discord; its own learning keeps working after.
- Tests: `python -m unittest tests.test_void`.

The rules started fresh on 2026-12-04 at the app's defaults; anything the app learned on the
Chromebook stays there.
