"""The crypto bot: small PAPER wallets on BTC, ETH and SOL that decide once a day after the 00:00 UTC daily close
(crypto/trend.py). GitHub Actions runs it every hour:

    python -m crypto.bot

Each run:
  1. trend.daily_all: the trend, breakout, 50-day, hold and basket wallets act on a new daily close, if one is ready
     (otherwise nothing happens; buys and sells go to the crypto Discord). If a wallet still has no prices for
     yesterday's close 6 hours after 00:00 UTC (Kraken down), one alert a day (price_alert, since 2026-12-11).
  2. On a new daily close, the chart read for BTC/ETH/SOL (info only, chartread/; added 2026-12-10) from the same
     download: crypto/state/chart_read.json and chart_reads.csv. No wallet reads it.
  3. Sends crypto/outbox.md once, if the Friday review wrote a new report.
  4. After 8 PM Central, once a day: a short Discord summary of every wallet, the closed-trade scorecard and the
     chart read, then (since 2026-12-17, info only, filings/) "SEC filings (info only)": new 8-K, 10-Q and 10-K
     filings of Coinbase, Robinhood and Strategy. No wallet reads it.
  5. Appends one line to crypto/state/runs.log (the watchdog's sign of life).
  6. Writes crypto/state/dashboard.json for Wyatt's Crypto Bot Dashboard (crypto/dashboard_export.py).

The memecoin wallet (Solana coin scouting, rug checks, $20 wallet) was removed on 2026-12-08 at Wyatt's request,
after its rules lost money in backtest c1 and on paper. Its code is in git history before that date.
PAPER ONLY: nothing here can trade real money.
"""
import datetime as dt
import hashlib
import json
import os
import sys
from zoneinfo import ZoneInfo

from crypto import trend

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_DIR = os.path.join(HERE, "state")
STATE_FILE = os.path.join(STATE_DIR, "bot_state.json")
RUN_LOG = os.path.join(STATE_DIR, "runs.log")
OUTBOX_FILE = os.path.join(HERE, "outbox.md")
CHART_FILE = os.path.join(STATE_DIR, "chart_read.json")
CHART_CSV = os.path.join(STATE_DIR, "chart_reads.csv")
FILINGS_FILE = os.path.join(STATE_DIR, "filings_seen.json")   # SEC filings already posted (info only, filings/)
CENTRAL = ZoneInfo("America/Chicago")
SUMMARY_HOUR_CENTRAL = 20
PRICE_ALERT_HOURS = 6       # hours after the 00:00 UTC close: a wallet still waiting for Kraken prices alerts once a day
WALLET_FILES = [(w["label"], w["file"], w["coins"]) for w in trend.WALLETS.values()]


def load_state(path=STATE_FILE):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(state, path=STATE_FILE):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(state, f, indent=2, sort_keys=True)
    os.replace(path + ".tmp", path)


def append_run_log(line, path=RUN_LOG, keep=3000):
    lines = []
    if os.path.exists(path):
        with open(path) as f:
            lines = f.read().splitlines()
    lines = (lines + [line])[-keep:]
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def send_outbox(state, notify, path=OUTBOX_FILE):
    """Sends crypto/outbox.md (written by the Friday review) once; remembers which version it sent."""
    try:
        with open(path) as f:
            text = f.read().strip()
    except OSError:
        return False
    if not text:
        return False
    digest = hashlib.sha256(text.encode()).hexdigest()[:16]
    if state.get("outbox_sent") == digest:
        return False
    notify(text)
    state["outbox_sent"] = digest
    return True


def summary(wallets=None):
    """One line per wallet from its saved history (value at the last daily close)."""
    out = ["📊 Crypto bot daily summary [paper]"]
    for label, path, coins in wallets or WALLET_FILES:
        if not os.path.exists(path):
            out.append(f"{label}: not started yet")
            continue
        s = trend.load(path, coins)
        if not s["history"]:
            out.append(f"{label}: not started yet")
            continue
        last = s["history"][-1]
        start = trend.SLOT * len(s["slots"])
        held = last.get("held") or []
        if len(s["slots"]) > 5:
            what = f"{len(held)} of {len(s['slots'])} coins held"
        else:
            what = ", ".join(held) or "all cash"
        out.append(f"{label}: ${last['equity']:.2f} ({(last['equity'] / start - 1) * 100:+.1f}% since start), {what}")
    if wallets is None:
        out.extend(extra_lines())
    out.append("Hold wallet = the just-hold yardstick. 50-day wallet = the AI trading course's rule, as a side-by-side "
               "test. Values are at the last daily close.")
    if wallets is None:
        chart = chart_lines()
        if chart:
            out += [""] + chart
    return "\n".join(out)


def extra_lines(build=None):
    """More summary lines: each wallet vs just holding, the coins closest to a buy, and the closed-trade scorecard
    (win count and the average trade, from the AI trading course's backtest numbers). Never raises."""
    try:
        from crypto import dashboard_export
        d = (build or dashboard_export.build)(dt.datetime.now(dt.timezone.utc))
        out = []
        vs = [f"{w['wallet'].replace(' wallet', '').replace('Breakout basket', 'Basket')} {w['vs_hold_pts']:+.1f} pts"
              for w in d["wallets"] if w.get("vs_hold_pts") is not None]
        if vs:                                        # each wallet over its own days since 2026-12-12 (quant review)
            out.append("Vs just holding, same days (basket: vs its own 20 coins): " + ", ".join(vs))
        near = [r for r in d["watch"] if r["to_buy_pct"] is not None][:3]
        if near:
            out.append("Closest to a buy: " + ", ".join(
                f"{r['coin']} ({r['wallet'].replace(' wallet', '')}) needs {r['to_buy_pct']:+.1f}%" for r in near))
        card = []
        for w in d["wallets"]:
            if w.get("key") == "hold" or w.get("sells") is None:
                continue
            name = w["wallet"].replace(" wallet", "").replace("Breakout basket", "Basket")
            n = w["sells"]
            card.append(f"{name} {n}" + (f" ({w.get('wins', 0)} won, avg trade {w['expectancy_pct']:+.1f}%)"
                                         if n and w.get("expectancy_pct") is not None else ""))
        if card:
            out.append("Closed trades (30 before real money is discussed): " + ", ".join(card))
        return out
    except Exception:
        return []


def chart_update(path=None, csv_path=None, ohlc=None):
    """REPORTING ONLY (added 2026-12-10; Wyatt: "add everything you see fit"): the AI trading course's chart read
    (chartread/: swing trend daily and weekly, support/resistance zones, MACD 3/10/16, 50-day average) for BTC, ETH
    and SOL, from the daily prices the wallets downloaded this run, so no extra Kraken calls. Saves `path` (for the
    daily summary and the Flow screen) and adds rows to `csv_path`. No wallet reads it. Returns a runs.log note or
    None. Never raises."""
    try:
        import chartread
        path, csv_path = path or CHART_FILE, csv_path or CHART_CSV
        ohlc = trend.OHLC if ohlc is None else ohlc
        reads = []
        for coin, pair in trend.COINS.items():
            data = ohlc.get(pair)
            if not data:
                continue
            days, highs, lows, closes = (list(x) for x in zip(*data))
            r = chartread.read(coin, days, highs, lows, closes, lookback=365)
            if r:
                reads.append(r)
        if not reads:
            return None
        day = max(r["day"] for r in reads)
        try:
            with open(path) as f:
                old = json.load(f)
        except (OSError, ValueError):
            old = {}
        if old.get("day") == day and len(old.get("rows") or []) >= len(reads):
            return None
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w") as f:
            json.dump({"day": day, "rows": reads}, f, indent=1)
        os.replace(path + ".tmp", path)
        chartread.append_history(csv_path, reads)
        return f"chart read {day}"
    except Exception:
        return None


def chart_lines(path=None):
    """The saved chart read as summary lines (a title, then one line per coin), or []. Never raises."""
    try:
        import chartread
        with open(path or CHART_FILE) as f:
            text = chartread.block(json.load(f).get("rows") or [])
        return text.splitlines() if text else []
    except Exception:
        return []


def price_alert(state, notify, now, line):
    """Once a UTC day, if some wallet is still waiting for Kraken prices PRICE_ALERT_HOURS after the daily close
    (added 2026-12-11; before, a Kraken outage stopped the wallets with no alert: the watchdog only sees that the
    bot runs). The wallets catch up on their own when prices come back."""
    note = next((p for p in (line or "").split(" | ") if p.startswith(trend.WAITING)), None)
    utc = now.astimezone(dt.timezone.utc)
    if not note or utc.hour < PRICE_ALERT_HOURS or state.get("price_alert") == utc.date().isoformat():
        return
    state["price_alert"] = utc.date().isoformat()
    notify(f"⚠️ Crypto bot: {note} ({utc.hour} hours after that close). They decide as soon as Kraken sends the "
           "prices; nothing else is affected. (One alert a day.)")


def crypto_filings(now, state_path=None, sec=None):
    """The real SEC check for the daily summary (filings/; info only, added 2026-12-17): new 8-K, 10-Q and 10-K
    filings of Coinbase, Robinhood and Strategy (Strategy's 8-Ks report its bitcoin buys). Returns (block, posted):
    posted() records them in state/filings_seen.json once Discord took the summary, so each is posted once.
    Never raises."""
    try:
        import filings
        return filings.prepare(filings.CRYPTO, state_path or FILINGS_FILE, now=now, sec=sec)
    except Exception:  # noqa: BLE001 - e.g. the filings folder missing: the summary goes out without the block
        return None, None


def with_filings(text, filings, now):
    """(summary with the SEC filings block after its chart read, posted). Info only: on 2026-12-16 Wyatt chose info
    only because no backtest shows filings improve the rules, and no wallet reads it. `filings` is None (off) unless
    main() or a test passes one. Never raises: a filings problem must never stop the summary."""
    if not filings:
        return text, None
    try:
        got = filings(now)
        block, posted = got if isinstance(got, tuple) else (got, None)
    except Exception:  # noqa: BLE001
        block, posted = None, None
    return (f"{text}\n\n{block}" if block else text), posted


def send_summary(notify, text, posted):
    """Sends the summary; the filings in it count as posted unless Discord refused it (notify returned False)."""
    sent = notify(text)
    if posted and sent is not False:
        try:
            posted()
        except Exception:  # noqa: BLE001
            pass


def run(notify, now=None, state=None, outbox_path=OUTBOX_FILE, wallets=None, daily_all=trend.daily_all,
        chart=chart_update, filings=None):
    """One run. Returns the runs.log line. `filings`: the SEC filings check for the daily summary (info only)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    state = state if state is not None else {}
    today = now.astimezone(CENTRAL).date().isoformat()
    parts = []
    trend.OHLC.clear()                                # the chart read only uses prices downloaded by this run
    line = daily_all(notify)
    parts.append(line or "no new daily close")
    price_alert(state, notify, now, line)
    note = chart()
    if note:
        parts.append(note)
    if send_outbox(state, notify, outbox_path):
        parts.append("sent the weekly review report")
    if os.environ.get("CRYPTO_FORCE_SUMMARY") == "true":
        text, posted = with_filings(summary(wallets), filings, now)
        send_summary(notify, text + "\n(manual run)", posted)
    elif now.astimezone(CENTRAL).hour >= SUMMARY_HOUR_CENTRAL and state.get("last_summary") != today:
        state["last_summary"] = today
        send_summary(notify, *with_filings(summary(wallets), filings, now))
        parts.append("sent the daily summary")
    return f"{now.isoformat(timespec='minutes')} | " + " | ".join(parts)


def main():
    if os.environ.get("CRYPTO_MODE", "paper").strip().lower() != "paper":
        print("Only paper mode exists. Live trading is not built. Exiting.")
        return 1
    from crypto.clients import notify
    state = load_state()
    line = run(notify, state=state, filings=crypto_filings)
    save_state(state)
    append_run_log(line)
    from crypto import dashboard_export
    if not dashboard_export.write():
        print("dashboard.json was not written")
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
