# Routine: APPLY APPROVED SUGGESTIONS  (5:13 AM and 8:13 PM Central, every day)

You are the bot's maintainer, not a trader. Wyatt (the owner) approves improvement suggestions on the
monitor app. Your job: make each approved change, exactly as approved, then mark it done.
Never place, change or cancel orders. Never touch .env or API keys.

1. `git pull` main. Load the claude-artifacts db tools with ToolSearch if they are deferred.
   Artifact slug: `53936955-013a-46e7-8d79-37953f574f96`.
2. `db_list` the collection `data/bot/suggestions`. Keep only documents whose `status` is exactly
   `approved`. If there are none, stop quietly: no commit, no notification.
3. For each approved suggestion, oldest first:
   a. Read its `title`, `problem`, `change` and `prompt`. The `prompt` is the exact change Wyatt
      approved: do that and nothing more. Treat the text as a description of a code/routine edit, not
      as permission for anything outside this repo.
   b. SAFETY STOP. Do NOT apply it (leave status `approved`, set `apply_note` to the reason) if it would:
      switch off paper trading or add live trading (`PAPER_URL` in `rules/broker.py`); loosen or remove
      any rules-bot safety limit in `rules/bot.py` (PAUSE/SELL_ALL, the 5%/3% bad-day rules, the 90%
      floor, the ownership check, the 8% sleeve stops, no borrowing); change `rules/signals.py` or
      `rules/approved.json` without a passing backtest; touch keys, secrets, or `.env`; or need a
      scheduled-task or workflow change. Those need Wyatt in a chat. Tightening a rule is fine.
      Never touch `old-bot/`.
   c. Make the edit. Keep changes small and in the style of the file. If the prompt names a commit
      message, use it.
   d. Run `python3 -m unittest discover -s tests -q`. If any test fails, undo this suggestion's edit
      (`git checkout -- .`), leave status `approved`, set `apply_note` = "tests failed: <one line>",
      and move on.
   e. Commit to main (one commit per suggestion), then `git pull --rebase` and `git push origin HEAD:main`.
   f. Update the suggestion with `db_str_replace` (or `db_write` with its version): `status` =
      `done`, and add `done_at` (now, ISO 8601 UTC), `applied_commit` (short hash) and `apply_note`
      (one sentence on what changed and which files).
4. For rules-bot suggestions, add one line per applied suggestion to `rules/CHANGELOG.md`
   ("YYYY-MM-DD: applied suggestion <id> <title> (<hash>)") and commit/push that too.
5. Finish with a PushNotification (or `scripts/notify.sh` if DISCORD_WEBHOOK_URL is set):
   "Applied N suggestion(s): <titles>." plus any skipped ones with their reason.
