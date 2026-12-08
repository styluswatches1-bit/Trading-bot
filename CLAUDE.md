# CLAUDE.md — Trading-bot repo

Claude does NOT trade in this repo. Every bot here is plain Python run by GitHub Actions, on PAPER money.
Claude builds, tests and reviews them, and changes rules only with Wyatt's approval.

| Bot | Folder | Runs | Notes |
|---|---|---|---|
| Stock (rules) bot | `rules/` | `.github/workflows/rules-bot.yml`, weekdays 7:31 PM Central | See `rules/README.md`. Rules in `rules/signals.py`, what it trades in `rules/approved.json` |
| Crypto bot | `crypto/` | `crypto-bot.yml` | See `crypto/README.md` |
| VOID memecoin bot | `void/` | `void-bot.yml` | See `void/README.md` |
| Watchdog | `scripts/watchdog.py` | `watchdog.yml` | Alerts on Discord when a bot stops |

Research backtests may also run on GitHub: `.github/workflows/void-backtest-v4.yml` / `-v5.yml` run
`research/backtest_void_v4_point_in_time.py` / `research/backtest_void_v5_young_coins.py` when that file changes
(never trade, post results). `void-forward-v6.yml` re-runs the meme coin test on NEW days every Friday
4:17 PM Central (Wyatt asked Dec 8; `research/backtest_void_v6_forward.py`, log `research/results/void_forward_log.md`).
`crypto-backtest-c3.yml` ... `-c9.yml` do the same for the c3 ... c9 scripts. `rules-backtest-v9.yml` runs the stock bot's
v9 backtest the same way (results `research/results/rules_v9_results.md`; never changes `rules/approved.json`). Progress: `research/results/SCOREBOARD.md`. Overnight log:
`research/results/OVERNIGHT.md`.

`old-bot/` is the retired Claude agent stock bot (Leader/Researcher/Skeptic/Trader, Dec 2–7, 2026),
kept for reference only. Never run its routines or scripts, and never trade with it.

## Rules for any session working here
- Paper only. Never change `PAPER_URL` in `rules/broker.py`, never add live-trading code, never
  touch `.env`, keys or secrets. Never print or commit API keys.
- Never place, change or cancel orders yourself. Wyatt can ask to pause the rules bot (create
  `rules/PAUSE`), resume (delete it) or sell everything (create `rules/SELL_ALL`); commit and push to main.
  The VOID bot (`void/PAUSE`) and the crypto bot's memecoin wallet (`crypto/PAUSE`) have the same kind of pause switch
  (no new buys; they keep watching and selling). Both paused since 2026-12-08.
- `rules/signals.py` is the single rules file. After editing it, run `python -m rules.sync_signals`
  so the Colab backtest stays identical, then `python3 -m unittest discover -s tests`.
- `rules/approved.json` changes only from a passing v9 backtest that Wyatt sent, and only when he asks.
- Work on `main`; push with `git pull --rebase origin main && git push origin HEAD:main`.
