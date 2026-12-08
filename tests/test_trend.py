"""Tests for the crypto bot's separate trend wallet (crypto/trend.py). No network."""
import os
import tempfile
import unittest

from crypto import trend


def series(prices, start_day=1):
    import datetime as dt
    d0 = dt.date(2026, 1, 1)
    return [((d0 + dt.timedelta(days=i)).isoformat(), p) for i, p in enumerate(prices)]


def closes(btc, eth=None, sol=None):
    return {"BTC": series(btc), "ETH": series(eth or btc), "SOL": series(sol or btc)}


class TrendTests(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.s = trend.new_state()

    def notify(self, m):
        self.sent.append(m)

    def test_buys_above_the_200_day_average(self):
        line = trend.step(self.s, closes([100.0] * 199 + [120.0]), self.notify)
        self.assertIn("bought BTC", line)
        self.assertGreater(self.s["slots"]["BTC"]["qty"], 0)
        self.assertEqual(self.s["slots"]["BTC"]["cash"], 0)
        self.assertEqual(len(self.sent), 3)

    def test_stays_in_cash_below_the_average(self):
        trend.step(self.s, closes([100.0] * 199 + [90.0]), self.notify)
        self.assertEqual(self.s["slots"]["BTC"]["qty"], 0)
        self.assertEqual(self.sent, [])

    def test_sells_when_it_drops_below(self):
        up = [100.0] * 199 + [120.0]
        trend.step(self.s, closes(up), self.notify)
        down = up + [80.0]
        line = trend.step(self.s, closes(down), self.notify)
        self.assertIn("sold BTC", line)
        sl = self.s["slots"]["BTC"]
        self.assertEqual(sl["qty"], 0)
        self.assertAlmostEqual(sl["cash"], 10 * (1 - 0.003) / 120 * 80 * (1 - 0.003))
        self.assertTrue(any("sold BTC" in m and "-$" in m for m in self.sent))

    def test_decides_once_per_day(self):
        c = closes([100.0] * 199 + [120.0])
        self.assertIsNotNone(trend.step(self.s, c, self.notify))
        self.assertIsNone(trend.step(self.s, c, self.notify))

    def test_not_enough_history_means_no_trade(self):
        line = trend.step(self.s, closes([100.0] * 50 + [200.0]), self.notify)
        self.assertIn("not enough history", line)
        self.assertEqual(self.s["slots"]["BTC"]["qty"], 0)

    def test_mismatched_days_wait(self):
        c = closes([100.0] * 199 + [120.0])
        c["SOL"] = c["SOL"][:-1]
        self.assertIsNone(trend.step(self.s, c, self.notify))

    def test_kraken_parse_drops_the_unfinished_day(self):
        rows = [[1767225600 + i * 86400, "1", "1", "1", str(100 + i), "1", "1", 1] for i in range(3)]
        out = trend.kraken_closes("XBTUSD", get=lambda url, params: {"error": [], "result": {"XXBTZUSD": rows, "last": 1}})
        self.assertEqual([p for _, p in out], [100.0, 101.0])
        self.assertIsNone(trend.kraken_closes("XBTUSD", get=lambda url, params: {"error": ["bad"]}))

    def test_daily_never_breaks_the_bot(self):
        with tempfile.TemporaryDirectory() as d:
            def boom(url, params):
                raise RuntimeError("network down")
            line = trend.daily(self.notify, get=boom, path=os.path.join(d, "t.json"))
            self.assertIn("error", line)
            self.assertIsNone(trend.daily(self.notify, get=lambda u, p: None, path=os.path.join(d, "t.json")))



class BreakoutTests(unittest.TestCase):
    """The breakout wallet (added 2026-12-08): 20-day high to buy, 10-day low to sell."""
    def setUp(self):
        self.sent = []
        self.s = trend.new_state()

    def notify(self, m):
        self.sent.append(m)

    def test_buys_on_a_new_20_day_high(self):
        line = trend.step(self.s, closes([100.0] * 20 + [101.0]), self.notify, "breakout")
        self.assertIn("bought BTC", line)
        self.assertTrue(line.startswith("breakout wallet"))
        self.assertGreater(self.s["slots"]["BTC"]["qty"], 0)
        self.assertTrue(all(m.startswith("📈 Breakout wallet (paper)") for m in self.sent))
        self.assertEqual(self.s["log"][0]["high20"], 100.0)

    def test_no_buy_at_or_below_the_old_high(self):
        trend.step(self.s, closes([100.0] * 20 + [100.0]), self.notify, "breakout")
        self.assertEqual(self.s["slots"]["BTC"]["qty"], 0)
        self.assertEqual(self.sent, [])

    def test_only_the_20_days_before_count(self):
        # a 120 high 25 days ago is outside the 20-day window, so 101 is a breakout
        trend.step(self.s, closes([120.0] + [100.0] * 24 + [101.0]), self.notify, "breakout")
        self.assertGreater(self.s["slots"]["BTC"]["qty"], 0)

    def test_sells_below_the_10_day_low_and_not_before(self):
        up = [100.0] * 20 + [110.0]
        trend.step(self.s, closes(up), self.notify, "breakout")
        hold = up + [105.0] * 9 + [105.0]                  # equal to the 10-day low: keep holding
        trend.step(self.s, closes(hold), self.notify, "breakout")
        self.assertGreater(self.s["slots"]["BTC"]["qty"], 0)
        down = hold + [104.0]                              # below the lowest close of the 10 days before
        line = trend.step(self.s, closes(down), self.notify, "breakout")
        self.assertIn("sold BTC", line)
        sl = self.s["slots"]["BTC"]
        self.assertEqual(sl["qty"], 0)
        self.assertAlmostEqual(sl["cash"], 10 * (1 - 0.003) / 110 * 104 * (1 - 0.003))
        self.assertEqual(self.s["log"][0]["low10"], 105.0)

    def test_not_enough_history(self):
        line = trend.step(self.s, closes([100.0] * 15 + [200.0]), self.notify, "breakout")
        self.assertIn("not enough history", line)
        self.assertEqual(self.s["slots"]["BTC"]["qty"], 0)

    def test_trend_wallet_unchanged_by_default(self):
        line = trend.step(self.s, closes([100.0] * 199 + [120.0]), self.notify)
        self.assertTrue(line.startswith("trend wallet"))
        self.assertIn("200-day average", self.sent[0])


class DailyAllTests(unittest.TestCase):
    def test_new_wallet_starts_quietly_then_trades_next_day(self):
        sent = []
        with tempfile.TemporaryDirectory() as d:
            paths = {"sma200": os.path.join(d, "t.json"), "breakout": os.path.join(d, "b.json")}
            rows = [100.0] * 20 + [101.0]
            def kraken(n):
                def get(url, params):
                    out = [[1767225600 + i * 86400, "1", "1", "1", str(p), "1", "1", 1] for i, p in enumerate(n)]
                    return {"error": [], "result": {"X": out + [out[-1]], "last": 1}}
                return get
            line = trend.daily_all(sent.append, get=kraken(rows), paths=paths)
            self.assertIn("breakout wallet started", line)
            self.assertEqual(sent, [])                     # no trade at an old close
            line = trend.daily_all(sent.append, get=kraken(rows + [130.0]), paths=paths)
            self.assertIn("breakout wallet", line)
            self.assertIn("bought BTC", line)
            self.assertTrue(any("Breakout wallet" in m for m in sent))

    def test_never_breaks_the_bot(self):
        with tempfile.TemporaryDirectory() as d:
            def boom(url, params):
                raise RuntimeError("network down")
            paths = {"sma200": os.path.join(d, "t.json"), "breakout": os.path.join(d, "b.json")}
            self.assertIn("error", trend.daily_all(lambda m: None, get=boom, paths=paths))
            self.assertIsNone(trend.daily_all(lambda m: None, get=lambda u, p: None, paths=paths))


if __name__ == "__main__":
    unittest.main()
