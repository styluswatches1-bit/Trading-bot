"""Alpaca access for the rules bot. PAPER ONLY: the trading URL is fixed and can't be changed by
settings or environment variables. Keys: ALPACA_API_KEY / ALPACA_SECRET_KEY (Wyatt's paper account,
which only this bot trades since the Claude stock team was retired on Dec 7, 2026)."""
import datetime as dt
import os

import pandas as pd
import requests

PAPER_URL = "https://paper-api.alpaca.markets"
DATA_URL = "https://data.alpaca.markets"
SIP_DELAY = dt.timedelta(minutes=16)   # Alpaca's free data plan serves all-exchange (SIP) bars that end 15+ minutes ago


class Alpaca:
    def __init__(self, key=None, secret=None):
        self.key = key or os.environ.get("ALPACA_API_KEY", "")
        self.secret = secret or os.environ.get("ALPACA_SECRET_KEY", "")
        if not (self.key and self.secret):
            raise RuntimeError("missing ALPACA_API_KEY / ALPACA_SECRET_KEY")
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
    # cid: the bot's own name for an order (Alpaca's client_order_id, e.g. "rb-2026-12-11-core-buy-QQQ"). Alpaca refuses
    # a second order with a name it already has, so a run started twice in one night can't send the same order twice
    # (added 2026-12-11).
    def _send(self, body, cid):
        if cid:
            body["client_order_id"] = cid
        return self._req("POST", f"{PAPER_URL}/v2/orders", json=body)

    def buy(self, symbol, qty, stop_price=None, cid=None):
        body = {"symbol": symbol, "qty": str(int(qty)), "side": "buy", "type": "market",
                "time_in_force": "gtc" if stop_price else "day"}
        if stop_price:
            body["order_class"] = "oto"
            body["stop_loss"] = {"stop_price": f"{stop_price:.2f}"}
        return self._send(body, cid)

    def sell(self, symbol, qty, cid=None):
        body = {"symbol": symbol, "qty": str(int(qty)), "side": "sell", "type": "market", "time_in_force": "day"}
        return self._send(body, cid)

    def stop_sell(self, symbol, qty, stop_price, cid=None):
        """A good-till-cancelled stop: sells `qty` at market if the price falls to `stop_price`. Used to put back a
        sleeve's 8% stop when the one from its buy order is no longer working (added 2026-12-11)."""
        body = {"symbol": symbol, "qty": str(int(qty)), "side": "sell", "type": "stop",
                "stop_price": f"{stop_price:.2f}", "time_in_force": "gtc"}
        return self._send(body, cid)

    def order_by_cid(self, cid):
        """The order the bot sent under this name, or None if Alpaca has none."""
        try:
            return self._req("GET", f"{PAPER_URL}/v2/orders:by_client_order_id", params={"client_order_id": cid})
        except RuntimeError as e:
            if "-> 404:" in str(e):
                return None
            raise

    # --- daily bars (split/dividend adjusted) ---
    def daily_bars(self, symbols, days=520, now=None):
        """Daily bars from all US exchanges (Alpaca's SIP feed), like the official prices the backtests use (yfinance).
        Changed 2026-12-12 (quant review; no rule changed): these were IEX-only bars (one exchange, about 2.5% of
        trading), whose closes can differ by a few cents from the official close, enough to flip RSI(2) < 10 or an
        average crossing on a close call. The free plan serves SIP bars that end 15+ minutes ago, so the request ends
        16 minutes before now (the bot runs hours after the close). If the SIP request fails for any reason, it uses
        IEX bars (the old feed) rather than lose the night: self.feed says which feed was used ("sip" or "iex") and
        self.feed_error why, so the bot can alert. If IEX fails too, the error is raised as before."""
        now = now or dt.datetime.now(dt.timezone.utc)
        end = (now - SIP_DELAY).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.feed_error = None
        try:
            out = self._bars(symbols, days, "sip", end, now)
            self.feed = "sip"
        except (RuntimeError, requests.RequestException) as e:
            self.feed_error = str(e)[:200]
            out = self._bars(symbols, days, "iex", end, now)
            self.feed = "iex"
        return out

    def _bars(self, symbols, days, feed, end, now):
        start = (now.date() - dt.timedelta(days=days)).isoformat()
        rows, token = [], None
        while True:
            params = {"symbols": ",".join(symbols), "timeframe": "1Day", "start": start, "end": end,
                      "adjustment": "all", "feed": feed, "limit": 10000}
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
