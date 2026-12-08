# Claude Trading Bot (paper trading)

Claude itself is the bot. Five scheduled jobs wake Claude up each trading day; it reads the rules
in `memory/`, checks your Alpaca paper account, trades (or holds), writes what it did, and saves.

Based on Nate Herk's YouTube video "How to Build a 24/7 AI Trading Bot with Claude" (Apr 2026).
Changes from the video: research uses Claude's built-in web search only, ClickUp is
optional (a Discord webhook works instead), and the broker script is locked to PAPER money.

## The team
| Agent | Job | Can place orders? |
|-------|-----|-------------------|
| Leader | runs each job, makes the final call, keeps the logs | no (tells the Trader) |
| Researcher | deep research: full articles, SEC filings, analysts, insider trades, Reddit/StockTwits/X sentiment; proposes ideas | no |
| Skeptic | starts from NO and hunts for a reason not to make each trade; its objections are logged, but it advises rather than blocks; audits the week on Fridays | no |
| Trader | places, adjusts and closes orders exactly as told, after re-checking the rules | yes |

The helper agents live in `.claude/agents/`. Each Friday the Skeptic audits the week, and lessons
go into `memory/LESSONS.md`, which every agent reads before working. A lesson becomes a rule change
only after it shows up 2 weeks in a row.

Trial plan: 2 weeks (10 trading sessions) of paper trading. Dec 2, 2026 is the $100,000 baseline only;
Day 1 is Thu Dec 3, Day 10 is Wed Dec 16, and the Fri Dec 18 review writes a "Trial verdict" for you in `memory/WEEKLY-REVIEW.md`. It will say whether 2 weeks is enough data
(it isn't) and recommend paper trading for at least 30 trading sessions before any real money.

## Schedule (Central time, weekdays)
| Time | Job | What it does |
|------|-----|--------------|
| 6:00 AM | pre-market | news + research, Skeptic review, Leader picks the trades (or HOLD) |
| 8:30 AM | market-open | runs the buy gate, buys, sets 10% trailing stops |
| 12:00 PM | midday | cuts losers at -7%, tightens stops on winners |
| 3:00 PM | daily-summary | P&L, green-day count, always sends you a message |
| 4:00 PM Fri | weekly-review | Skeptic audits the week, new lessons, grade vs the S&P 500 |

## Setup (about 30–45 min; easiest on a computer, but doable on a phone browser)

### 1. Alpaca paper account (free)
1. Sign up at alpaca.markets. Paper trading is on by default — no money needed.
2. In the dashboard, make sure you're on the **Paper** account, then generate **API keys**.
   Copy the Key ID and Secret somewhere safe. Never paste them into a chat or a file in the repo.

### 2. GitHub repo (the bot's memory)
1. Create a free account at github.com, then a **new private repository** named `claude-trading-bot`.
2. Upload all of these files (on github.com: "Add file" → "Upload files", drag the unzipped folder
   contents in, including the `.claude` folder and `.gitignore`).
   Hidden files: on a **Chromebook**, open the Files app → three-dot menu (top right) →
   **Show hidden files**. Mac: Cmd + Shift + . in Finder. Windows: View → Show → Hidden items.

### 3. Notifications (optional, pick one)
- Easiest: in a Discord server you own → channel settings → Integrations → Webhooks → copy URL.
  Use it as `DISCORD_WEBHOOK_URL`.
- Or ClickUp like the video: `CLICKUP_API_KEY`, `CLICKUP_WORKSPACE_ID`, `CLICKUP_CHANNEL_ID`.
- Or nothing: messages are saved to `memory/NOTIFICATIONS.md`.

### 4. Create the scheduled jobs in Claude Code (claude.ai/code)
1. Open Claude Code on the web, connect GitHub, and install the Claude GitHub App on the repo.
2. Create an environment with network access and these environment variables:
   `ALPACA_API_KEY`, `ALPACA_SECRET_KEY`, and optionally `DISCORD_WEBHOOK_URL`.
3. Create a scheduled routine for each file in `routines/`, using the cron line at the top of each
   file and the America/Chicago time zone. Paste the file's text as the prompt, word for word.
4. Turn on **"Allow unrestricted branch pushes"** for each routine, or saving fails silently.
5. Press **Run now** on pre-market first. Check that `memory/RESEARCH-LOG.md` got a new entry.
   Then add the other four.

### 5. First week
- Ask Claude to "seed the Day 0 baseline" (fills in starting equity in TRADE-LOG.md).
- Read every commit for the first week. If Claude does anything that breaks a rule, tell it and
  tighten CLAUDE.md.

## Local mode (optional, on a computer with Claude Code)
Put keys in a `.env` file (never commit it; `.gitignore` blocks it), `source .env`, open Claude Code
in this folder, and use the slash commands: `/portfolio`, `/trade`, `/pre-market`, `/market-open`,
`/midday`, `/daily-summary`, `/weekly-review`.

## Paper-trial "learning mode" (from Dec 3, 2026)
For the paper trial the bot trades how it judges best, so the data shows which limits really help.
There is no weekly trade cap, no position-count or position-size limit, no cash floor, no market-regime
or circuit-breaker block and no earnings blackout. The Skeptic still reviews every idea; it advises
instead of blocking, and its objections are logged. Only these hard rules remain:
- **Paper only:** the ALLOW_LIVE lock in `scripts/alpaca.sh` is unchanged.
- **Stop on every buy:** attached to the order, at most 10% below entry, then a 10% trailing stop.
- **Max loss per trade:** 2% of current equity if the stop is hit.
- **Emergency brake:** if equity falls below $90,000, no new buys until a weekly review explains it and
  writes `BRAKE-RESET: YYYY-MM-DD` (sells and stop changes always allowed).
- **Full logging:** reasoning, Skeptic objections, size, stop and dollar risk for every trade.
The weekly review grades each decision (especially ones the Skeptic objected to), turns repeated
mistakes into suggestions on the dashboard, and the trial verdict recommends which removed limits to
bring back before any real money is discussed.

Also kept: **real math** (`scripts/indicators.py` computes averages, moves and sizes so agents can't
make up numbers), the universe check, and the **proof-it's-wrong level** and **similar past trades**
notes on every idea.

## Safety
- `scripts/alpaca.sh` refuses to run against anything but the paper endpoint unless `ALLOW_LIVE=true`.
  CLAUDE.md forbids the agent from setting it. Going live is your decision only.
- No bot is positive every day. Judge it on months of paper results, compared with just holding
  SPY, before ever thinking about real money. This is an experiment, not financial advice.
- **Pre-trade check script:** `scripts/alpaca.sh order` runs `scripts/pretrade.py` before sending
  anything. It blocks a buy unless a fixed stop-loss is attached to the order (at most 10% below, never
  within 3%; swapped for the 10% trailing stop after the fill), the loss at the stop is at most 2% of
  equity, the emergency brake is off, the stock passes the universe check and the cost fits in cash.
  It also blocks short sells and stops within 3% of the price. Tests: `python3 -m unittest discover -s tests -v`.
- **Log check every run:** `scripts/reconcile.py` compares Alpaca's real positions, fills and stop
  orders with `memory/TRADE-LOG.md` and puts any mismatch in your notification.

## Bot War Room (live page)
`docs/index.html`, published by GitHub Pages at https://styluswatches1-bit.github.io/Trading-bot/.
It plays every decision as an animated "fight" within about a minute of it happening:
- Crypto and meme coin bots: `warroom/feed.py` saves each buy, sell and Rug Checker kill (plus a
  "cull" summary and stats at the end of each meme coin run) to `warroom/live/crypto.json` and
  `warroom/live/void.json` through the GitHub API, using the workflow's `GITHUB_TOKEN`. Reporting
  only: it never changes a trade, and errors are ignored.
- Stock bot: the page reads the trade table in `memory/TRADE-LOG.md` (updated by every routine).
- The page checks GitHub about every 30 seconds (public repo, no login, no keys).

## Watchdog
`.github/workflows/watchdog.yml` runs `scripts/watchdog.py` every 30 minutes: it alerts on Discord
(crypto bot's webhook) if the crypto or meme coin bot stops saving, keeps failing, or the repo goes
private, restarts a stalled bot, and alerts if a stock routine misses its deadline on a market day.
One alert per problem, a reminder every 6 hours, an all-clear when fixed, and a daily status after 8 PM.
