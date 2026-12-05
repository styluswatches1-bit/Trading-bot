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


if __name__ == "__main__":
    unittest.main()
