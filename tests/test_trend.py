"""Tests for the crypto bot's separate trend wallet (crypto/trend.py). No network."""
import json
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

    def test_old_position_bought_at_old_fee_is_valued_with_that_fee(self):
        up = [100.0] * 199 + [120.0]
        trend.step(self.s, closes(up), self.notify)
        sl = self.s["slots"]["BTC"]
        self.assertEqual(sl["fee"], trend.COST)
        sl.pop("fee")                                   # like a buy made before 2026-12-10 (paid 0.3%)
        sl["qty"] = 10 * (1 - trend.OLD_COST) / 120
        trend.step(self.s, closes(up + [80.0]), self.notify)
        cash = self.s["slots"]["BTC"]["cash"]
        self.assertAlmostEqual(cash, 10 * (1 - trend.OLD_COST) / 120 * 80 * (1 - trend.COST))
        btc = next(x for x in self.s["log"] if x["coin"] == "BTC" and x["side"] == "SELL")
        self.assertAlmostEqual(btc["pnl"], round(cash - 10, 4), places=3)  # basis = the $10 actually spent
        self.assertNotIn("fee", self.s["slots"]["BTC"])

    def test_sells_when_it_drops_below(self):
        up = [100.0] * 199 + [120.0]
        trend.step(self.s, closes(up), self.notify)
        down = up + [80.0]
        line = trend.step(self.s, closes(down), self.notify)
        self.assertIn("sold BTC", line)
        sl = self.s["slots"]["BTC"]
        self.assertEqual(sl["qty"], 0)
        self.assertAlmostEqual(sl["cash"], 10 * (1 - trend.COST) / 120 * 80 * (1 - trend.COST))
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
        self.assertAlmostEqual(sl["cash"], 10 * (1 - trend.COST) / 110 * 104 * (1 - trend.COST))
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
            line = trend.daily_all(lambda m: None, get=lambda u, p: None, paths=paths)   # Kraken down
            self.assertIn(f"{trend.WAITING} for the ", line)
            self.assertIn("Trend wallet, Breakout wallet", line)
            self.assertFalse(os.path.exists(paths["sma200"]))

    def test_never_redecides_an_older_day(self):
        s, sent = trend.new_state(), []
        self.assertIsNotNone(trend.step(s, closes([100.0] * 199 + [120.0]), sent.append))
        day, n = s["last_day"], len(sent)
        self.assertIsNone(trend.step(s, closes([100.0] * 198 + [80.0]), sent.append))   # Kraken sent the day before
        self.assertEqual((s["last_day"], len(sent)), (day, n))

    def test_wallet_still_behind_after_a_run_is_named(self):
        import datetime as dt
        with tempfile.TemporaryDirectory() as d:
            paths = {"sma200": os.path.join(d, "t.json")}
            def get(url, params):                              # Kraken still ends at the day already decided
                out = [[1767225600 + i * 86400, "1", "1", "1", "100", "1", "1", 1] for i in range(201)]
                return {"error": [], "result": {"X": out, "last": 1}}
            trend.daily_all(lambda m: None, get=get, paths=paths)
            with open(paths["sma200"]) as f:
                last = dt.date.fromisoformat(json.load(f)["last_day"])
            line = trend.daily_all(lambda m: None, get=get, paths=paths, today=last + dt.timedelta(days=2))
            self.assertEqual(line, f"{trend.WAITING} for the {last + dt.timedelta(days=1)} close: Trend wallet")
            self.assertIsNone(trend.daily_all(lambda m: None, get=get, paths=paths, today=last + dt.timedelta(days=1)))



class HoldAndBasketTests(unittest.TestCase):
    """Hold wallet (the just-hold yardstick) and the quiet 20-coin breakout basket (added 2026-12-08)."""
    def test_hold_buys_once_and_never_sells(self):
        s, sent = trend.new_state(), []
        line = trend.step(s, closes([100.0]), sent.append, "hold")
        self.assertIn("bought BTC", line)
        self.assertTrue(all(m.startswith("📈 Hold wallet (paper)") for m in sent))
        crash = closes([100.0, 10.0])
        line = trend.step(s, crash, sent.append, "hold")
        self.assertNotIn("sold", line)
        self.assertGreater(s["slots"]["BTC"]["qty"], 0)
        self.assertEqual(len(sent), 3)                     # one buy per coin, then nothing

    def test_basket_skips_coins_without_todays_price(self):
        s = trend.new_state(trend.BASKET)
        data = {"BTC": series([100.0] * 20 + [101.0]), "ETH": series([100.0] * 20 + [99.0]),
                "SOL": series([100.0] * 19 + [101.0])}     # SOL is a day behind
        line = trend.step(s, data, lambda m: None, "breakout", "Breakout basket", strict=False)
        self.assertIn("bought BTC", line)
        self.assertIn("SOL no price", line)
        self.assertEqual(s["slots"]["SOL"]["qty"], 0)
        self.assertIn("of 20 coins held", line)

    def wallets(self, d):
        return {"hold": dict(trend.WALLETS["hold"], file=os.path.join(d, "h.json")),
                "basket": dict(trend.WALLETS["basket"], file=os.path.join(d, "k.json"))}

    def kraken(self, prices):
        calls = []
        def get(url, params):
            calls.append(params["pair"])
            out = [[1767225600 + i * 86400, "1", "1", "1", str(p), "1", "1", 1] for i, p in enumerate(prices)]
            return {"error": [], "result": {"X": out + [out[-1]], "last": 1}}
        return get, calls

    def test_basket_sends_one_digest_and_hold_is_loud(self):
        sent = []
        with tempfile.TemporaryDirectory() as d:
            w = self.wallets(d)
            get, calls = self.kraken([100.0] * 20 + [101.0])
            trend.daily_all(sent.append, get=get, wallets=w)           # both start quietly
            self.assertEqual(sent, [])
            get, calls = self.kraken([100.0] * 20 + [101.0, 130.0])
            line = trend.daily_all(sent.append, get=get, wallets=w)
            self.assertIn("breakout basket", line)
            self.assertIn("20 of 20 coins held", line)
            basket = [m for m in sent if "Breakout basket" in m]
            self.assertEqual(len(basket), 1)                       # 20 buys, one message
            self.assertIn("bought BTC at $130.00", basket[0])
            self.assertIn("holding 20 of 20", basket[0])
            self.assertEqual(len(sent) - 1, 3)                     # plus the hold wallet's 3 buys
            self.assertEqual(len(set(calls)), 20)                  # one download per coin
            get, calls = self.kraken([100.0] * 20 + [101.0, 130.0, 131.0])
            sent.clear()
            trend.daily_all(sent.append, get=get, wallets=w)
            self.assertEqual(sent, [])                             # no trades: no basket message

    def test_digest_lists_sells_with_result(self):
        s = trend.new_state({"BTC": "x", "DOGE": "y"})
        s["last_day"] = "2026-12-10"
        s["log"] = [{"day": "2026-12-10", "coin": "DOGE", "side": "SELL", "price": 0.1234, "pnl": -0.5},
                    {"day": "2026-12-09", "coin": "BTC", "side": "BUY", "price": 50000.0}]
        msg = trend.digest(s, "Breakout basket")
        self.assertIn("sold DOGE at $0.1234 (-$0.50)", msg)
        self.assertNotIn("BTC", msg)

    def test_saves_how_close_each_coin_is_to_its_rule(self):
        s = trend.new_state()
        trend.step(s, closes([100.0] * 199 + [90.0]), lambda m: None)
        self.assertEqual(s["watch"]["BTC"], {"day": series([0] * 200)[-1][0], "close": 90.0, "sma200": 99.95})
        b = trend.new_state()
        trend.step(b, closes([100.0] * 10 + [120.0] + [100.0] * 9 + [80.0] * 10 + [90.0]), lambda m: None, "breakout")
        self.assertEqual((b["watch"]["ETH"]["high20"], b["watch"]["ETH"]["low10"]), (120.0, 80.0))
        h = trend.new_state()
        trend.step(h, closes([100.0]), lambda m: None, "hold")
        self.assertNotIn("watch", h)

    def test_no_download_once_every_wallet_decided_yesterday(self):
        import datetime as dt
        with tempfile.TemporaryDirectory() as d:
            w = self.wallets(d)
            get, calls = self.kraken([100.0] * 20 + [101.0])
            trend.daily_all(lambda m: None, get=get, wallets=w)
            with open(w["hold"]["file"]) as f:
                last = json.load(f)["last_day"]
            today = dt.date.fromisoformat(last) + dt.timedelta(days=1)
            get2, calls2 = self.kraken([100.0] * 22)
            self.assertIsNone(trend.daily_all(lambda m: None, get=get2, wallets=w, today=today))
            self.assertEqual(calls2, [])                           # nothing new to decide: no Kraken calls

    def kraken_by_pair(self, prices, short=()):
        """Like kraken(), but the pairs in `short` end a day earlier (no price for the latest day)."""
        def get(url, params):
            p = prices[:-1] if params["pair"] in short else prices
            out = [[1767225600 + i * 86400, "1", "1", "1", str(x), "1", "1", 1] for i, x in enumerate(p)]
            return {"error": [], "result": {"X": out + [out[-1]], "last": 1}}
        return get

    def test_basket_tracks_holding_its_own_coins(self):
        """Reporting only (2026-12-12, quant review): the basket's yardstick is holding its own 20 coins from its
        first decision close (one buy fee), not the 3-coin hold wallet. It never changes a trade."""
        flat = [100.0] * 21
        with tempfile.TemporaryDirectory() as d:
            w = self.wallets(d)
            trend.daily_all(lambda m: None, get=self.kraken_by_pair(flat), wallets=w)            # starts quietly
            trend.daily_all(lambda m: None, get=self.kraken_by_pair(flat + [100.0]), wallets=w)  # first decision
            s = trend.load(w["basket"]["file"], trend.BASKET)
            self.assertEqual(s["hold_ref"]["day"], s["history"][1]["day"])
            self.assertEqual(len(s["hold_ref"]["start"]), 20)
            self.assertAlmostEqual(s["history"][-1]["hold_equity"], 200 * (1 - trend.OLD_COST))  # bought, flat
            trend.daily_all(lambda m: None, get=self.kraken_by_pair(flat + [100.0, 50.0], short={"XDGUSD"}),
                            wallets=w)
            s = trend.load(w["basket"]["file"], trend.BASKET)
            self.assertEqual(s["history"][-1]["equity"], 200.0)                  # the basket itself stayed in cash
            # 19 coins halved; DOGE had no price that day, so it keeps its last one
            self.assertAlmostEqual(s["history"][-1]["hold_equity"], (19 * 0.5 + 1) * 10 * (1 - trend.OLD_COST))
            self.assertNotIn("hold_ref", trend.load(w["hold"]["file"]))          # only the basket has one

    def test_basket_values_a_coin_without_todays_price_at_its_last_close(self):
        """Since 2026-12-12 (quant review): not at its buy price."""
        s, quiet = trend.new_state({"BTC": "x", "DOGE": "y"}), (lambda m: None)
        up = [100.0] * 20 + [101.0]                                              # a 20-day high: both bought
        trend.step(s, {"BTC": series(up), "DOGE": series(up)}, quiet, "breakout", "Breakout basket", strict=False)
        trend.step(s, {"BTC": series(up + [110.0]), "DOGE": series(up + [120.0])}, quiet, "breakout",
                   "Breakout basket", strict=False)
        line = trend.step(s, {"BTC": series(up + [110.0, 110.0]), "DOGE": series(up + [120.0])}, quiet,
                          "breakout", "Breakout basket", strict=False)               # DOGE: no price today
        self.assertIn("DOGE no price", line)
        qty = 10 * (1 - trend.COST) / 101.0
        self.assertAlmostEqual(s["history"][-1]["equity"], qty * 110.0 + qty * 120.0, places=3)

    def test_own_hold_never_breaks_a_wallet(self):
        s = trend.new_state(trend.BASKET)
        s["history"] = [{"day": "2026-12-07", "equity": 200.0}, {"day": "2026-12-08", "equity": 200.0}]
        s["hold_ref"] = "broken"
        trend.track_own_hold(s, {"BTC": [("2026-12-08", 1.0)]})                 # must not raise
        self.assertNotIn("hold_equity", s["history"][-1])
        trend.track_own_hold(trend.new_state(trend.BASKET), {})                 # no decision yet: nothing to do


class FiftyDayWalletTests(unittest.TestCase):
    """The 50-day wallet (added 2026-12-10): the AI trading course's rule, run next to the other wallets."""
    def test_buys_above_and_sells_below_the_50_day_average(self):
        s, sent = trend.new_state(), []
        up = [100.0] * 49 + [120.0]
        line = trend.step(s, closes(up), sent.append, "sma50")
        self.assertTrue(line.startswith("50-day wallet"))
        self.assertIn("bought BTC", line)
        self.assertTrue(all(m.startswith("📈 50-day wallet (paper)") for m in sent))
        self.assertIn("50-day average ($100.40)", sent[0])
        self.assertIn("AI trading course", sent[0])
        self.assertEqual(s["watch"]["BTC"]["sma50"], 100.4)
        line = trend.step(s, closes(up + [90.0]), sent.append, "sma50")
        self.assertIn("sold BTC", line)
        self.assertEqual(s["slots"]["BTC"]["qty"], 0)
        self.assertAlmostEqual(s["slots"]["BTC"]["cash"], 10 * (1 - trend.COST) / 120 * 90 * (1 - trend.COST))

    def test_needs_50_days(self):
        s = trend.new_state()
        line = trend.step(s, closes([100.0] * 30 + [120.0]), lambda m: None, "sma50")
        self.assertIn("not enough history", line)
        self.assertEqual(s["slots"]["BTC"]["qty"], 0)

    def test_added_next_to_the_other_wallets_without_changing_them(self):
        self.assertEqual(list(trend.WALLETS), ["trend", "breakout", "sma50", "hold", "basket"])
        self.assertEqual({k: (w["rule"], w["label"]) for k, w in trend.WALLETS.items() if k != "sma50"},
                         {"trend": ("sma200", "Trend wallet"), "breakout": ("breakout", "Breakout wallet"),
                          "hold": ("hold", "Hold wallet"), "basket": ("breakout", "Breakout basket")})
        self.assertEqual((trend.SMA_DAYS, trend.BRK_HIGH, trend.BRK_LOW), (200, 20, 10))
        w = trend.WALLETS["sma50"]
        self.assertEqual((w["coins"], w["strict"], w["loud"]), (trend.COINS, True, True))
        self.assertNotEqual(w["file"], trend.WALLETS["trend"]["file"])

    def test_starts_quietly_then_trades_at_the_next_close(self):
        sent = []
        with tempfile.TemporaryDirectory() as d:
            paths = {"sma50": os.path.join(d, "f.json")}
            def kraken(n):
                def get(url, params):
                    out = [[1767225600 + i * 86400, "1", "1", "1", str(p), "1", "1", 1] for i, p in enumerate(n)]
                    return {"error": [], "result": {"X": out + [out[-1]], "last": 1}}
                return get
            rows = [100.0] * 60
            self.assertIn("50-day wallet started", trend.daily_all(sent.append, get=kraken(rows), paths=paths))
            self.assertEqual(sent, [])                         # no trade at an old close
            line = trend.daily_all(sent.append, get=kraken(rows + [130.0]), paths=paths)
            self.assertIn("bought BTC", line)
            self.assertEqual(len(sent), 3)

    def test_kraken_download_keeps_highs_and_lows_for_the_chart_read(self):
        trend.OHLC.clear()
        rows = [[1767225600 + i * 86400, "9", str(110 + i), str(90 + i), str(100 + i), "1", "1", 1] for i in range(3)]
        got = trend.kraken_closes("XBTUSD", lambda u, p: {"error": [], "result": {"X": rows, "last": 1}})
        self.assertEqual([c for _, c in got], [100.0, 101.0])            # the unfinished last candle is dropped
        self.assertEqual(trend.OHLC["XBTUSD"], [(got[0][0], 110.0, 90.0, 100.0), (got[1][0], 111.0, 91.0, 101.0)])
        bad = [[1767225600, "9", None, "x", "100", "1", "1", 1], [1767312000, "9", "1", "1", "101", "1", "1", 1]]
        got = trend.kraken_closes("ETHUSD", lambda u, p: {"error": [], "result": {"X": bad, "last": 1}})
        self.assertEqual([c for _, c in got], [100.0])                    # bad highs/lows never block the wallets
        self.assertNotIn("ETHUSD", trend.OHLC)
        trend.OHLC.clear()


class KrakenPacingTests(unittest.TestCase):
    """Kraken asks for about one public call per second, and a bot run must never be held up for long."""
    def answer(self, prices=(100.0, 101.0)):
        out = [[1767225600 + i * 86400, "1", "1", "1", str(p), "1", "1", 1] for i, p in enumerate(prices)]
        return {"error": [], "result": {"X": out + [out[-1]], "last": 1}}

    def test_calls_are_paced_and_failed_coins_asked_again(self):
        calls, sleeps, busy = [], [], {"ETHUSD"}
        def get(url, params):
            calls.append(params["pair"])
            if params["pair"] in busy:
                busy.discard(params["pair"])
                return {"error": ["EGeneral:Too many requests"]}
            return self.answer()
        out = trend.fetch_closes(trend.COINS, get, sleep=sleeps.append)
        self.assertTrue(all(out.values()))                     # ETH came back on the second ask
        self.assertEqual(calls, ["XBTUSD", "ETHUSD", "SOLUSD", "ETHUSD"])
        self.assertEqual(len(sleeps), 3)                       # a pause before every call after the first
        self.assertTrue(all(x >= trend.PAUSE for x in sleeps))

    def test_stops_when_kraken_does_not_answer(self):
        calls = []
        def get(url, params):
            calls.append(params["pair"])
            return None
        out = trend.fetch_closes(trend.BASKET, get, sleep=lambda s: None)
        self.assertEqual(calls, ["XBTUSD"])                    # BTC failed: nothing else is asked this run
        self.assertFalse(any(out.values()))

    def test_never_holds_up_the_run_for_long(self):
        t = [0.0]
        def get(url, params):
            t[0] += 30.0                                       # every answer takes 30 seconds
            return self.answer()
        out = trend.fetch_closes(trend.BASKET, get, sleep=lambda s: None, clock=lambda: t[0])
        self.assertTrue(out["BTC"] and out["ETH"] and out["SOL"])   # the 3-coin wallets' coins come first
        self.assertLessEqual(len([v for v in out.values() if v]), trend.FETCH_BUDGET // 30 + 1)

    def test_basket_waits_when_many_prices_are_missing(self):
        with tempfile.TemporaryDirectory() as d:
            w = {"basket": dict(trend.WALLETS["basket"], file=os.path.join(d, "k.json"))}
            ok = {"XBTUSD", "ETHUSD", "SOLUSD", "XRPUSD", "ADAUSD"}          # only 5 of 20 answer
            def get(url, params):
                return self.answer() if params["pair"] in ok else {"error": ["EGeneral:Too many requests"]}
            line = trend.daily_all(lambda m: None, get=get, wallets=w)
            self.assertTrue(line.startswith(f"{trend.WAITING} for the "), line)
            self.assertTrue(line.endswith("close: Breakout basket"), line)
            self.assertFalse(os.path.exists(w["basket"]["file"]))           # not even started: next run

    def test_tests_fake_downloads_are_not_paced(self):
        import time
        with tempfile.TemporaryDirectory() as d:
            w = {"basket": dict(trend.WALLETS["basket"], file=os.path.join(d, "k.json"))}
            t0 = time.monotonic()
            trend.daily_all(lambda m: None, get=lambda u, p: self.answer(), wallets=w)
            self.assertLess(time.monotonic() - t0, 2)


if __name__ == "__main__":
    unittest.main()
