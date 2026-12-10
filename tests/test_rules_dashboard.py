"""Offline tests for rules/dashboard_export.py (reporting only). Run: python -m unittest tests.test_rules_dashboard"""
import json
import pathlib
import tempfile
import unittest

from rules import dashboard_export as de

RUNS = """2026-12-07 not approved | No approved rules yet. Not trading.
2026-12-07 ok | Equity $100,000 (+0.00% today, +0.00% since start). | Core: BUY 202 GLD at the open (QQQ below its 200-day).
2026-12-08 ok | Filled: buy 202 GLD at $245.10 (core). | Equity $100,412 (+0.41% today, +0.41% since start). | Sleeve XLI-dip: BUY 70 XLI at the open, stop $130.00.
"""
TRADES = """date,role,id,side,symbol,qty,price,ret,why
2026-12-08,core,,buy,GLD,202,245.1,,core switch
2026-12-12,sleeve,XLI-dip,sell,XLI,70,145.0,0.0312,rule exit
2026-12-15,sleeve,XLI-dip,sell,XLI,70,140.0,-0.0200,stop
"""
APPROVED = {"synthetic": False, "backtester_ok": True, "core_ok": True, "fingerprint": "abc",
            "core": {"engine": "QQQ", "safe": "GLD", "n": 200}, "sleeves": [{"id": "XLI-dip", "ticker": "XLI", "kind": "dip"}]}


class TestDashboard(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        (self.tmp / "runs.log").write_text(RUNS)
        (self.tmp / "trades.csv").write_text(TRADES)
        (self.tmp / "state.json").write_text(json.dumps({"core": {"symbol": "GLD", "qty": 202}, "sleeves": {},
                                                         "pending": [], "start_equity": 100000.0, "peak": 100412.0}))
        (self.tmp / "approved.json").write_text(json.dumps(APPROVED))

    def build(self):
        return de.build(state_dir=self.tmp, approved_path=self.tmp / "approved.json", pause_path=self.tmp / "PAUSE")

    def test_summary_and_equity(self):
        d = self.build()
        self.assertEqual(d["equity"], [["2026-12-07", 100000.0], ["2026-12-08", 100412.0]])
        s = d["summary"]
        self.assertAlmostEqual(s["pnl"], 412.0)
        self.assertEqual((s["closed"], s["wins"], s["losses"]), (2, 1, 1))
        self.assertTrue(s["approved"])
        self.assertFalse(s["paused"])

    def test_watch_uses_last_run(self):
        w = {r["role"]: r for r in self.build()["watch"]}
        self.assertTrue(w["sleeve XLI-dip"]["said"].startswith("Sleeve XLI-dip: BUY"))
        self.assertEqual(w["core engine"]["symbol"], "QQQ")

    def test_newest_trade_first_and_never_raises(self):
        self.assertEqual(self.build()["trades"][0]["why"], "stop")
        self.assertFalse(de.write(path=self.tmp / "x" / "d.json", state_dir=object()))   # bad input -> False, no crash

    def test_spy_yardstick_and_backtest(self):
        st = json.loads((self.tmp / "state.json").read_text())
        st["bench"] = {"symbol": "SPY", "start_date": "2026-12-07",
                       "closes": {"2026-12-07": 500.0, "2026-12-08": 490.0, "2026-12-09": 505.0}}
        (self.tmp / "state.json").write_text(json.dumps(st))
        res = self.tmp / "results"
        res.mkdir()
        (res / "rules_v9_results.md").write_text("LOCKED: account +12.2%/yr, max drop -18.9% | SPY +12.3%/yr, max drop -19.8%\n")
        (self.tmp / "approved.json").write_text(json.dumps({**APPROVED, "version": "v9"}))
        d = de.build(state_dir=self.tmp, approved_path=self.tmp / "approved.json", pause_path=self.tmp / "PAUSE", results_dir=res)
        self.assertEqual(d["bench"], [["2026-12-07", 100000.0], ["2026-12-08", 98000.0], ["2026-12-09", 101000.0]])
        s = d["summary"]
        self.assertEqual((s["spy_equity"], s["spy_change_pct"]), (101000.0, 1.0))
        self.assertAlmostEqual(s["vs_spy_pts"], 0.41 - 1.0)
        self.assertAlmostEqual(s["spy_worst_drop"], -0.02)
        self.assertEqual([c["due"] for c in s["checkpoints"]], ["2027-03-08", "2027-06-07", "2027-12-07"])
        self.assertEqual(s["backtest"], {"version": "v9", "bot_yearly": 12.2, "bot_worst_drop": -18.9,
                                         "spy_yearly": 12.3, "spy_worst_drop": -19.8})

    def test_no_bench_yet_is_fine(self):
        d = self.build()
        self.assertEqual(d["bench"], [])
        self.assertNotIn("spy_equity", d["summary"])

    def test_weekly_review_and_suggestions(self):
        self.assertIsNone(self.build()["review"])
        (self.tmp / "review-2026-12-04.md").write_text("old")
        (self.tmp / "review-2026-12-11.md").write_text(
            "# Rules bot week 2026-12-11\nEquity $100,200.\n\n## Suggestions\n- Rules bot: tighten X\n- Rules bot: watch Y\n")
        r = self.build()["review"]
        self.assertEqual(r["date"], "2026-12-11")
        self.assertEqual(r["text"], "# Rules bot week 2026-12-11\nEquity $100,200.")
        self.assertEqual(r["suggestions"], ["Rules bot: tighten X", "Rules bot: watch Y"])

    def test_parse_review_inline_and_next_heading(self):
        body, sugg = de.parse_review("Top\nSuggestions for Wyatt: change A\n- change B\n## Monthly\nmore")
        self.assertEqual(sugg, ["change A", "change B"])
        self.assertEqual(body, "Top\n## Monthly\nmore")


if __name__ == "__main__":
    unittest.main()
