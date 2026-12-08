# Rules bot (rules-first system, from the "ALPHA" course plan, Dec 7, 2026)

A separate bot from the Claude stock team. **Rules make every trade; Claude only builds, tests and
reviews them.** Plain Python, run by GitHub Actions once each weekday evening after the close.
Orders fill at the next morning's open. It trades its **own second Alpaca paper account**.

| Piece | File | Job |
|---|---|---|
| Rules file | `signals.py` | Core switch, dip buy, breakout, exits. The backtest carries an exact copy (a test checks) |
| Backtest | `../research/backtest_v9_rules_first.py` | Self-checks the backtester, asset study, core, sleeve funnel, account, ONE locked test |
| Approved rules | `approved.json` | Pasted from a passing v9 run. Missing/failed/synthetic = the bot does nothing |
| Bot | `bot.py`, `broker.py` | Core 70% (engine above 200-day, else safe asset) + up to 3 sleeves x 10%. No borrowing |
| AI layer | `FED-SHADOW.md` | Claude makes one call per Fed statement, saved but NOT traded (shadow) |
| Reviews | `REVIEW.md` | Weekly checks, monthly sleeve check, quarterly re-pick (Wyatt approves) |

## Safety (can only make it do less)
`rules/PAUSE` (no new buys; exits/stops still work) · `rules/SELL_ALL` (sell everything, then pause) ·
>5% down in a day = auto-PAUSE + alert · >3% down = no new sleeve buys that night ·
equity under $90k-equivalent (10% below start) = PAUSE · positions it didn't place = it stops trading ·
every sleeve buy has an 8% stop held at Alpaca · paper URL hard-coded.
To pause/resume/sell everything, just tell Claude "pause the rules bot" / "resume" / "sell everything".

## Setup (Wyatt)
1. **Second paper account:** in Alpaca, open the account menu (top left) → create a new paper
   account → generate its API keys. Don't reuse the stock team's keys.
2. GitHub repo → Settings → Secrets and variables → Actions → add `RULES_ALPACA_API_KEY` and
   `RULES_ALPACA_SECRET_KEY` (the new keys). `DISCORD_WEBHOOK_URL` is already there.
3. Open Google Colab, paste `research/backtest_v9_rules_first.py` into one cell, Run (~5 min),
   and send Claude the RESULTS TO PASTE block. If everything passes, Claude saves the APPROVED
   JSON as `rules/approved.json`.
4. Actions tab → **rules-bot** → Run workflow once to test (it does nothing until steps 1–3 are done).

## Where to look
`state/runs.log` (one line per night) · `state/trades.csv` · `state/state.json` · Discord.
