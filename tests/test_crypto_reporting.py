"""Crypto wallet reporting added 2026-12-18: the CSV trade log and the drop-from-high warning. Reporting only."""
import csv
import os
import tempfile
import unittest

from crypto import trend


def wallet_state(equities, warned=0):
    s = trend.new_state()
    s["history"] = [{"day": f"2026-12-{i + 1:02d}", "equity": e, "held": []} for i, e in enumerate(equities)]
    s["dd_warned"] = warned
    return s


class DrawdownAlert(unittest.TestCase):
    def run_alert(self, s):
        msgs = []
        trend.drawdown_alert(s, "Trend wallet", msgs.append)
        return msgs

    def test_no_warning_under_ten_percent(self):
        self.assertEqual(self.run_alert(wallet_state([30, 33, 30.5])), [])

    def test_warns_once_per_step(self):
        s = wallet_state([30, 33, 29.5])              # -10.6% from the $33 high
        msgs = self.run_alert(s)
        self.assertEqual(len(msgs), 1)
        self.assertIn("down 11% from its high", msgs[0])
        self.assertIn("Info only", msgs[0])
        self.assertEqual(s["dd_warned"], 10)
        s["history"].append({"day": "2026-12-04", "equity": 29.0, "held": []})
        self.assertEqual(self.run_alert(s), [])        # still in the 10% band: no repeat
        s["history"].append({"day": "2026-12-05", "equity": 26.0, "held": []})
        self.assertEqual(len(self.run_alert(s)), 1)    # -21%: next step
        self.assertEqual(s["dd_warned"], 20)

    def test_new_high_resets(self):
        s = wallet_state([30, 34], warned=10)
        self.assertEqual(self.run_alert(s), [])
        self.assertEqual(s["dd_warned"], 0)

    def test_never_raises(self):
        self.assertEqual(self.run_alert({"history": "bad"}), [])


class Journal(unittest.TestCase):
    def test_writes_rows_with_reason_and_header_once(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "trades.csv")
            s = trend.new_state()
            s["last_day"] = "2026-12-18"
            s["log"] = [{"day": "2026-12-18", "coin": "BTC", "side": "SELL", "price": 50000.0, "pnl": -1.25,
                         "why": "it closed below"},
                        {"day": "2026-12-18", "coin": "ETH", "side": "BUY", "price": 2000.0, "why": "above"},
                        {"day": "2026-12-17", "coin": "SOL", "side": "BUY", "price": 60.0}]
            trend.journal(s, "Trend wallet", path)
            trend.journal(s, "Trend wallet", path)
            with open(path) as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 4)             # 2 trades from the last close, written twice
            self.assertEqual(rows[0]["coin"], "ETH")   # oldest first
            self.assertEqual(rows[1]["pnl"], "-1.25")
            self.assertEqual(rows[1]["why"], "it closed below")

    def test_no_trades_no_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "trades.csv")
            trend.journal(trend.new_state(), "Trend wallet", path)
            self.assertFalse(os.path.exists(path))


if __name__ == "__main__":
    unittest.main()
