# SpaceX watcher (SPCX), info only

Each weekday after the US market close (4:47 PM Central, 5:47 PM in summer) it posts to the stock bot's Discord
channel:

- SpaceX's new SEC filings, each once, with a plain label and the EDGAR link: 8-K (what its items are about), 10-Q,
  10-K, Form 4 insider trades, Form 144 (an insider plans to sell), S-1 / S-3 / 424B (share sales) and 13D / 13G
  (owners of 5% or more). Amendments count too.
- SPCX's daily close and % change on the day, from Alpaca's market data (all US exchanges).

If nothing is new (a holiday, a quiet day already posted) it posts nothing.

**No orders and no wallet.** It only reads SEC EDGAR (through `filings/`) and Alpaca's market data
(`data.alpaca.markets`), never Alpaca's trading API. No bot or rule reads what it posts.

- Code: `spacex/watch.py` (uses the shared `filings/` module). Tests: `tests/test_filings.py` (offline, saved SEC data).
- GitHub: `.github/workflows/spacex-watch.yml`. Run it by hand from Actions -> spacex-watch -> Run workflow.
- Secrets: the stock bot's existing Discord webhook (`STOCK_DISCORD_WEBHOOK_URL`, else `DISCORD_WEBHOOK_URL`) and its
  Alpaca keys, used for prices only. Nothing new to set up.
- State: `spacex/state/state.json` (filings already posted, the last close posted). Saved only after Discord took
  the post, so nothing posts twice and nothing is lost when Discord is down. Each run is one Discord message: when
  many filings come at once, the last line counts the rest and links to all of them on EDGAR.

## Changelog
- 2026-12-17: added at Wyatt's request (SEC CIK 1181412; SpaceX has traded on Nasdaq as SPCX since its June 12, 2026 IPO).
