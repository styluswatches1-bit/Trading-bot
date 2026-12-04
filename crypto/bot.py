"""Runs one cycle of the crypto bot. GitHub Actions runs it every 30 minutes:

    python -m crypto.bot

Order of work each run:
  1. EXIT agent checks every coin we hold (stop-loss, trailing stop, rug signs, time limit).
  2. RISK agent decides whether any new buy is allowed at all.
  3. SCOUT finds candidates -> SIGNAL picks the ones with momentum ->
     RUG CHECKER vets them -> NEWS agent looks for scam reports -> RISK sizes it -> EXECUTOR buys.
  4. State is saved to crypto/state/ (committed back to the repo), alerts go to Discord.
"""
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

from crypto import config, executor, news, risk, rug_checker, scout, signals

STATE_DIR = os.path.join(os.path.dirname(__file__), "state")
STATE_FILE = os.path.join(STATE_DIR, "paper_state.json")
RUN_LOG = os.path.join(STATE_DIR, "runs.log")
CENTRAL = ZoneInfo("America/Chicago")


def new_state():
    return {"cash": config.START_BALANCE_USD, "start_balance": config.START_BALANCE_USD, "positions": {},
            "cooldown": {}, "daily": {"date": "", "realized": 0.0}, "halted": "",
            "stats": {"trades": 0, "wins": 0, "realized": 0.0}, "last_summary": ""}


def load_state(path=STATE_FILE):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return new_state()


def save_state(state, path=STATE_FILE):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2, sort_keys=True)
    os.replace(tmp, path)


def append_run_log(line, path=RUN_LOG, keep=300):
    lines = []
    if os.path.exists(path):
        with open(path) as f:
            lines = f.read().splitlines()
    lines = (lines + [line])[-keep:]
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def run(clients, state, now=None, trades_path=None):
    """One cycle. Returns a short text summary of what happened."""
    now = now or dt.datetime.now(dt.timezone.utc)
    local = now.astimezone(CENTRAL)
    today = local.date().isoformat()
    if state["daily"]["date"] != today:
        state["daily"] = {"date": today, "realized": 0.0}
    state["cooldown"] = {m: t for m, t in state["cooldown"].items() if dt.datetime.fromisoformat(t) > now}
    log = []

    # 1. Scout first, so the exit agent can see current pool sizes for coins we hold.
    pairs = scout.scout(clients)
    held_missing = [m for m in state["positions"] if m not in pairs]
    if held_missing:
        pairs.update(scout.best_pairs(clients.pairs_for_tokens(held_missing) or []))
    executor.manage_exits(clients, state, pairs, now, clients.notify, trades_path)

    # 2. Is any buying allowed?
    ok, why = risk.can_buy_anything(state, now)
    if not ok:
        log.append(f"no buys: {why}")
    else:
        # 3. Signal -> Rug Checker -> News -> Risk -> Execute
        ranked = []
        skipped = {}
        for mint, pair in pairs.items():
            if mint in state["positions"] or mint in state["cooldown"]:
                continue
            score, reasons = signals.evaluate(pair)
            if score is not None:
                ranked.append((score, mint, pair, reasons))
            else:
                for r in reasons:
                    key = r.split(" (")[0].split(" $")[0]
                    skipped[key] = skipped.get(key, 0) + 1
        ranked.sort(key=lambda r: r[0], reverse=True)
        top_skips = ", ".join(f"{k} x{n}" for k, n in sorted(skipped.items(), key=lambda kv: -kv[1])[:4])
        log.append(f"scouted {len(pairs)} coins, {len(ranked)} with a buy signal"
                   + (f" (skipped: {top_skips})" if top_skips else ""))

        checks = news_checks = 0
        for score, mint, pair, reasons in ranked:
            if checks >= config.MAX_RUG_CHECKS_PER_RUN:
                break
            ok, why = risk.can_buy_anything(state, now)
            if not ok:
                log.append(f"stopped: {why}")
                break
            sym = (pair.get("baseToken") or {}).get("symbol") or mint[:6]
            checks += 1
            verdict = rug_checker.check(clients, mint, pair, now.timestamp())
            if not verdict.ok:
                log.append(f"REJECT {sym}: {'; '.join(verdict.reasons)}")
                continue
            news_note = "news check skipped"
            if news_checks < config.MAX_NEWS_CHECKS_PER_RUN:
                news_checks += 1
                blocked, news_note = news.check(clients, sym, mint)
                if blocked:
                    log.append(f"REJECT {sym}: {news_note}")
                    continue
            ok, why, size = risk.approve(state, mint, now)
            if not ok:
                log.append(f"SKIP {sym}: {why}")
                continue
            why_buy = f"signal {score} ({', '.join(reasons)}); {'; '.join(verdict.notes)}; {news_note}"
            pos = executor.buy(clients, state, mint, pair, size, verdict.buy_quote, why_buy, now, trades_path)
            if pos:
                log.append(f"BUY {sym} ${pos['cost_usd']:.2f}")
                clients.notify(f"🛒 BOUGHT {sym} for ${pos['cost_usd']:.2f} [paper]\n"
                               f"Why: {', '.join(reasons)}. Passed all rug checks. {news_note}\n{pair.get('url', '')}")

    # 4. Daily summary (a manual "Run workflow" on GitHub always sends one, as a test)
    if os.environ.get("CRYPTO_FORCE_SUMMARY") == "true":
        clients.notify(summary(state) + "\n(manual run)")
    elif local.hour >= config.SUMMARY_HOUR_CENTRAL and state.get("last_summary") != today:
        state["last_summary"] = today
        clients.notify(summary(state))

    eq = risk.equity(state)
    line = f"{now.isoformat(timespec='minutes')} equity ${eq:.2f} cash ${state['cash']:.2f} " \
           f"holding {len(state['positions'])} | " + " | ".join(log)
    return line


def summary(state):
    eq = risk.equity(state)
    st = state["stats"]
    start = state["start_balance"]
    held = ", ".join(f"{p['symbol']} ${p.get('last_value', p['cost_usd']):.2f} "
                     f"({(p.get('last_value', p['cost_usd']) / p['cost_usd'] - 1) * 100:+.0f}%)"
                     for p in state["positions"].values()) or "nothing"
    win = f"{st['wins']}/{st['trades']} wins" if st["trades"] else "no closed trades yet"
    halted = f"\n⚠️ Buying stopped: {state['halted']}" if state.get("halted") else ""
    return (f"📊 Crypto bot daily summary [paper]\nWallet ${eq:.2f} (started ${start:.2f}, "
            f"{(eq / start - 1) * 100:+.1f}%)\nToday's closed trades: ${state['daily']['realized']:+.2f}\n"
            f"All closed trades: ${st['realized']:+.2f}, {win}\nHolding: {held}{halted}")


def main():
    if config.MODE != "paper":
        print(f"CRYPTO_MODE={config.MODE!r}: only 'paper' exists. Live trading is not built. Exiting.")
        return 1
    from crypto.clients import Clients
    state = load_state()
    line = run(Clients(), state)
    save_state(state)
    append_run_log(line)
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
