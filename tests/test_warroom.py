import base64
import json
import os
import tempfile
import unittest

from warroom import feed


class FakeResp:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body or {}

    def json(self):
        return self._b


class FakeGitHub:
    """Stands in for requests: keeps one file, enforces the sha check like GitHub does."""
    def __init__(self, data=None, fail=False):
        self.data, self.sha, self.puts, self.fail = data, ("s0" if data else None), 0, fail

    def get(self, url, **kw):
        if self.data is None:
            return FakeResp(404)
        return FakeResp(200, {"sha": self.sha, "content": base64.b64encode(json.dumps(self.data).encode()).decode()})

    def put(self, url, json=None, **kw):
        if self.fail:
            raise OSError("network down")
        if json.get("sha") != self.sha:
            return FakeResp(409)
        self.puts += 1
        self.data = __import__("json").loads(base64.b64decode(json["content"]))
        self.sha = f"s{self.puts}"
        return FakeResp(200, {"content": {"sha": self.sha}})


class Scripts(unittest.TestCase):
    def test_crypto_buy(self):
        e = feed.crypto_trade_event({"time": "2026-12-05T21:59:22+00:00", "action": "BUY", "symbol": "QI", "usd": "2.02",
                                     "price": "0.002091", "reason": "signal 52.4 (1h +5.7%, 7336 buys / 3042 sells, vol $32,593/h); sell test ok (round trip -1.4%); news check skipped"})
        self.assertEqual(e["v"], "go")
        self.assertIn("Signal 52.4", e["lines"][1][1])
        self.assertIn("$0.002091", e["lines"][-1][1])

    def test_crypto_sell_and_reject(self):
        s = feed.crypto_trade_event({"time": "t", "action": "SELL", "symbol": "BRUH", "pnl_pct": "-48.6", "pnl_usd": "-0.98", "reason": "stop-loss"})
        self.assertEqual(s["v"], "loss")
        r = feed.crypto_reject_event({"time": "t", "symbol": "CARDS", "price": "0.1288", "liquidity": "2593725",
                                      "stage": "rug_checker", "reason": "RugCheck danger: Single holder ownership; one wallet holds 54.5%"})
        self.assertEqual(r["v"], "kill")
        self.assertIn("54.5%", r["lines"][2][1])

    def test_void(self):
        b = feed.void_event({"t": 1796519796946, "side": "BUY", "sym": "Pois", "usd": 50, "price": 0.0013643,
                             "why": "Dip: 5m -16.9%, score 85, price 0s old", "a": "x"},
                            {"f": {"liq": 100405, "age": 629030}}, {"minScore": 78, "maxPos": 4}, 1)
        self.assertIn("16.9%", b["lines"][0][1])
        s = feed.void_event({"t": 1, "side": "SELL", "sym": "QI", "pnl": -11.35, "why": "Stop loss", "held_min": 15, "cost": 50})
        self.assertEqual(s["v"], "loss")
        self.assertIsNone(feed.void_cull({}, 1))
        self.assertEqual(feed.void_cull({"do not buy": 5, "old price": 2}, 1)["lines"][0][0], "saf")


class FeedFile(unittest.TestCase):
    def test_off_without_token(self):
        f = feed.Feed("void", token="", repo="")
        self.assertFalse(f.on)
        self.assertFalse(f.publish([{"id": "a", "t": "1"}]))

    def test_publish_merges_and_retries_on_conflict(self):
        gh = FakeGitHub({"bot": "void", "events": [{"id": "old", "t": "0"}], "marks": {"t": 5}})
        f = feed.Feed("void", token="x", repo="o/r", session=gh)
        gh.sha = "someone-else"                       # another save landed in between
        self.assertTrue(f.publish([{"id": "new", "t": "1"}], marks={"t": 9}))
        self.assertEqual([e["id"] for e in gh.data["events"]], ["old", "new"])
        self.assertEqual(gh.data["marks"]["t"], 9)

    def test_errors_never_raise(self):
        f = feed.Feed("void", token="x", repo="o/r", session=FakeGitHub(fail=True))
        self.assertFalse(f.publish([{"id": "a", "t": "1"}]))

    def test_void_live_only_new_entries(self):
        gh = FakeGitHub()
        s = {"log": [{"t": 10, "side": "BUY", "sym": "OLD", "usd": 50, "price": 1, "why": "Dip: 5m -12.0%, score 85"}], "pos": {}, "rules": {}}
        live = feed.VoidLive(s, feed.Feed("void", token="x", repo="o/r", session=gh))
        live.sync(s)
        self.assertEqual(gh.puts, 0)                  # nothing new since start
        s["log"].insert(0, {"t": 20, "side": "SELL", "sym": "NEW", "pnl": 2, "why": "Max hold", "held_min": 120})
        live.sync(s)
        live.sync(s)
        self.assertEqual(gh.puts, 1)
        self.assertEqual(gh.data["events"][-1]["sym"], "NEW")

    def test_crypto_live(self):
        d = tempfile.mkdtemp()
        hdr = "time,action,symbol,mint,usd,price,pnl_usd,pnl_pct,peak_pct,reason,url\n"
        with open(os.path.join(d, "trades.csv"), "w") as f:
            f.write(hdr + "2026-01-01T00:00:00+00:00,BUY,A,m,2.02,1,,,,x,u\n")
        gh = FakeGitHub()
        live = feed.CryptoLive(d, feed.Feed("crypto", token="x", repo="o/r", session=gh))
        live.sync()
        self.assertEqual(gh.puts, 0)
        with open(os.path.join(d, "trades.csv"), "a") as f:
            f.write("2026-01-02T00:00:00+00:00,SELL,A,m,3,,+1,+50,+50,take profit,u\n")
        live.sync()
        self.assertEqual(gh.data["events"][-1]["v"], "win")


if __name__ == "__main__":
    unittest.main()
