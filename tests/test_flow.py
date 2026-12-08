"""Offline tests for the homemade options-flow rules (flow/signals.py). No network, no keys.
Run:  python -m unittest tests.test_flow -v"""
import datetime as dt
import unittest

import numpy as np

from flow import signals as fs


def cal_days(start="2025-01-06", n=60):
    d = np.arange(np.datetime64(start, "D"), np.datetime64(start, "D") + np.timedelta64(3 * n, "D"))
    return d[np.is_busday(d)][:n]


def contract(cal, closes, start=0, opens=None, highs=None, lows=None, vols=None):
    c = np.asarray(closes, float)
    o = np.asarray(opens if opens is not None else c, float)
    h = np.asarray(highs if highs is not None else np.maximum(o, c), float)
    lo = np.asarray(lows if lows is not None else np.minimum(o, c), float)
    v = np.asarray(vols if vols is not None else [100] * len(c), float)
    return fs.dense(cal, cal[start:start + len(c)], o, h, lo, c, v)


class TestOcc(unittest.TestCase):
    def test_round_trip(self):
        s = fs.occ_symbol("NVDA", dt.date(2025, 1, 17), 150)
        self.assertEqual(s, "NVDA250117C00150000")
        self.assertEqual(fs.occ_parse(s), ("NVDA", dt.date(2025, 1, 17), "C", 150.0))
        self.assertEqual(fs.occ_parse("F250117C00012500")[3], 12.5)

    def test_bad_symbol(self):
        with self.assertRaises(ValueError):
            fs.occ_parse("AAPL")


class TestExits(unittest.TestCase):
    def setUp(self):
        self.cal = cal_days()
        self.exp = dt.date(2025, 6, 20)

    def test_no_fill_without_a_bar(self):
        D = contract(self.cal, [1.0, 1.1], start=0)
        self.assertIsNone(fs.simulate(D, self.cal, 5, self.exp))

    def test_costs_on_both_sides(self):
        D = contract(self.cal, [1.0] * 12)
        t = fs.simulate(D, self.cal, 0, self.exp)
        self.assertEqual(t["why"], "TIME")                       # 10 trading days, flat price
        self.assertAlmostEqual(t["ret"], 0.97 / 1.03 - 1)
        self.assertEqual(t["exit_pos"], 9)

    def test_stop_inside_the_day(self):
        D = contract(self.cal, [1.0, 0.9, 0.8], lows=[1.0, 0.5, 0.8])
        t = fs.simulate(D, self.cal, 0, self.exp)
        self.assertEqual(t["why"], "STOP")
        self.assertAlmostEqual(t["sell"], 1.03 * 0.60 * 0.97)

    def test_gap_through_stop_sells_at_open(self):
        D = contract(self.cal, [1.0, 0.4, 0.4], opens=[1.0, 0.4, 0.4])
        t = fs.simulate(D, self.cal, 0, self.exp)
        self.assertEqual(t["why"], "STOP")
        self.assertAlmostEqual(t["sell"], 0.4 * 0.97)

    def test_cap(self):
        D = contract(self.cal, [1.0, 1.5, 1.6], highs=[1.0, 2.2, 1.6])
        t = fs.simulate(D, self.cal, 0, self.exp)
        self.assertEqual(t["why"], "CAP")
        self.assertAlmostEqual(t["sell"], 1.03 * 2.0 * 0.97)

    def test_stop_and_cap_same_day_assumes_stop(self):
        D = contract(self.cal, [1.0, 1.0], highs=[1.0, 2.5], lows=[1.0, 0.5])
        self.assertEqual(fs.simulate(D, self.cal, 0, self.exp)["why"], "STOP")

    def test_give_back(self):
        D = contract(self.cal, [1.0, 1.7, 1.3])     # +65% close, then gives back more than half of the gain
        t = fs.simulate(D, self.cal, 0, self.exp)
        self.assertEqual(t["why"], "GIVEBK")
        self.assertEqual(t["exit_pos"], 2)

    def test_out_before_expiry(self):
        exp = self.cal[6].astype(object) + dt.timedelta(days=3)
        D = contract(self.cal, [1.0] * 8)
        self.assertEqual(fs.simulate(D, self.cal, 0, exp)["why"], "EXPIRY")

    def test_contract_stops_trading(self):
        D = contract(self.cal, [1.0, 1.1, 1.2])
        t = fs.simulate(D, self.cal, 0, self.exp)
        self.assertEqual(t["why"], "DATA")
        self.assertAlmostEqual(t["sell"], 1.2 * 0.97)


class TestScanner(unittest.TestCase):
    def setUp(self):
        self.cal = cal_days(n=80)
        self.spot = np.full(len(self.cal), 100.0)

    def test_finds_a_spike_and_nothing_else(self):
        v = [100.0] * 20
        v[15] = 3000                                  # 30x normal, $300k+ of premium at $1.10
        c = [1.0] * 15 + [1.1] + [1.1] * 4
        D = contract(self.cal, c, start=10, vols=v)
        exp = self.cal[40].astype(object)             # about 5 weeks out
        hits = fs.scan_contract(D, self.cal, exp, 105.0, self.spot)
        self.assertEqual([h["pos"] for h in hits], [25])
        self.assertAlmostEqual(hits[0]["vol_mult"], 30.0)
        self.assertAlmostEqual(hits[0]["otm"], 0.05)

    def test_option_must_close_up(self):
        v = [100.0] * 20
        v[15] = 3000
        c = [1.0] * 15 + [0.95] + [1.0] * 4
        D = contract(self.cal, c, start=10, vols=v)
        self.assertEqual(fs.scan_contract(D, self.cal, self.cal[40].astype(object), 105.0, self.spot), [])

    def test_strike_and_expiry_limits(self):
        v = [100.0] * 20
        v[15] = 3000
        c = [1.0] * 15 + [1.1] * 5
        D = contract(self.cal, c, start=10, vols=v)
        self.assertEqual(fs.scan_contract(D, self.cal, self.cal[40].astype(object), 130.0, self.spot), [])  # 30% OTM
        self.assertEqual(fs.scan_contract(D, self.cal, self.cal[28].astype(object), 105.0, self.spot), [])  # <7 days

    def test_no_peeking(self):
        v = [100.0] * 20
        v[15] = 3000
        c = [1.0] * 15 + [1.1] + [0.2] * 4            # what happens after the alert must not matter
        D = contract(self.cal, c, start=10, vols=v)
        cut = {k: (val[:16] if k != "p0" else val) for k, val in D.items()}
        exp = self.cal[40].astype(object)
        self.assertEqual([h["pos"] for h in fs.scan_contract(D, self.cal, exp, 105.0, self.spot)],
                         [h["pos"] for h in fs.scan_contract(cut, self.cal, exp, 105.0, self.spot)])


class TestAccount(unittest.TestCase):
    def setUp(self):
        self.cal = cal_days(n=40)

    def cand(self, ticker, pos, grade, exit_pos, ret):
        return {"ticker": ticker, "pos": pos, "grade": grade,
                "trade": {"entry_pos": pos + 1, "exit_pos": exit_pos, "ret": ret, "marks": [(exit_pos, ret)]}}

    def test_slots_one_per_stock_and_best_grade_first(self):
        c = [self.cand("A", 1, 0.9, 5, 0.5), self.cand("A", 2, 0.8, 6, 0.5),      # A already held on day 2
             self.cand("B", 1, 0.2, 4, -0.4), self.cand("C", 1, 0.7, 4, 0.1)]
        log = []
        taken, full, eq = fs.run_account(c, self.cal, max_open=2, log=log)
        self.assertEqual([(t["ticker"], t["pos"]) for t in taken], [("A", 1), ("C", 1)])
        self.assertEqual(full, 1)                                               # B: no slot left
        self.assertEqual(sorted(s for _, s in log), ["BUY", "BUY", "FULL", "HOLDING"])
        self.assertAlmostEqual(eq[-1], fs.START_EQUITY + fs.BUDGET * (0.5 + 0.1))

    def test_slot_frees_after_exit(self):
        c = [self.cand("A", 1, 0.9, 3, 0.1), self.cand("B", 3, 0.9, 6, 0.1)]
        taken, _, _ = fs.run_account(c, self.cal, max_open=1)
        self.assertEqual(len(taken), 2)


class TestGrader(unittest.TestCase):
    def test_learns_direction_from_tune_only(self):
        rng = np.random.default_rng(0)
        alerts = []
        for _ in range(300):
            a = {f: float(rng.random()) for f in fs.FEATURES}
            a["ret"] = a["premium"] - a["otm"] + rng.normal(0, 0.1)
            alerts.append(a)
        m = fs.fit_grader(alerts)
        self.assertEqual(m["premium"]["sign"], 1)
        self.assertEqual(m["otm"]["sign"], -1)
        hi = dict({f: 0.5 for f in fs.FEATURES}, premium=0.99, otm=0.01)
        lo = dict({f: 0.5 for f in fs.FEATURES}, premium=0.01, otm=0.99)
        self.assertGreater(fs.grade(hi, m), fs.grade(lo, m))
        self.assertTrue(0 <= fs.grade(lo, m) <= fs.grade(hi, m) <= 1)

    def test_no_information_gives_half(self):
        m = fs.fit_grader([dict({f: 1.0 for f in fs.FEATURES}, ret=0.1) for _ in range(20)])
        self.assertEqual(fs.grade({f: 1.0 for f in fs.FEATURES}, m), 0.5)


class TestStats(unittest.TestCase):
    def test_profit_factor_and_drop(self):
        st = fs.trade_stats([0.5, -0.25, 0.25, -0.5])
        self.assertAlmostEqual(st["pf"], 1.0)
        self.assertEqual(st["wins"], 2)
        self.assertAlmostEqual(fs.max_drop([100, 120, 90, 130]), -0.25)


if __name__ == "__main__":
    unittest.main()
