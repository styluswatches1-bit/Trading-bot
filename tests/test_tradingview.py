"""The TradingView indicator (tradingview/bot_rules.pine, info only) must draw the rules the bots really trade.
It can't be run here, so this checks its numbers against rules/approved.json, rules/signals.py and crypto/trend.py.
If a rule changes, update the .pine file. Run:  python3 -m unittest tests.test_tradingview -v"""
import json
import pathlib
import unittest

from crypto import trend

ROOT = pathlib.Path(__file__).resolve().parents[1]
PINE = (ROOT / "tradingview" / "bot_rules.pine").read_text()
AP = json.loads((ROOT / "rules" / "approved.json").read_text())


class PineMatchesTheBots(unittest.TestCase):
    def test_stock_core(self):
        c = AP["core"]
        self.assertEqual((c["engine"], c["safe"], c["n"], c["kind"]), ("QQQ", "GLD", 200, "sma"))
        self.assertIn('request.security("NASDAQ:QQQ", "1D", [close, ta.sma(close, 200)])', PINE)
        self.assertIn('(tk == "QQQ" or tk == "GLD") ? CORE', PINE)

    def test_stock_sleeves(self):
        sl = {s["ticker"]: s for s in AP["sleeves"]}
        self.assertEqual(set(sl), {"AAPL", "IEF", "XLI"})
        for t in ("AAPL", "IEF"):
            p = sl[t]["params"]
            self.assertEqual((sl[t]["kind"], p["fast"], p["slow"], p["trend"], p["max_days"], p["stop"]),
                             ("cross", 20, 50, 0, 0, 0.08))
        self.assertIn('(tk == "AAPL" or tk == "IEF") ? CROSS', PINE)
        self.assertIn("bool crossIn = sma20 > sma50 and sma20[1] <= sma50[1]", PINE)
        self.assertIn("sleeve(crossIn, crossOut, 0, 0.08)", PINE)
        p = sl["XLI"]["params"]
        self.assertEqual((sl["XLI"]["kind"], p["rsi_n"], p["rsi_max"], p["trend"], p["exit_ma"], p["max_days"], p["stop"]),
                         ("dip", 2, 10, 200, 5, 10, 0.08))
        self.assertIn('tk == "XLI" ? DIP', PINE)
        self.assertIn("bool dipIn = rsi2 < 10 and close > sma200", PINE)
        self.assertIn("bool dipOut = close > sma5", PINE)
        self.assertIn("sleeve(dipIn, dipOut, 10, 0.08)", PINE)

    def test_crypto_wallets(self):
        self.assertEqual((trend.SMA_DAYS, trend.SMA50_DAYS, trend.BRK_HIGH, trend.BRK_LOW), (200, 50, 20, 10))
        self.assertIn("float hi20 = ta.highest(close[1], 20)", PINE)
        self.assertIn("float lo10 = ta.lowest(close[1], 10)", PINE)
        self.assertIn("if not tIn and close > sma200", PINE)
        self.assertIn("if not fIn and close > sma50", PINE)

    def test_it_is_an_indicator_not_a_strategy(self):
        self.assertTrue(PINE.startswith("//@version=6"))
        self.assertIn("indicator(", PINE)
        self.assertNotIn("strategy(", PINE)
        self.assertNotIn("alert", PINE.lower().replace("alpaca", ""))


if __name__ == "__main__":
    unittest.main()
