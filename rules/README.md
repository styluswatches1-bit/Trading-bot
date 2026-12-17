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
Added 2026-12-11 (plumbing only, no rule changed): each night the bot checks every stop is still working at Alpaca and
puts back one that was cancelled or expired (or sells at the open if the price already closed below it) · an exit
cancels the stop and waits before selling, and puts the stop back if the sale is refused · `SELL_ALL` works even when
positions don't match · one refused order no longer stops the run · a crash saves every order already sent, alerts,
and the state is still committed · every order has its own name at Alpaca, so a re-run can't send it twice · a run
GitHub starts after midnight still acts on the last close · the watchdog starts a nightly run GitHub dropped (after
9:30 PM Central, or until 8 AM) and alerts when a run fails.
Added 2026-12-12 (quant review; plumbing only, no rule changed; each makes the live bot do what the backtests assume):
no re-buy on the night a sleeve's stop sold it · once a buy fills, its stop moves to 8% below the price paid ·
a crossover from a night the bot never ran is bought on the next run (up to 5 trading days back, while the fast
average is still above the slow one) · daily prices from all US exchanges (SIP) instead of IEX only (if that request
fails, IEX prices and an ALERT with the reason) · the 3/6/12-month checks also compare the bot with SPY held at the
bot's own worst drop. See CHANGELOG.
Each nightly message has a **scorecard** (added 2026-12-08, reporting only): closed trades out of 50, wins and win rate,
average win vs. average loss, expectancy (the average closed trade, added 2026-12-10), worst drop from the peak.
Real money isn't discussed before 50 closed trades with a net gain.
Below it comes the **chart read** (added 2026-12-10, info only, `chartread/`): for QQQ, GLD, each sleeve's stock and SPY,
the AI trading course's reading of the daily chart: trend from swing highs and lows (daily and weekly), the nearest
support and resistance price tested 2+ times, MACD 3/10/16 and the 50-day average. No rule uses it; it is saved in
`state/state.json` (Flow screen) and `state/chart_reads.csv` so a review can later check it against what happened.
After the chart read comes **SEC filings (info only)** (added 2026-12-17, `filings/`): each new 8-K, 10-Q and 10-K of
AAPL, GLD and the ~10 biggest companies in QQQ and in XLI (`filings.STOCK`), with the form, a plain label for the 8-K's
items and the EDGAR link, each posted once (`state/filings_seen.json`, written after Discord took the message). It is fetched after every order of the night
was sent and no rule reads it; Wyatt chose info only on 2026-12-16 because no backtest shows filings improve the rules.
To pause/resume/sell everything, just tell Claude "pause the rules bot" / "resume" / "sell everything".

## Rule freeze (until 2027-03-08)
Agreed 2026-12-10: no new rules, rule tweaks or new `approved.json` for the stock bot or the crypto bot before the first
bot-vs-SPY check on **March 8, 2027**. Every change restarts the evidence (50 closed trades here, 30 for crypto), so
changing things every few days means never finding out if anything works. Still allowed: bug fixes, safety fixes
(pause, sell everything), reports and dashboards that don't change trades. Wyatt can lift the freeze any time by saying so.
**2026-12-11: Wyatt lifted it** ("make bots better", "I don't care about the rule"). No rule changed that day: no tested
change beats the current rules (`research/results/SCOREBOARD.md`), and an untested one would restart the evidence. Only
the safety fixes above went in.
Dec 10 additions from the AI trading course (chart read, scorecard numbers, TradingView indicator) are reporting only;
the stock bot's rules and `approved.json` did not change.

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
