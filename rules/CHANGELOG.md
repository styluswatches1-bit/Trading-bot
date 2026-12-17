# Rules bot change log

- 2026-12-07: rules bot built and made the stock bot; Claude agent stock bot retired to old-bot/.
- 2026-12-07: approved.json from Wyatt's first real v9 run (fingerprint eb7072e9ab, data to 2026-12-07).
  Core QQQ above 200-day else GLD (70%); one sleeve XLI-dip (10%, half size on volatile days).
  Locked 2025-now: account +11.2%/yr, max drop -18.9% | core alone +14.2%/yr, -26.0% | SPY +12.5%/yr, -19.8%.
  Bench (passed locked, not picked): QQQ-dip. Settings NOT tuned after seeing the locked test.
- 2026-12-08: added a third rule type, "cross" (Ray Fu video: 20-day average crosses above the 50-day = buy,
  20 below 50 = sell, plus the usual 8% stop). v9 backtest now tests it on "keeps going" ETFs and on AAPL
  (the video's stock, crossover only) through the same funnel, and prints a "video setup" line.
  approved.json NOT changed: the live bot trades it only if Wyatt's next real v9 run picks it.
- 2026-12-08: approved.json from the first GitHub v9 run (fingerprint 54a1f544f7, data to 2026-12-08); Wyatt approved
  ("whatever is best"). Core unchanged (QQQ above 200-day else GLD, 70%). Sleeves: AAPL-cross, IEF-cross (20/50
  crossover, from the Ray Fu video) + XLI-dip, 10% each, half size on volatile days.
  Locked 2025-now: account +12.2%/yr, max drop -18.9% | core alone +14.5%/yr, -26.0% | SPY +12.3%/yr, -19.8%.
  AAPL-cross locked +13.5% vs holding AAPL +46%. Caveat: AAPL was picked by the video after a strong run.
  Bench (passed locked, not picked): QQQ-dip. Settings NOT tuned after seeing the locked test.
- 2026-12-08: CORE VOLATILITY CONTROL switched on (Wyatt: "do what you want" after seeing the results). Backtest v10
  (research/backtest_v10_drawdown.py, results research/results/rules_v10_results.md) rebuilt the live bot from
  approved.json and tested 4 drop controls against rules fixed before running; only the volatility control passed.
  The core holds 70% x (asset's 1-year median 20-day volatility / its current 20-day volatility, max 1) and is only
  resized when the target moves 10%+ of the account. Banded result: 2012-22 +11.1%/yr, worst drop -16.1% (was +12.0%,
  -22.5%); 2023-24 +24.2%/yr, -9.9% (was +25.9%, -11.4%); 2025-now (already seen) +10.7%/yr, -16.3% (was +12.2%, -18.9%).
  About 12 core trades a year (was ~5). Lives in signals.py (CORE_VOL; None = off); approved.json unchanged.
  Still above the 10% real-money limit: put at most ~55% of real money in the bot.
- 2026-12-10: SPY yardstick (reporting only, Wyatt said go). Each night the bot saves SPY's close and its Discord
  message says what the starting $100k would be worth in plain SPY since Dec 7. Flow screen stock tab: dashed SPY
  line, worst drop bot vs SPY, and the goal (smaller drops than the market, not more profit). No trade or rule changed.
- 2026-12-10: bot-vs-SPY checkpoints (reporting only, Wyatt said go) at 3, 6 and 12 months after Dec 7 (first one
  Mar 8, 2027). Each says once on Discord: return and worst drop, bot vs SPY, and whether the goal (smaller drops than
  SPY) was met. Flow screen progress bar now counts days to the next check. No trade or rule changed.
- 2026-12-10: FILL CHECK (reporting only, Wyatt said "do all"). Each order saves the close the bot decided on; when it
  fills, the nightly message says how far the fill landed from that day's opening price (what the v9 backtest assumes,
  plus 0.05% a trade) and from the decision close (the overnight gap), and keeps running totals in state["fill_check"].
  If fills keep landing more than 0.05% worse than the open, the backtest is too optimistic. Note: the bot's bars are
  IEX prices, so the "open" can differ slightly from the official one. No trade or rule changed.
- 2026-12-10: RULE FREEZE until the first bot-vs-SPY check on 2027-03-08 (Wyatt said "do all"). See README.
- 2026-12-10: AI TRADING COURSE ADDITIONS (reporting only; Wyatt sent the Mind Math Money course "AI trading with
  Claude + TradingView" and said "add everything you see fit regardless if it messes with code"). No trade, rule or
  approved.json changed:
  - CHART READ (`chartread/`, shared with the crypto bot): for QQQ, GLD, AAPL, IEF, XLI and SPY each night, the
    course's chart analysis with fixed definitions: trend from the last two swing highs and lows (5 bars each side) on
    daily and weekly bars, break of structure / possible turn, the nearest support and resistance zones tested 2+
    times in the last year, MACD 3/10/16 (TradingView's MACD with Linda Raschke's lengths) and the 50-day average. It
    ends the Discord message, is saved in state["chart_read"] for the Flow screen, and one row per asset per night goes
    to state/chart_reads.csv. Kept out of runs.log. Any error just skips it.
  - SCORECARD: adds the win rate and the expectancy (the average closed trade), as in the course's backtest numbers.
  - Discord messages longer than 1,900 characters are now sent in pieces at line breaks (they used to be cut off).
  - TradingView indicator (`tradingview/bot_rules.pine`) that draws the bot's own buy/sell points; info only.
  Not added as rules, because the course's rule ideas were already tested or can't be tested without tuning: its
  50-day average strategy is the c2/c3 "T50" (on the stock core even a 100-day line did worse than the 200-day, v10),
  day/1-hour/5-minute entries failed in v5 and c8, and support/resistance and MACD 3/10/16 are chart reading for a
  person deciding each trade.
\n- 2026-12-11: SAFETY AND PLUMBING ONLY (Wyatt: "make bots better"; he lifted the rule freeze, but no tested rule change
  beats the current rules, so no rule, setting or approved.json changed). rules/bot.py, rules/broker.py, the workflow and
  the watchdog:
  - Every order is sent under its own name at Alpaca (client_order_id "rb-<night>-<what>"); if a run is started twice or
    an answer is lost, the order already there is kept instead of sending a second one.
  - One refused order is reported and the run goes on (it used to stop the whole run). A core switch never buys the new
    asset when selling the old one was refused.
  - A crash saves every order already sent, writes CRASHED to runs.log, alerts on Discord, and the workflow still
    commits the state (before, the state was lost and the orders later looked like positions the bot didn't place).
  - Stops: each night the bot checks every sleeve's stop at Alpaca. One that was cancelled or expired is placed again
    at the same price, or, if the price already closed at or below it, the shares are sold at the open.
  - Exits cancel the stop and wait for Alpaca to confirm before selling (selling right away can be refused while the
    stop still holds the shares); if the sale is refused anyway, the stop is put back.
  - SELL_ALL now also works when the positions don't match (it used to be blocked by the HALT), and its sales are
    logged as closed trades for the scorecard.
  - A run GitHub starts after midnight (they often start 1-2 hours late) acts on the last close instead of skipping the
    night; the nightly commit is named after the trading day it acted on.
  - Watchdog: a missed night stays flagged until the bot runs again; after 9:30 PM Central (until 8 AM) it starts a
    nightly run GitHub dropped, once; it alerts when a run fails; the daily check is sent on the next watchdog run when
    GitHub skipped the 11 PM one.
  - state.json is written atomically (a half-written file can't happen).
- 2026-12-11: ACCOUNT VALUED AT THE CLOSE (bug fix; Wyatt asked why Alpaca and the bot's numbers differ, then "fix
  everything"). The nightly run read Alpaca's live equity at ~8:30-10:30 PM Eastern, which prices positions at
  after-hours trades. On Dec 8-10 that was 0.5-1% below the close: Alpaca's own close values (from its last_equity)
  were about $99,567 (Dec 8) and $101,026 (Dec 9) vs the bot's $99,106 and $99,945, and Dec 10 read -3.18% for the day
  (past the -3% bad-day line, which blocks new sleeve buys) vs about -2.4% close to close. Now the bot values the
  account as cash + shares x the session's closing price from its own daily bars (the backtests, the SPY yardstick,
  the sizing and the bad-day rules all mean the close), says "at the close" in the message, and measures "today" from
  its own value at the previous close (state["closes"]; Alpaca's last_equity until it has one). If a closing price
  or the cash is missing it falls back to Alpaca's live value, as before. The Dec 7-10 lines in runs.log, and the
  peak and worst drop so far (-2.2%), were read after hours and are left as they were. No rule or trade changed.
- 2026-12-12: QUANT REVIEW FIXES (Wyatt: "do what's best"). A review with the quant-review skill compared the live bot
  with the v9/v10 backtests line by line; each fix makes the live bot do what the backtests already assume. No rule,
  setting or approved.json changed. Tests: tests/test_review_fixes.py.
  - No re-buy on a stop night: a sleeve whose stop sold it during the day doesn't buy again that night, even if its buy
    signal is on. The backtest (simulate_sleeve) can't buy on the stop day's close, so its next buy fills two days
    after the stop at the earliest; live used to buy at the very next open (likely for XLI-dip after a sharp drop).
    A stop that filled on an earlier day (a missed run) doesn't block the buy, as in the backtest.
  - Stop from the price paid: the buy order has to set its 8% stop from the evening close, before the fill price is
    known; the backtest's stop is 8% below the fill (the open). When a sleeve buy fills, the stop is now moved to 8%
    below the fill if that changes it by 0.1% or more (a 1% gap up had left it about 8.9% below). If Alpaca refuses the
    new stop, the old one is put back (alert if that fails too). The entry day itself still runs on the old stop.
  - Missed crossover nights: a 20/50 crossover buy fires only on the crossover close, so a night GitHub never ran (and
    the watchdog couldn't restart) lost a trade the backtest takes. The next run now buys it while the fast average is
    still above the slow one, if the crossover is at most 5 trading days back and the bot never checked that close
    (state["last_entries_day"]). Dip sleeves are not caught up (their trades are short). Starts after this fix's
    first run.
  - All-exchange prices: the bot's daily bars were IEX-only (one exchange, about 2.5% of trading), while the backtests
    use official all-exchange prices; a few cents on a close call can flip RSI(2) < 10 or a crossing. broker.py now
    asks Alpaca for SIP (all-exchange) bars ending 16 minutes before now, which the free data plan allows; their open,
    high, low and close are regular-hours prices, with the close from the closing auction. If the SIP request fails for
    any reason, it uses IEX bars (the old feed, so the night still trades) and the night's message ALERTs with the
    reason; if IEX fails too, the run crashes and alerts as before. The fill check now compares fills with the official
    open. Checked with the real keys on 2026-12-12 (a manual Saturday run, Wyatt's OK): Alpaca accepted the SIP
    request (no fallback, no alert) and the run logged "skipped", as on any non-trading day; nothing traded. The first
    night's "today" change mixes an IEX close (Dec 11) with a SIP one: a few cents at most.
  - Same-risk SPY (reporting only): the 3/6/12-month checks also say how SPY did when held at the share that gives the
    bot's own worst drop (the rest in cash at 0%, as in the backtests), and whether the bot was ahead at that equal
    risk (state["checkpoints"][...]["beat_same_risk"]). A bot that holds cash gets smaller drops than SPY
    automatically, so "smaller drops than SPY" alone is too easy a bar.
  - Research: backtest v13 (research/backtest_v13_half_size.py, job rules-backtest-v13) re-tests "half size on
    volatile days" the way the live bot does it (size fixed at the buy; v9/v10 resized every day of a trade, in 29% of
    trades on fake prices) and runs a luck check (Deflated Sharpe) on the live version. Results in
    research/results/rules_v13_results.md; approved.json changes only if Wyatt asks.
- 2026-12-17: SEC FILINGS, info only (Wyatt chose info only on Dec 16 because no backtest shows filings improve the
  rules). No rule, approved.json, wallet or PAPER_URL changed.
  - New shared module `filings/`: new 8-K, 10-Q and 10-K filings from SEC EDGAR (declared User-Agent, under 10
    requests a second, never raises), with a plain label for each 8-K's items (Brain 3D's LABELS/PRIORITY) and the
    EDGAR link. Each filing posted once: remembered only after Discord took the message, so a refused post shows
    it again next time. A check slower than 90 s is dropped for the night. `discord()` (and the crypto bot's
    `notify()`) now return True/False for that.
  - Stock bot: an "SEC filings (info only)" block after the chart read in the nightly message, for AAPL, GLD and the
    ~10 biggest companies in QQQ and XLI (Dec 15 holdings). Fetched after every order of the night was sent; a
    filings problem never stops the run or its message. `state/filings_seen.json` remembers what was posted.
  - Crypto bot: the same block for COIN, HOOD and MSTR once a day in the daily summary.
  - New SpaceX watcher `spacex/` (`spacex-watch.yml`, weekdays 4:47 PM Central): SPCX's new SEC filings and its daily
    close and % change to the stock bot's Discord channel. No orders, no wallet.
  - Tests: tests/test_filings.py, tests/test_filings_bots.py (offline, saved SEC data in tests/data/sec/), kept out
    of the bots' pre-run test steps.
