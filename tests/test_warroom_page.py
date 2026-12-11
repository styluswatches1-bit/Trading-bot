"""The War Room page (docs/index.html) reads the live bots' dashboard files (since 2026-12-11).

These checks catch a dashboard field being renamed or a new crypto wallet the page has no fighter for. They only read
files; the page itself was checked in a browser. Not run by the bots' workflows, so a page problem never blocks a run.
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "index.html"

# The fields the page reads from each file.
STOCK = {
    "summary": {"updated_at", "equity", "change_pct", "vs_spy_pts", "closed", "last_run", "paused"},
    "trades": {"date", "role", "id", "side", "symbol", "qty", "price", "ret", "why"},
    "holdings": {"symbol", "qty"},
    "watch": {"symbol", "role", "rule", "said"},
    "last_run": {"date", "status", "msgs"},
}
CRYPTO = {
    "summary": {"updated_at", "total", "change_pct", "held", "coins", "trades", "last_close"},
    "wallets": {"wallet", "key", "rule", "value", "change_pct", "held", "held_list"},
    "trades": {"wallet", "day", "coin", "side", "price", "pnl"},
    "watch": {"wallet", "coin", "held", "rule", "buy_at", "sell_at", "to_buy_pct", "to_sell_pct"},
}


def script():
    html = PAGE.read_text()
    return re.search(r"<script>(.*)</script>", html, re.S).group(1)


class WarRoomPage(unittest.TestCase):
    def test_reads_the_live_dashboards(self):
        js = script()
        self.assertIn("'rules/state/dashboard.json'", js)
        self.assertIn("'crypto/state/dashboard.json'", js)
        self.assertNotIn("warroom/live/crypto.json", js)     # the deleted meme-coin bot's feed
        self.assertNotIn("TRADE-LOG.md", js)                 # the retired agent stock bot's log

    def check(self, data, fields, name):
        for key, want in fields.items():
            part = data.get(key)
            self.assertIsNotNone(part, f"{name}: no '{key}'")
            rows = part if isinstance(part, list) else [part]
            for row in rows[:20]:
                missing = want - set(row)
                self.assertFalse(missing, f"{name} {key} is missing {sorted(missing)}")

    def test_stock_dashboard_has_what_the_page_reads(self):
        self.check(json.loads((ROOT / "rules/state/dashboard.json").read_text()), STOCK, "stock dashboard")

    def test_crypto_dashboard_has_what_the_page_reads(self):
        data = json.loads((ROOT / "crypto/state/dashboard.json").read_text())
        self.check(data, CRYPTO, "crypto dashboard")
        cast = re.search(r"crypto:\{.*?cast:\{(.*?)\},\s*order:\[(.*?)\]", script(), re.S)
        fighters = set(re.findall(r"(\w+):\['", cast.group(1)))
        order = set(re.findall(r"'(\w+)'", cast.group(2)))
        self.assertEqual(fighters, order)
        for w in data["wallets"]:
            self.assertIn(w["key"], fighters, f"the War Room has no fighter for the {w['wallet']}: add it to ROOMS.crypto")


if __name__ == "__main__":
    unittest.main()
