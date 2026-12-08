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
