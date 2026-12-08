# Crypto bot (Solana, simulation mode)

A separate bot from the stock bot. It's a Python program that GitHub runs nonstop: each run looks for new coins every 2 minutes for about 25 minutes, then starts the next run. It
trades any Solana coin, big or small, with **fake money and real live prices**. There is no
live-trading code yet: it refuses to run in any mode except `paper`.

## The agents
| Agent | File | Job |
|-------|------|-----|
| Scout | `scout.py` | Trending Solana coins from DexScreener + a watchlist of bigger coins (BONK, JUP, WIF). Plus extra lists (on since 2026-12-05, `USE_EXTRA_SOURCES` in `config.py`): GeckoTerminal trending + top 24h volume, RugCheck trending, Jupiter top organic score (needs `JUPITER_API_KEY`) |
| Signal | `signals.py` | Buys only rising coins with more buyers than sellers and real volume; skips coins that already pumped. Coins whose pool is under $25k or younger than 2 hours are skipped here first (added 2026-12-04), so they can't use up the Rug Checker's 10 checks per run |
| Rug Checker | `rug_checker.py` | Every coin must pass ALL checks below. Missing data = no buy |
| News | `news.py` | Optional (needs `PERPLEXITY_API_KEY`). Blocks coins with scam/rug/hack reports |
| Risk | `risk.py` | Can only say no: trade size, max coins, daily loss limit, kill switch, cooldown |
| Executor + Exit | `executor.py` | Simulated buys/sells at real Jupiter quotes; stop-loss, trailing stop, take profit, rug alarms |

### Rug checks (all required)
- Pool has at least $25k and is at least 2 hours old
- RugCheck.xyz: not marked rugged, **mint authority off**, **freeze authority off**, no "danger" risks,
  liquidity at least 80% locked or burned, no insider wallet network, no wallet over 15%,
  top 10 wallets under 35% (the pool's own account doesn't count)
- GoPlus second opinion: no mint/freeze/close/balance-change powers, no transfer hooks or taxes
- **Honeypot test**: quote a $2 buy on Jupiter, then quote selling it right back. No sell route,
  or losing more than 8% on the round trip, means no buy.
- Big, long-lived coins (over $1M liquidity and 60 days old) skip only the locked-liquidity and
  insider rules, which would wrongly reject coins like JUP.

### Exits (checked every run, and every 30 seconds while holding a coin)
Stop-loss -15% · trailing stop 12% once up 20% · take profit +60% · 48-hour time limit ·
sell at once if the pool loses 40% of its money or RugCheck marks it rugged · a coin that
can't be sold 3 runs in a row is counted as a total loss.

**Watching between runs:** while the bot holds a coin, the run stays open and re-checks the price
every 30 seconds until just before the next run (every 15 minutes), so a crash is caught in seconds instead of
up to 30 minutes later (on Dec 4 a coin fell 48% between two runs, past the -15% stop). It only sells,
never buys. RugCheck and the pool size are re-checked every 5 minutes. This needs the repo to be
**public** (GitHub run-time is free for public repos): the workflow checks and turns it on by itself
only when the repo is public, so a private repo never burns its free minutes on it.
A stop can still fill below -15% if a coin drops a lot within 30 seconds.

### Money limits
$20 fake wallet · $2 max per coin (a -15% stop risks about 1.5% of the wallet per trade) · 5 coins at once ·
$0.02 fee per swap · no new buys after losing $1 in a day (5%) · stop buying for good if the wallet drops
under $17 (15% below start) · 3 losing trades in a row = no new buys for 4 hours · no rebuying a coin for 24h.
All numbers are in `config.py`. The daily summary shows average win vs. average loss and the losing streak.
(Daily limit was $5, kill switch $10, no streak pause, until 2026-12-08: tightened at Wyatt's request.)
The weekly review may only tune a setting after 30+ closed trades since the last change.

## How it learns (like the stock bot)
- The bot records every coin the Rug Checker or News agent rejected (`state/rejects.csv`) and the
  price at every buy and sell.
- Every Friday after 3 PM Central it builds `state/weekly_data.md`: what each sold coin did AFTER we sold,
  and what each rejected coin did after we rejected it (died? doubled?).
- Friday evening a scheduled Claude session follows `REVIEW.md`: writes lessons to `LESSONS.md`, and
  tunes settings in `tuning.json` ONLY when the same lesson shows up 2 weeks in a row, at most 2 settings
  a week, in small steps, inside limits that are enforced in code (`TUNABLE` in `config.py`).
- Learning can never change the money limits, the rug checks or simulation mode.
- Its report card goes to the crypto Discord (via `outbox.md`). The nightly summary shows progress
  on the real-money checklist, and the review puts "✅ ALL 4 REAL-MONEY REQUIREMENTS ARE MET" at the top
  of its report (and emails it) once 4 weeks + 30 trades + beating SOL + zero write-offs are all true.

## Setup (5 minutes, on github.com)
1. Repo → **Settings → Secrets and variables → Actions → New repository secret**:
   - `DISCORD_WEBHOOK_URL` (same webhook as the stock bot, or a new channel's)
   - optional: `PERPLEXITY_API_KEY`, `JUPITER_API_KEY`
2. Repo → **Actions** tab → enable workflows if asked → **crypto-bot** → **Run workflow** for a first run.
3. After that it runs by itself, back to back (the 30-minute schedule is only a backup that restarts it if it stops).

## Where to look
- `crypto/state/trades.csv` — every buy and sell, with the reason
- `crypto/state/runs.log` — one line per run: what it scouted, what it rejected and why
- `crypto/state/paper_state.json` — wallet, open coins
- Discord — buys, sells, and a daily summary after 8 PM Central

## Honest limits
- Scouting for new coins every 2 minutes can still miss a very fast move (held coins are watched every 30 seconds).
  The simulation shows that honestly. Faster checks would need a small always-on server.
- GitHub gives private repos 2,000 free Action minutes a month; this uses roughly 1,500.
- The rug checks cut down scams a lot, but can't catch everything. Judge it on weeks of results
  compared with just holding SOL before any real money.
- Going live needs a new Solana wallet, its private key stored as a secret, and live swap code.
  That is a separate step that only the owner decides on.

## Pause switch (added 2026-12-08)
While the file `crypto/PAUSE` exists the main wallet makes **no new memecoin buys** (it works like the kill switch).
It still sells the coins it holds, scouts and logs, and the trend and breakout wallets keep running. Discord gets
one message when it pauses and one when it resumes. To resume, delete `crypto/PAUSE` (or ask Claude).
**Paused since 2026-12-08** (Wyatt OK'd): the memecoin rules showed no edge in backtest c1 and lost a little on paper.

## Trend wallet (second paper strategy, added 2026-12-04)
A separate $30 paper wallet runs next to the memecoin rules: once a day after the 00:00 UTC daily
close, it holds each of BTC, ETH and SOL ($10 slot each) while the coin closes above its 200-day
average, and sits in cash otherwise (0.3% cost per buy/sell, Kraken daily prices). Why: the memecoin
rules showed no edge in backtest c1, while slow trend-following looked promising but not proven in
c2 (see `BACKTEST.md`). Running both shows live which does better. Code `crypto/trend.py`, state
`crypto/state/trend_state.json`, tests `tests/test_trend.py`. Trades are posted to the crypto Discord.

## Breakout wallet (third paper strategy, added 2026-12-08, Wyatt approved)
A second separate $30 paper wallet, same coins ($10 slot each for BTC, ETH, SOL), same costs and prices as the
trend wallet: once a day after the 00:00 UTC close it buys a coin when its close beats its highest close of
the 20 days before, and sells when it closes below its lowest close of the 10 days before. Why: in backtests
c3-c5 this rule made money in 3 of 4 periods since 2018 with far smaller drops than holding, but it was not
robust to high trading costs (see `BACKTEST.md`), so it runs on paper only, on cheap-to-trade coins. It started
quietly (no trade at an old close); its first decision is at the next daily close. Same code and tests as the
trend wallet (`crypto/trend.py`, `tests/test_trend.py`), state `crypto/state/breakout_state.json`.

## Hold wallet and breakout basket (added 2026-12-08)
- **Hold wallet** ($30): buys BTC, ETH and SOL once at the first daily close after it starts and never sells. It is
  the "just hold" yardstick: every strategy is judged against it, and if nothing beats it, holding is the answer.
- **Breakout basket** ($200, research only, no Discord messages): the breakout rule on 20 big coins (BTC, ETH, SOL,
  XRP, ADA, DOGE, LINK, AVAX, DOT, LTC, BCH, XLM, ATOM, UNI, AAVE, NEAR, TRX, ETC, FIL, ALGO; Kraken prices). Three
  coins trade too rarely to tell within months whether the rule still works live; 20 coins give a surer answer sooner.
Same code as the other wallets (`crypto/trend.py`); state `crypto/state/hold_state.json` and `basket_state.json`.
Kraken is only asked for prices once a day, when a new daily close is ready, about one call per second;
if BTC gets no answer, nothing else is asked that run, and the download never holds up a run for more than 90 s.
The basket waits for the next run if more than 5 of its 20 coins have no price.

## Second opinion (GoPlus, free)
After the Rug Checker passes a coin, `crypto/news.py` asks GoPlus Security's free Solana scam scan
(no key). It blocks the buy if the creator can change balances, close accounts, mint, freeze, block
transfers or sells, or charges over 5% per transfer, or if GoPlus flags the creator wallet. If GoPlus is
down or doesn't know the coin yet, the buy is not blocked. Up to 30 checks per run. (The old Perplexity
news check still runs only if PERPLEXITY_API_KEY is set.)
