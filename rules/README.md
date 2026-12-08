# Rules bot (rules-first system, from the "ALPHA" course plan, Dec 7, 2026)

The stock bot (replaced the Claude agent team on Dec 7, 2026; that bot is archived in `old-bot/`).
**Rules make every trade; Claude only builds, tests and reviews them.** Plain Python, run by GitHub Actions once each weekday evening after the close.
Orders fill at the next morning's open. It must be the only thing trading Wyatt's Alpaca paper account.

| Piece | File | Job |
|---|---|---|
| Rules file | `signals.py` | Core switch, dip buy, breakout, 20/50 moving-average crossover, exits. The backtest carries an exact copy (a test checks) |
| Backtest | `../research/backtest_v9_rules_first.py` | Self-checks the backtester, asset study, core, sleeve funnel, account, ONE locked test |
| Approved rules | `approved.json` | Pasted from a passing v9 run. Missing/failed/synthetic = the bot does nothing |
| Bot | `bot.py`, `broker.py` | Core up to 70% (engine above 200-day, else safe asset; smaller while that asset is jumpier than usual, see CHANGELOG Dec 8) + up to 3 sleeves x 10%. No borrowing |
| AI layer | `FED-SHADOW.md` | Claude makes one call per Fed statement, saved but NOT traded (shadow) |
| Reviews | `REVIEW.md` | Weekly checks, monthly sleeve check, quarterly re-pick (Wyatt approves) |

## Safety (can only make it do less)
`rules/PAUSE` (no new buys; exits/stops still work) · `rules/SELL_ALL` (sell everything, then pause) ·
>5% down in a day = auto-PAUSE + alert · >3% down = no new sleeve buys that night ·
equity under $90k-equivalent (10% below start) = PAUSE · positions it didn't place = it stops trading ·
every sleeve buy has an 8% stop held at Alpaca (10% sleeve x 8% stop = under 1% of the account at risk per trade) ·
paper URL hard-coded.
Each nightly message ends with a **scorecard** (added 2026-12-08, reporting only): closed trades out of 50, wins,
average win vs. average loss, worst drop from the peak. Real money isn't discussed before 50 closed trades with a net gain.
To pause/resume/sell everything, just tell Claude "pause the rules bot" / "resume" / "sell everything".

## Setup (Wyatt)
1. GitHub repo → Settings → Secrets and variables → Actions → New repository secret: add
   `ALPACA_API_KEY` and `ALPACA_SECRET_KEY` (your existing paper account's keys, from Alpaca's
   dashboard; regenerate them there if you don't have them saved). `DISCORD_WEBHOOK_URL` is already there.
2. The v9 backtest runs on GitHub by itself (Actions -> **rules-backtest-v9**, results in
   `research/results/rules_v9_results.md` + Discord), or paste it into Colab. Ask Claude to use the results. If everything passes, Claude saves the APPROVED
   JSON as `rules/approved.json`.
3. Actions tab → **rules-bot** → Run workflow once to test (it does nothing until steps 1–2 are done).

## Where to look
`state/runs.log` (one line per night) · `state/trades.csv` · `state/state.json` · Discord.
