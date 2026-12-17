# CLAUDE.md — Trading-bot repo

Claude does NOT trade in this repo. Every bot here is plain Python run by GitHub Actions, on PAPER money.
Claude builds, tests and reviews them, and changes rules only with Wyatt's approval.

| Bot | Folder | Runs | Notes |
|---|---|---|---|
| Stock (rules) bot | `rules/` | `.github/workflows/rules-bot.yml`, weekdays 7:31 PM Central | See `rules/README.md`. Rules in `rules/signals.py`, what it trades in `rules/approved.json` |
| Crypto bot | `crypto/` | `crypto-bot.yml`, hourly | BTC/ETH/SOL paper wallets (trend, breakout, 50-day, hold, 20-coin basket). See `crypto/README.md` |
| Watchdog | `scripts/watchdog.py` | `watchdog.yml` | Alerts on Discord when a bot stops or a stock run fails; restarts a stalled crypto bot and a nightly stock run GitHub dropped |
| Chart read (INFO ONLY, NOT a rule) | `chartread/` | called by both bots | The AI trading course's chart analysis (swing trend daily/weekly, support/resistance zones, MACD 3/10/16, 50-day average), added 2026-12-10. Shown in Discord and on the Flow screen, logged to `*/state/chart_reads.csv`. No rule reads it; pure Python (the crypto job only installs requests) |
| SEC filings (INFO ONLY, NOT a rule) | `filings/` | called by both bots and `spacex/` | Added 2026-12-17; Wyatt chose info only on Dec 16 (no backtest shows filings improve the rules). New 8-K/10-Q/10-K filings from SEC EDGAR (`data.sec.gov/submissions`, User-Agent "WB Capital Trading-bot wyattboening@gmail.com", under 10 requests a second, 60 s budget, dropped after 90 s, never raises). Stock bot: block after the chart read, fetched after every order (`filings.STOCK`: AAPL, GLD, QQQ and XLI top 10 as of 2026-12-15; refresh now and then), `rules/state/filings_seen.json`. Crypto bot: in the daily summary (COIN, HOOD, MSTR), `crypto/state/filings_seen.json`. 8-K labels = Brain 3D's LABELS/PRIORITY. Each filing posted once: remembered only after Discord took the message (`filings.prepare` then `posted()`; `rules.bot.discord` and `crypto.clients.notify` return True/False since Dec 17). Tests `tests/test_filings.py` and `tests/test_filings_bots.py` are kept OUT of the bots' pre-run test steps on purpose: a filings problem must never stop a bot |
| SpaceX watcher (INFO ONLY: no orders, no wallet) | `spacex/` | `spacex-watch.yml`, weekdays 4:47 PM Central | Added 2026-12-17. Posts SPCX's new SEC filings (8-K, 10-Q, 10-K, Form 4, 144, S-1/S-3/424B, 13D/13G; CIK 1181412) and its daily close and % change (Alpaca market data only, never its trading API) to the stock bot's Discord channel with the stock bot's webhook secret. Each run is one Discord message (at most 1,900 characters). State `spacex/state/state.json`, saved only after Discord took the post. SPCX is left out of `filings.STOCK` so a filing never posts twice there. See `spacex/README.md` |
| TradingView indicator (INFO ONLY) | `tradingview/` | Wyatt pastes it into TradingView | Draws the bots' own buy/sell points. `tests/test_tradingview.py` checks its numbers against the live rules: update the .pine file whenever a rule changes |
| Options-flow research (NOT a bot) | `flow/` | not scheduled (its GitHub job was removed Dec 10) | Homemade "Flow Bot" idea from Wyatt's TikTok, Dec 8. Rules in `flow/signals.py`; backtest `research/backtest_f1_options_flow.py`; results `research/results/flow_f1_results.md`. **f1 FAILED Dec 8** (lost money, no better than random calls): no options bot. No trading code exists; don't re-tune f1 after seeing results |

Flow screen (Flow Bot-style dashboard, Dec 8): `docs/flow.html` (GitHub Pages, linked from the War Room). Since Dec 10 it shows
only the live Stock and Crypto tabs and opens on Stock (Wyatt wanted the Flow look for his bots, not the failed f1 replay;
the replay still loads with `?replay=<file>`). It reads `rules/state/dashboard.json` written by
`rules/dashboard_export.py`, `crypto/state/dashboard.json`, and the f1 replay `research/results/flow_f1_replay.json`).
Local test: serve the repo root, open `/docs/flow.html?src=local` (add `&replay=<file>` to replay a fake-data run).

War Room (`docs/index.html`, the GitHub Pages home page, arcade "fight" look): since Dec 11 it reads the same two
dashboard files, playing each trade, the stock bot's nightly check and each crypto daily close. Before that it read the
deleted meme-coin bot's `warroom/live/crypto.json` and the retired agent bot's trade log, both frozen on Dec 8. That
old feed (`warroom/feed.py` and its test) was deleted on Dec 11 with Wyatt's OK; it is in git history. Local test:
`/docs/index.html?src=local`.
`tests/test_warroom_page.py` checks the dashboard fields it reads (a new crypto wallet needs a fighter in `ROOMS.crypto`).

The VOID meme coin bot was DELETED on 2026-12-08 at Wyatt's request (every rule tested lost money); its code is in
git history before that date. Don't rebuild it unless he asks. The crypto bot's own memecoin wallet (Solana coin
scouting, rug checks) was removed the same day for the same reason; it is in git history too.
The finished research backtests' GitHub jobs (crypto c3–c9, flow f1, rules v9–v11) were removed on 2026-12-10 to tidy
the repo; the scripts are still in `research/` and the old workflow files are in git history if one needs re-running.
Results: `research/results/` (stock v9 in `rules_v9_results.md`; never changes `rules/approved.json`). Progress: `research/results/SCOREBOARD.md`. Overnight log:
`research/results/OVERNIGHT.md`.
Stock coin-flip tests (Dec 15, research only): `research/backtest_v14_coin_flip.py` to `backtest_v21_size_menu.py`
(jobs `rules-backtest-v14`..`v21`, run only when their script changes; results `research/results/rules_v14..v21_results.md`,
summary in SCOREBOARD.md). Every clean stretch of history within reach is now used (live assets 2006-11, S&P 500
1928-2005, Japan/Germany/UK/Hong Kong to 2011, 11 more country indexes 1995-now in v20): don't run new stock-rule
timing tests on them again; use the paper trial. v21 is a size menu (no timing change) for the real-money decision.
Crypto luck check (info only, added 2026-12-12): `research/forward_check_crypto.py`, run Fridays by
`crypto-forward-check.yml` (Kraken can't be reached from Claude's own workspace; offline: `--fake`), writes
`research/results/crypto_forward_check.md`: did each live wallet's timing beat random timing so far.

`old-bot/` is the retired Claude agent stock bot (Leader/Researcher/Skeptic/Trader, Dec 2–7, 2026),
kept for reference only. Never run its routines or scripts, and never trade with it.

## Rules for any session working here
- Paper only. Never change `PAPER_URL` in `rules/broker.py`, never add live-trading code, never
  touch `.env`, keys or secrets. Never print or commit API keys.
- `.claude/skills/ccxt-python/` (added 2026-12-12 at Wyatt's request) is CCXT's official Python how-to for crypto
  exchanges (prices, balances, orders). Reference only: it never overrides the paper-only rule above.
- Never place, change or cancel orders yourself. Wyatt can ask to pause the rules bot (create
  `rules/PAUSE`), resume (delete it) or sell everything (create `rules/SELL_ALL`); commit and push to main.
- `rules/signals.py` is the single rules file. After editing it, run `python -m rules.sync_signals`
  so the Colab backtest stays identical, then `python3 -m unittest discover -s tests`.
- The crypto rules have separate copies in `crypto/trend.py` (live) and the `research/backtest_c*.py` scripts. After
  editing any of them, run `python3 -m unittest tests.test_crypto_parity` (needs pandas): it fails if the live wallets
  and the backtests stop making the same decision on every day (added 2026-12-12, quant review).
- `rules/approved.json` changes only from a passing v9 backtest that Wyatt sent, and only when he asks.
- RULE FREEZE until 2027-03-08 (Wyatt, 2026-12-10): no new or tweaked trading rules, wallets or `approved.json`
  for either bot. Bug fixes, safety fixes and reporting-only changes are fine. If Wyatt asks for a rule change, remind
  him of the freeze in one line; if he still wants it, he's lifting it, so go ahead.
  One exception so far (2026-12-10, after the reminder Wyatt said "add everything you see fit regardless if it messes
  with code"): the crypto bot's 50-day wallet, a separate side-by-side test of the AI trading course's rule. It changes
  no existing wallet or stock rule, so their evidence keeps counting.
  2026-12-11: Wyatt asked to "make bots better", said changing trading rules is fine, and after the reminder said "I
  don't care about the rule": the freeze is lifted. No rule changed that day: no tested change beats the current rules
  (`research/results/SCOREBOARD.md`) and an untested one would restart the evidence, so only safety and plumbing fixes
  went in (`rules/CHANGELOG.md`). Claude's advice: change a rule only when a backtest shows it is better.
- Work on `main`; push with `git pull --rebase origin main && git push origin HEAD:main`.
