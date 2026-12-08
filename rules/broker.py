"""Alpaca access for the rules bot. PAPER ONLY: the trading URL is fixed and can't be changed by
settings or environment variables. Uses the SECOND paper account's keys (RULES_ALPACA_API_KEY /
RULES_ALPACA_SECRET_KEY), never the stock team's account: two bots must never share one account."""
import datetime as dt
import os

import pandas as pd
import requests

PAPER_URL = "https://paper-api.alpaca.markets"
DATA_URL = "https://data.alpaca.markets"


class Alpaca:
    def __init__(self, key=None, secret=None):
        self.key = key or os.environ.get("RULES_ALPACA_API_KEY", "")
        self.secret = secret or os.environ.get("RULES_ALPACA_SECRET_KEY", "")
        if not (self.key and self.secret):
            raise RuntimeError("missing RULES_ALPACA_API_KEY / RULES_ALPACA_SECRET_KEY")
        self.h = {"APCA-API-KEY-ID": self.key, "APCA-API-SECRET-KEY": self.secret}

    def _req(self, method, url, **kw):
        assert url.startswith(PAPER_URL) or url.startswith(DATA_URL), "paper only"
        r = requests.request(method, url, headers=self.h, timeout=30, **kw)
        if r.status_code >= 400:
            raise RuntimeError(f"Alpaca {method} {url.split('.markets')[1]} -> {r.status_code}: {r.text[:300]}")
        return r.json() if r.text else {}

    # --- account ---
    def account(self):
        return self._req("GET", f"{PAPER_URL}/v2/account")

    def clock(self):
        return self._req("GET", f"{PAPER_URL}/v2/clock")

    def positions(self):
        return {p["symbol"]: int(float(p["qty"])) for p in self._req("GET", f"{PAPER_URL}/v2/positions")}

    def order(self, oid):
        return self._req("GET", f"{PAPER_URL}/v2/orders/{oid}", params={"nested": "true"})

    def cancel(self, oid):
        try:
            self._req("DELETE", f"{PAPER_URL}/v2/orders/{oid}")
        except RuntimeError as e:
            if "422" not in str(e) and "404" not in str(e):   # already filled/cancelled is fine
                raise

    # --- orders (all market orders submitted after the close fill at the next open) ---
    def buy(self, symbol, qty, stop_price=None):
        body = {"symbol": symbol, "qty": str(int(qty)), "side": "buy", "type": "market",
                "time_in_force": "gtc" if stop_price else "day"}
        if stop_price:
            body["order_class"] = "oto"
            body["stop_loss"] = {"stop_price": f"{stop_price:.2f}"}
        return self._req("POST", f"{PAPER_URL}/v2/orders", json=body)

    def sell(self, symbol, qty):
        body = {"symbol": symbol, "qty": str(int(qty)), "side": "sell", "type": "market", "time_in_force": "day"}
        return self._req("POST", f"{PAPER_URL}/v2/orders", json=body)

    # --- daily bars (split/dividend adjusted, free IEX feed) ---
    def daily_bars(self, symbols, days=520):
        start = (dt.date.today() - dt.timedelta(days=days)).isoformat()
        rows, token = [], None
        while True:
            params = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start,
                      "adjustment": "all", "feed": "iex", "limit": 10000}
            if token:
                params["page_token"] = token
            j = self._req("GET", f"{DATA_URL}/v2/stocks/bars", params=params)
            for sym, bars in (j.get("bars") or {}).items():
                for b in bars:
                    rows.append((sym, b["t"][:10], b["o"], b["h"], b["l"], b["c"]))
            token = j.get("next_page_token")
            if not token:
                break
        df = pd.DataFrame(rows, columns=["sym", "date", "o", "h", "l", "c"])
        df["date"] = pd.to_datetime(df["date"])
        return {k: df.pivot(index="date", columns="sym", values=v).sort_index()
                for k, v in (("O", "o"), ("H", "h"), ("L", "l"), ("C", "c"))}
