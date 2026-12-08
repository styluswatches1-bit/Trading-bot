# Ideas backlog

Ideas the owner (Wyatt) picks up from videos, articles or his own thinking. They are NOT rules and the
bot never acts on them. During the paper trial (through Fri 2026-12-18) nothing here changes the
strategy, so the trial data stays clean. After the trial, each idea gets backtested in Colab first and
is added only if it holds up.

The weekly review adds dated evidence lines under an idea when the week's trades say something about it.

Format:
## <short idea name> (added YYYY-MM-DD, source)
- Idea: what to change and why
- Evidence: (filled in by weekly reviews)

---

## Shorter exits for upgrade buys (added 2026-12-03, Wyatt's Colab backtest)
- Idea: replace the 10% trailing stop with either a 7% trailing stop or "sell after 20 trading days"
  (keeping the 9% starting stop).
- Evidence (research/upgrade_strategy_backtest.ipynb, S&P 500 upgrades, $100k, 1% risk, upgrade + above
  20/50/200-day average):
  - Current (9% stop -> 10% trail): +36.7% (2015-20), +61.1% (2021-now); max drawdown -19.9% / -29.2%.
  - 7% trailing: +62.6% / +97.2%; drawdown -17.9% / -16.9%.
  - 20-day hold: +75.1% / +134.4%; drawdown -22.7% / -21.7%.
  - SPY: +104.6% / +116.0%. Buying the same stocks on RANDOM days (best of 5) did +124.6% / +91.3%
    for the current rules, +106.8% / +82.4% for 7% trailing, +103.7% / +107.7% for the 20-day hold.
  - Did NOT pass the pre-set "proven better" bar (failed the random-days check in 2015-20; 20-day hold
    also had a deeper 2015-20 drawdown). Main lesson: analyst upgrades alone showed no clear edge over
    random days, nothing beat SPY in both periods, and every version's drawdown was far past 10%.
- 2026-12-03 v2 test: 7% trailing + SPY 200-day market filter (+ sell all when SPY < 200d) PASSED
  (+91.3% / +120.9%, drawdown -18.2% / -12.0%). ADOPTED as Strategy v2.1 (see TRADING-STRATEGY.md).
  Still open: no version met the 10% drawdown limit; a cap on total % invested is the next thing to test.

## Cap on % of account invested (added 2026-12-03, Wyatt's Colab backtest v3)
- Idea: limit how much of the account can be in stocks at once, to keep the worst drop under 10%.
- Evidence (version D rules, 2015-20 / 2021-now): no cap +91.3% / +120.9% (11.4% / 14.4% a year),
  drawdown -18.2% / -12.0%. Cap 70%: +48.6% / +66.2%, -12.8% / -10.3%. Cap 60%: +47.1% / +52.1%,
  -11.8% / -10.0%. Cap 50%: +32.7% / +44.3%, -11.5% / -10.2%. Cap 40%: +20.3% / +42.3%, -12.9% / -9.0%.
  Cap 30%: +17.9% / +25.6%, -12.5% / -7.1%. NONE kept drawdown within 10% in both periods while
  beating random-day entries; capped versions lost most of their edge over random days.
- Verdict: not adopted. Caps roughly halve returns but only trim the worst drop by a few points.

## Momentum ranking and earnings-beat trades (added 2026-12-03, Wyatt's Colab backtest v4)
- Idea: prefer stocks beating SPY over 6 months / buy strongest first; add earnings beats (>=5% surprise)
  as a second setup. All with version D exits and the market filter.
- Evidence (2015-20 / 2021-now): current bot +91.3% / +120.9%. Momentum-first +59.4% / +125.4%.
  Beating-SPY-only +88.2% / +95.1%. Earnings beats only +69.4% / +8.8%. Upgrades + earnings +67.8% /
  +115.5%. None passed; final exam (2013-14) not reached.
- Warning sign: with prices from 2012 (more signals), buying the current bot's stocks on RANDOM days
  did +95.5% / +94.7%, about as well as the real upgrade timing. The upgrade timing's edge looks fragile;
  most of the result likely comes from the exits + market filter + uptrend stocks, not the catalyst.
- Verdict: not adopted. Stop adding entry signals; let the paper trial show whether the bot's research
  and judgment add value. Possible fair test later: same rules with NO catalyst (uptrend stocks only).
- 2026-12-04 week 1 (paper, not traded): earnings-beat ideas 1 of 3 would have gained (DOCU +; IOT, PD lost, ~-$1,590 combined); far too few to judge.

## Day-trading strategies vs a coin flip (added 2026-12-04, Wyatt)
- Idea: lean the bot toward day trading, but only with a strategy that beats a coin flip on 10+ years of data.
- Test: research/backtest_v5_daytrading.py (Colab). Part A: 20 years of daily prices, 12 symbols (gap
  trades, after-3-down-days, one-night holds, RSI(2) dips). Part B (optional, Alpaca paper keys): 5-minute
  prices 2016-now, 6 symbols (5-min opening-range breakout, 15/30-min range breakouts). Each setup vs the
  same trade on 1,000 sets of random days; pass = profit after costs AND p < 0.05 in both the training and
  test years, then positive on a final exam (2023/2024-now). Long only. Self-tested on fake prices: no
  false passes on random data, and a planted edge was caught.
- Note: opening-range stops sit well inside 3% of the price, so hard rule "never place a stop within 3%"
  would have to change (owner decision) before any such strategy could be used. Not before the trial ends.
- Evidence (2026-12-04 run, costs 0.03%/side, 1,000 coin flips; train 2005-14 / test 2015-22 / exam 2023-now):
  - PASSED all checks: A7 "RSI(2) < 10 and stock above its 200-day: buy at the close, sell next close".
    +0.121% / +0.187% / +0.196% per trade, win 54% / 57% / 56%, p 0.028 / 0.001 / 0.025, ~$41-85/week at
    $10k per trade. With the SPY>200d filter: +0.168% / +0.190% / +0.186%, p 0.001 / 0.001 / 0.033.
  - Passed train+test but FAILED the exam (edge faded after 2022): A4 gap up 1%+, A5 after 3 down days
    (both versions), B3 15-min breakout, B4 30-min breakout (both versions).
  - Failed outright: every gap-down trade, the 5-min opening-range breakout (B1/B2), and the one-night holds
    (A6/A8). Control (odd calendar dates) failed as it should.
  - Caveats: 25 setups were tried, so one lucky pass is possible (the exam lowers that risk). The 12
    symbols were picked in 2026, so NVDA/TSLA/META are known winners (survivorship). A7 holds overnight,
    so it is a 1-day swing trade, not a pure day trade. Buying exactly at the close needs a run just before
    4 PM ET (market-on-close order). A7 fits the current hard rules (7% stop, market filter); ORB would not.
  - Next before adopting (after the trial): re-test A7 on ETFs only and on the full S&P 500 list (less
    survivorship), with the bot's 7% stop and 1% risk sizing on a $100k account.
- v6 re-test (2026-12-04, research/backtest_v6_rsi2_sp500.py; $100k account, 7% stop, 1% risk, SPY>200d
  filter, $90k brake; periods 2005-14 / 2015-22 / 2023-now):
  - ETFs only: FAIL (coin-flip edge only in 2005-14 and 2023-now; account +9.9% / +0.7% / +12.8%).
  - S&P 500 stocks: met the pre-set bar (coin p 0.000 / 0.030 / 0.016; beat 20/20 random accounts each
    period). Account +102.9% / +66.4% / +9.3% (7.3% / 6.6% / 2.3% a year), max drop -19.1% / -23.1% / -36.2%,
    ~20 trades a week. SPY buy-and-hold: +109.2% / +115.5% / +101.0%.
  - Verdict: beats a coin flip but NOT worth adopting. It lost to simply holding SPY in every period, its
    drops were 2-3.5x the 10% limit, and the edge per trade (+0.02% to +0.10% after 0.03%/side costs) is thin
    enough that real fills at the close could erase it. ~20 trades a week is also far more than the
    Researcher/Skeptic/Leader flow can review. Kept here as evidence only.

## Does the catalyst help? (added 2026-12-04, Wyatt; research/backtest_v7_does_research_help.py)
- Question: is the bot's edge the news reason (analyst upgrade), or just the exits + uptrend check + market filter?
- Test: same version D rules; A = upgrades (current), R = same days, same count, random OTHER uptrend stocks
  (20 runs), N = stocks newly passing the uptrend check, no news, strongest momentum first.
- Evidence (2026-12-04 run):
  - 2015-2020: A +91.3% (max drop -18.3%) | R median +32.1%, best +79.4%, A beat 20/20 | N +31.5% | SPY +104.6%
  - 2021-now: A +116.8% (max drop -12.1%) | R median +44.3%, best +114.1%, A beat 20/20 | N +82.7% | SPY +113.7%
  - 2013-2014 (extra, fewer upgrades on record): A +42.5% | R median +41.9%, A beat 10/20 | N +45.1% | SPY +46.4%
- Verdict (pre-set bar): the catalyst HELPS in both main periods. Read with v4: buying the SAME upgraded
  stocks on random nearby days did about as well, so the edge looks like WHICH stocks get upgraded, not the
  exact day. It did not show up in 2013-2014. Returns were close to SPY's, with smaller drops than SPY's
  2020 and 2022 crashes. No change to the bot; supports keeping the research step.
- 2026-12-04 week 1 (paper, not traded): both analyst-upgrade ideas (G, AXTA) rose a little in 1-2 days (~+$480 combined at 1% risk); 2 data points, no evidence yet.

## How long until paper results mean anything? (added 2026-12-04, Wyatt; research/backtest_v8_how_long.py)
- Evidence (version D on upgrades, 2015-now, 1,114 trades, replayed 4,000 times in 2-week chunks):
  after 2 weeks a good bot shows a loss 48% of the time and a no-edge bot looks as good 43% of the time;
  13 weeks 29% / 30%; 52 weeks 16% / 14%; 104 weeks 8% / 7%; 156 weeks 4% / 3%. Luck fools you less
  than 1 in 20 only at ~156 weeks (3 years). The bot was behind SPY in 51-57% of stretches at every length
  (backtest +12.2%/yr vs SPY +13.8%/yr). A 10% drop happened in 34% of 1-year and 60% of 2-year stretches.
- Meaning: paper results by Feb 2027 (~10-12 weeks) cannot separate skill from luck. Trial verdicts should
  say so, and the 10% real-money approval rule will likely trigger within a year.

## Re-check the VOID dip rule (added 2026-12-05, Wyatt's VOID backtest)
- Idea: Re-run the VOID dip backtest on fresh prices around 2027-01-05; keep the dip rule only if it is
  still positive after costs on data it never saw.
- Context: `void/BACKTEST.md` (+3.5% per trade on Nov 14 - Dec 5 prices). This is the VOID memecoin
  paper bot, not the stock team: the stock routines never act on it.
- Evidence: (filled in by weekly reviews)

## Rules-first agent roles (added 2026-12-07, AI Pathways "ALPHA" course video)
- Idea: after the trial, stop having the Leader pick stocks from daily research. Researcher writes new
  rule ideas (market, setup, filter, entry, exit, stop, size); Skeptic runs each through the funnel
  (profit after costs, enough trades, profit factor >= 1.3, neighbors, one locked test); Leader only
  runs rules that passed; Trader unchanged. Built separately first as the rules bot (`rules/`, second
  paper account) so both can be compared against SPY from Dec 18.
- Evidence: (filled in by weekly reviews)
