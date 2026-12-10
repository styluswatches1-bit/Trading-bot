"""Offline tests for the chart read (chartread/): the AI trading course's chart analysis, info only. No network.
Run:  python3 -m unittest tests.test_chartread -v"""
import csv
import datetime as dt
import math
import os
import tempfile
import unittest

import chartread as cr


def days(n, start="2024-01-01"):
    d0 = dt.date.fromisoformat(start)
    return [(d0 + dt.timedelta(days=i)).isoformat() for i in range(n)]


def sawtooth(cycles, step):
    """Up 14 bars, down 6 bars per cycle; each cycle starts `step` higher (or lower if negative)."""
    out, base = [], 100.0
    for _ in range(cycles):
        out += [base + 10 * i / 14 for i in range(14)] + [base + 10 - 8 * i / 6 for i in range(6)]
        base += step
    return out


class PieceTests(unittest.TestCase):
    def test_swings_find_peaks_and_troughs_without_looking_ahead(self):
        c = [10, 11, 12, 13, 12, 11, 10, 11, 12, 13, 14, 13, 12, 11, 12]
        hi, lo = cr.swings(c, c, 2)
        self.assertEqual(hi, [(3, 13), (10, 14)])
        self.assertEqual(lo, [(6, 10)])          # the dip at index 13 needs 2 more bars before it counts
        hi2, _ = cr.swings([5, 6, 7, 7, 6, 5, 4], [5, 6, 7, 7, 6, 5, 4], 2)
        self.assertEqual(hi2, [(2, 7)])           # a flat top counts once, on its first bar

    def test_trend_from_the_last_two_swings(self):
        self.assertEqual(cr.trend_of([(0, 10), (5, 12)], [(2, 8), (7, 9)]), "up")
        self.assertEqual(cr.trend_of([(0, 12), (5, 10)], [(2, 9), (7, 8)]), "down")
        self.assertEqual(cr.trend_of([(0, 10), (5, 12)], [(2, 9), (7, 8)]), "sideways")
        self.assertEqual(cr.trend_of([(0, 10)], [(2, 9), (7, 8)]), "unclear")

    def test_break_notes(self):
        hi, lo = [(0, 10), (5, 12)], [(2, 8), (7, 9)]
        self.assertEqual(cr.break_note("up", 13, hi, lo), "pushing to new highs")
        self.assertIn("possible turn down", cr.break_note("up", 8.5, hi, lo))
        self.assertIn("possible turn up", cr.break_note("down", 13, hi, lo))
        self.assertEqual(cr.break_note("down", 8.5, hi, lo), "pushing to new lows")
        self.assertEqual(cr.break_note("up", 10, hi, lo), "")

    def test_zones_group_levels_within_the_tolerance(self):
        z = cr.zones([110.2, 100, 101.5, 100.5, 110], 0.01)
        self.assertEqual(z, [{"lo": 100, "hi": 100.5, "touches": 2}, {"lo": 101.5, "hi": 101.5, "touches": 1},
                             {"lo": 110, "hi": 110.2, "touches": 2}])

    def test_nearest_support_resistance_and_52_week_fallbacks(self):
        zs = [{"lo": 90, "hi": 91, "touches": 2}, {"lo": 100, "hi": 100.5, "touches": 3},
              {"lo": 110, "hi": 110, "touches": 1}]
        sup, res, at = cr.nearest(105, zs, 110, 85)
        self.assertEqual((sup["lo"], sup["touches"], res["lo"], res.get("note"), at), (100, 3, 110, "52-wk high", None))
        sup, res, at = cr.nearest(100.2, zs, 110, 85)
        self.assertEqual((sup["lo"], res["lo"], at["lo"]), (90, 110, 100))
        sup, res, at = cr.nearest(120, zs, 118, 85)
        self.assertIsNone(res)                    # at a new 52-week high: nothing above
        self.assertEqual(sup["lo"], 100)          # the nearest zone tested 2+ times beats the nearer 1-touch level
        sup, res, at = cr.nearest(95, [], 118, 85)
        self.assertEqual((sup["lo"], sup["note"], res["lo"], res["note"]), (85, "52-wk low", 118, "52-wk high"))

    def test_ema_and_macd(self):
        self.assertEqual(cr.ema([1, 2, 3, 4, 5], 3), [1, 1.5, 2.25, 3.125, 4.0625])
        line, sig = cr.macd([50.0] * 40)
        self.assertTrue(all(abs(x) < 1e-12 for x in line + sig))
        line, sig = cr.macd([float(i) for i in range(1, 60)])
        self.assertGreater(line[-1], 0)

    def test_weekly_bars_use_iso_weeks(self):
        d = days(9, "2026-12-07")                  # Mon Dec 7 .. Tue Dec 15
        h = [10, 11, 12, 13, 12, 11, 10, 9, 15]
        l = [5, 6, 4, 7, 6, 5, 4.5, 3, 8]
        c = [8, 9, 10, 11, 10, 9, 8, 7, 14]
        self.assertEqual(cr.weekly_bars(d, h, l, c), [("2026-12-07", 13, 4, 8), ("2026-12-14", 15, 3, 14)])


class ReadTests(unittest.TestCase):
    def test_uptrend_reads_up_with_levels_and_text(self):
        c = sawtooth(16, 2.0)
        r = cr.read("TEST", days(len(c)), [x * 1.002 for x in c], [x * 0.998 for x in c], c, lookback=365)
        self.assertEqual(r["trend"], "up")
        self.assertEqual(r["weekly"], "up")
        self.assertTrue(r["agree"])
        self.assertTrue(r["text"].startswith("TEST $"))
        self.assertIn("uptrend (weekly too)", r["text"])
        self.assertIn("MACD 3/10/16", r["text"])
        self.assertIn(r["macd"], ("up", "down"))
        self.assertTrue(r["support"] is None or r["support"]["hi"] < r["close"])
        self.assertTrue(r["resistance"] is None or r["resistance"]["lo"] > r["close"])
        self.assertEqual(r["day"], days(len(c))[-1])

    def test_downtrend_then_a_jump_is_a_possible_turn(self):
        c = sawtooth(14, -2.0)
        r = cr.read("DOWN", days(len(c)), c, c, c)
        self.assertEqual(r["trend"], "down")
        self.assertEqual(r["note"], "")
        jump = c + [r["swing_high"] * 1.05]
        r2 = cr.read("DOWN", days(len(jump)), jump, jump, jump)
        self.assertEqual(r2["trend"], "down")
        self.assertIn("possible turn up", r2["note"])

    def test_short_or_broken_data(self):
        self.assertIsNone(cr.read("X", days(30), [1.0] * 30, [1.0] * 30, [1.0] * 30))
        c = sawtooth(8, 1.0)
        c[10], c[20] = None, float("nan")
        r = cr.read("X", days(len(c)), [None] * len(c), [float("nan")] * len(c), c)
        self.assertIsNotNone(r)                    # missing highs/lows fall back to the close; bad closes are skipped

    def test_same_input_same_read(self):
        c = sawtooth(12, 1.5)
        a = cr.read("A", days(len(c)), c, c, c)
        b = cr.read("A", days(len(c)), list(c), list(c), list(c))
        self.assertEqual(a, b)

    def test_price_format(self):
        self.assertEqual(cr.px(93410.4), "$93,410")
        self.assertEqual(cr.px(612.304), "$612.30")
        self.assertEqual(cr.px(0.123456), "$0.1235")
        self.assertEqual(cr.zone_text({"lo": 100.0, "hi": 102.0, "touches": 3}), "$100.00-$102.00 (3 touches)")
        self.assertEqual(cr.zone_text({"lo": 100.0, "hi": 100.0, "touches": 1, "note": "52-wk high"}),
                         "$100.00 (52-wk high)")


class HistoryTests(unittest.TestCase):
    def test_history_adds_each_day_and_asset_once(self):
        c = sawtooth(8, 1.0)
        r = cr.read("A", days(len(c)), c, c, c)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "sub", "chart_reads.csv")
            self.assertEqual(cr.append_history(p, [r]), 1)
            self.assertEqual(cr.append_history(p, [r]), 0)
            with open(p, newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["asset"], "A")
            self.assertEqual(set(rows[0]), set(cr.FIELDS))
            self.assertTrue(math.isclose(float(rows[0]["close"]), r["close"]))

    def test_block(self):
        self.assertIsNone(cr.block([]))
        self.assertIsNone(cr.block(None))
        out = cr.block([{"text": "A line"}, None, {"text": "B line"}])
        self.assertEqual(out.splitlines(), [cr.TITLE, "A line", "B line"])


if __name__ == "__main__":
    unittest.main()
