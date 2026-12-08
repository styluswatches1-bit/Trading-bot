"""The crypto bot: small PAPER wallets on BTC, ETH and SOL that decide once a day after the 00:00 UTC daily close
(crypto/trend.py). GitHub Actions runs it every hour:

    python -m crypto.bot

Each run:
  1. trend.daily_all: the trend, breakout, hold and basket wallets act on a new daily close, if one is ready
     (otherwise nothing happens; buys and sells go to the crypto Discord).
  2. Sends crypto/outbox.md once, if the Friday review wrote a new report.
  3. After 8 PM Central, once a day: a short Discord summary of every wallet.
  4. Appends one line to crypto/state/runs.log (the watchdog's sign of life).
  5. Writes crypto/state/dashboard.json for Wyatt's Crypto Bot Dashboard (crypto/dashboard_export.py).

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
CENTRAL = ZoneInfo("America/Chicago")
SUMMARY_HOUR_CENTRAL = 20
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
    out.append("Hold wallet = the just-hold yardstick. Values are at the last daily close.")
    return "\n".join(out)


def extra_lines(build=None):
    """Two more summary lines: each wallet vs just holding, and the coins closest to a buy. Never raises."""
    try:
        from crypto import dashboard_export
        d = (build or dashboard_export.build)(dt.datetime.now(dt.timezone.utc))
        out = []
        vs = [f"{w['wallet'].replace(' wallet', '')} {w['vs_hold_pts']:+.1f} pts" for w in d["wallets"]
              if w.get("vs_hold_pts") is not None]
        if vs:
            out.append(f"Vs just holding (since {d['summary'][0]['hold_from']}): " + ", ".join(vs))
        near = [r for r in d["watch"] if r["to_buy_pct"] is not None][:3]
        if near:
            out.append("Closest to a buy: " + ", ".join(
                f"{r['coin']} ({r['wallet'].replace(' wallet', '')}) needs {r['to_buy_pct']:+.1f}%" for r in near))
        return out
    except Exception:
        return []


def run(notify, now=None, state=None, outbox_path=OUTBOX_FILE, wallets=None, daily_all=trend.daily_all):
    """One run. Returns the runs.log line."""
    now = now or dt.datetime.now(dt.timezone.utc)
    state = state if state is not None else {}
    today = now.astimezone(CENTRAL).date().isoformat()
    parts = []
    line = daily_all(notify)
    parts.append(line or "no new daily close")
    if send_outbox(state, notify, outbox_path):
        parts.append("sent the weekly review report")
    if os.environ.get("CRYPTO_FORCE_SUMMARY") == "true":
        notify(summary(wallets) + "\n(manual run)")
    elif now.astimezone(CENTRAL).hour >= SUMMARY_HOUR_CENTRAL and state.get("last_summary") != today:
        state["last_summary"] = today
        notify(summary(wallets))
        parts.append("sent the daily summary")
    return f"{now.isoformat(timespec='minutes')} | " + " | ".join(parts)


def main():
    if os.environ.get("CRYPTO_MODE", "paper").strip().lower() != "paper":
        print("Only paper mode exists. Live trading is not built. Exiting.")
        return 1
    from crypto.clients import notify
    state = load_state()
    line = run(notify, state=state)
    save_state(state)
    append_run_log(line)
    from crypto import dashboard_export
    if not dashboard_export.write():
        print("dashboard.json was not written")
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
