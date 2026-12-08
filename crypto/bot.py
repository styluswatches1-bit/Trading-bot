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
import time
from zoneinfo import ZoneInfo

from crypto import config, executor, learning, news, risk, rug_checker, scout, signals

STATE_DIR = os.path.join(os.path.dirname(__file__), "state")
STATE_FILE = os.path.join(STATE_DIR, "paper_state.json")
RUN_LOG = os.path.join(STATE_DIR, "runs.log")
CENTRAL = ZoneInfo("America/Chicago")


def new_state():
    return {"cash": config.START_BALANCE_USD, "start_balance": config.START_BALANCE_USD, "positions": {},
            "cooldown": {}, "daily": {"date": "", "realized": 0.0}, "halted": "",
            "stats": {"trades": 0, "wins": 0, "realized": 0.0, "writeoffs": 0,
                      "win_usd": 0.0, "loss_usd": 0.0, "loss_streak": 0}, "last_summary": "",
            "started": ""}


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


def append_run_log(line, path=RUN_LOG, keep=3000):
    lines = []
    if os.path.exists(path):
        with open(path) as f:
            lines = f.read().splitlines()
    lines = (lines + [line])[-keep:]
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def backfill_scorecard(stats, trades_path):
    """One time, for wallets older than the scorecard (added 2026-12-08): total won, total lost and the
    current losing streak, rebuilt from the SELL rows in trades.csv."""
    import csv
    win = loss = 0.0
    streak = 0
    try:
        with open(trades_path, newline="") as f:
            for r in csv.DictReader(f):
                if r.get("action") != "SELL":
                    continue
                try:
                    pnl = float(r.get("pnl_usd") or 0)
                except ValueError:
                    continue
                if pnl > 0:
                    win, streak = win + pnl, 0
                else:
                    loss, streak = loss + pnl, streak + 1
    except OSError:
        pass
    stats.update(win_usd=round(win, 6), loss_usd=round(loss, 6), loss_streak=streak)


def run(clients, state, now=None, trades_path=None, rejects_path=None, weekly_path=None, outbox_path=None,
        budget=None):
    """One cycle. Returns a short text summary of what happened. `budget` ({"news": n}) lets the scouts
    of one nonstop run share MAX_NEWS_CHECKS_PER_RUN."""
    budget = budget if budget is not None else {"news": config.MAX_NEWS_CHECKS_PER_RUN}
    now = now or dt.datetime.now(dt.timezone.utc)
    local = now.astimezone(CENTRAL)
    today = local.date().isoformat()
    state.setdefault("started", today)
    state.setdefault("stats", {}).setdefault("writeoffs", 0)
    if "win_usd" not in state["stats"]:
        backfill_scorecard(state["stats"], trades_path or executor.TRADES_CSV)
    if not state["started"]:
        state["started"] = today
    if state["daily"]["date"] != today:
        state["daily"] = {"date": today, "realized": 0.0}
    state["cooldown"] = {m: t for m, t in state["cooldown"].items() if dt.datetime.fromisoformat(t) > now}
    cache = {m: t for m, t in state.get("reject_cache", {}).items() if dt.datetime.fromisoformat(t) > now}
    state["reject_cache"] = cache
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
            if mint in state["positions"] or mint in state["cooldown"] or mint in cache:
                continue
            # A coin the Rug Checker would reject on pool size or age alone is not a buy signal, so it
            # can't use up the MAX_RUG_CHECKS_PER_RUN slots ahead of coins that could pass. Same limits
            # as the Rug Checker (config.MIN_LIQUIDITY_USD / MIN_PAIR_AGE_HOURS), which still checks them.
            liq = ((pair.get("liquidity") or {}).get("usd")) or 0
            age = rug_checker.pair_age_hours(pair, now.timestamp())
            if liq < config.MIN_LIQUIDITY_USD or age is None or age < config.MIN_PAIR_AGE_HOURS:
                key = "pool too small" if liq < config.MIN_LIQUIDITY_USD else "too new"
                skipped[key] = skipped.get(key, 0) + 1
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
        from crypto import scout as _scout
        src = ", ".join(f"{k} +{n}" for k, n in _scout.last_sources.items())
        log.append(f"scouted {len(pairs)} coins" + (f" (extra lists: {src})" if src else "") + f", {len(ranked)} with a buy signal"
                   + (f" (skipped: {top_skips})" if top_skips else ""))

        checks = 0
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
                learning.log_reject(now, sym, mint, pair, "rug_checker", "; ".join(verdict.reasons), rejects_path)
                if not any("unavailable" in r for r in verdict.reasons):  # don't re-check it every minute
                    cache[mint] = (now + dt.timedelta(minutes=config.REJECT_CACHE_MIN)).isoformat()
                continue
            news_note = "news check skipped"
            if budget["news"] > 0:
                budget["news"] -= 1
                blocked, news_note = news.check(clients, sym, mint)
                if blocked:
                    log.append(f"REJECT {sym}: {news_note}")
                    learning.log_reject(now, sym, mint, pair, "news", news_note, rejects_path)
                    cache[mint] = (now + dt.timedelta(minutes=config.REJECT_CACHE_MIN)).isoformat()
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

    # 4. Learning: Friday data report for the weekly review, and the review's Discord report
    if learning.maybe_weekly(clients, state, now, trades_path, rejects_path, weekly_path):
        log.append("built weekly_data.md for the Friday review")
    if learning.send_outbox(clients, state, outbox_path):
        log.append("sent the weekly review report")

    # 5. Daily summary (a manual "Run workflow" on GitHub always sends one, as a test)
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
    losses = st["trades"] - st["wins"]
    if st["wins"] and "win_usd" in st:
        win += f", avg win ${st['win_usd'] / st['wins']:+.2f}"
    if losses and "loss_usd" in st:
        win += f", avg loss ${st['loss_usd'] / losses:+.2f}"
    if st.get("loss_streak", 0) >= 2:
        win += f", {st['loss_streak']} losses in a row"
    halted = f"\n⚠️ Buying stopped: {state['halted']}" if state.get("halted") else ""
    days = 0
    if state.get("started") and state["daily"].get("date"):
        days = (dt.date.fromisoformat(state["daily"]["date"]) - dt.date.fromisoformat(state["started"])).days + 1
    ready = (f"\nReal-money checklist: {min(days, 28)}/28 days, {min(st['trades'], 30)}/30 closed trades, "
             f"{st.get('writeoffs', 0)} write-offs (needs 0). Beating SOL is checked in the Friday review.")
    return (f"📊 Crypto bot daily summary [paper]\nWallet ${eq:.2f} (started ${start:.2f}, "
            f"{(eq / start - 1) * 100:+.1f}%)\nToday's closed trades: ${state['daily']['realized']:+.2f}\n"
            f"All closed trades: ${st['realized']:+.2f}, {win}\nHolding: {held}{ready}{halted}")


def watch_until(start):
    """When the watch loop must stop: just before the next run slot (every RUN_EVERY_MIN
    minutes), and at most WATCH_MAX_MIN after this run started."""
    every = config.RUN_EVERY_MIN
    slot = start.replace(second=0, microsecond=0) + dt.timedelta(minutes=every - start.minute % every)
    end_slot = slot - dt.timedelta(seconds=config.WATCH_END_BEFORE_SLOT_SEC)
    return min(end_slot, start + dt.timedelta(minutes=config.WATCH_MAX_MIN))


def watch(clients, state, until, trades_path=None, sleep=time.sleep,
          clock=lambda: dt.datetime.now(dt.timezone.utc), on_sale=None):
    """Re-checks the exits of held coins every WATCH_EVERY_SEC seconds until `until`, or until
    nothing is held. Only sells, never buys. Returns (looks, coins sold)."""
    looks = sold = 0
    every = max(5.0, config.WATCH_EVERY_SEC)
    while state["positions"] and clock() + dt.timedelta(seconds=every) <= until:
        sleep(every)
        now = clock()
        full = (looks + 1) % config.WATCH_RUG_EVERY == 0
        pairs = {}
        if full:
            pairs = scout.best_pairs(clients.pairs_for_tokens(list(state["positions"])) or [])
        before = len(state["positions"])
        executor.manage_exits(clients, state, pairs, now, clients.notify, trades_path,
                               quick=not full, count_fails=False)
        looks += 1
        if len(state["positions"]) < before:
            sold += before - len(state["positions"])
            if on_sale:
                on_sale(state)
    return looks, sold


EVENTS = ("BUY ", "REJECT ", "SKIP ", "stopped:", "no buys:")


def pause_notice(state, paused, notify):
    """crypto/PAUSE: set the state's pause flag; one Discord message when it is turned on or off."""
    if paused == bool(state.get("paused")):
        return False
    state["paused"] = paused
    notify("⏸️ Crypto bot: memecoin buying paused. Its rules lost money in backtest c1 and on paper. It still sells "
           "the coins it holds, and the trend and breakout wallets keep running. Resume = delete crypto/PAUSE."
           if paused else "▶️ Crypto bot: memecoin buying resumed.")
    return True


def cycle(clients, clock=lambda: dt.datetime.now(dt.timezone.utc), sleep=time.sleep, pause_file=None):
    """One full GitHub run: load state, scout, watch held coins, save, log, refresh the dashboard.
    In nonstop mode (LOOP_MAX_MIN > 0) it keeps scouting every SCOUT_EVERY_SEC and watching held
    coins every WATCH_EVERY_SEC in between, for LOOP_MAX_MIN minutes."""
    from crypto import dashboard_export
    from warroom.feed import CryptoLive
    start = clock()
    state = load_state()
    if pause_file is not None:                  # only the real run passes it, so tests never see the real file
        pause_notice(state, os.path.exists(pause_file), clients.notify)
    live = CryptoLive(STATE_DIR)       # War Room page feed (reporting only; off without GITHUB_TOKEN)

    def saved(st):
        save_state(st)
        live.sync()
    budget = {"news": config.MAX_NEWS_CHECKS_PER_RUN}
    line = run(clients, state, now=start, budget=budget)
    saved(state)
    if config.LOOP_MAX_MIN > 0:
        os.environ.pop("CRYPTO_FORCE_SUMMARY", None)           # a manual test summary goes out once
        end = start + dt.timedelta(minutes=config.LOOP_MAX_MIN)
        scouts, looks, sold, events = 1, 0, 0, []
        while True:
            next_scout = clock() + dt.timedelta(seconds=max(30.0, config.SCOUT_EVERY_SEC))
            if next_scout > end:
                break
            if state["positions"] and config.WATCH_MAX_MIN > 0:
                lk, sd = watch(clients, state, next_scout, sleep=sleep, clock=clock, on_sale=saved)
                looks, sold = looks + lk, sold + sd
            wait = (next_scout - clock()).total_seconds()
            if wait > 0:
                sleep(wait)
            sub = run(clients, state, now=clock(), budget=budget)
            saved(state)
            scouts += 1
            for part in sub.split(" | ")[1:]:
                if part.startswith(EVENTS) and part not in events and part not in line:
                    events.append(part)
        eq = risk.equity(state)
        line += f" | nonstop: {scouts} scouts every {config.SCOUT_EVERY_SEC / 60:.0f} min" \
                + (f", watched {looks}x every {config.WATCH_EVERY_SEC:.0f}s, sold {sold}" if looks else "") \
                + "".join(f" | {e}" for e in events) \
                + f" | equity now ${eq:.2f} holding {len(state['positions'])}"
    elif state["positions"] and config.WATCH_MAX_MIN > 0:
        looks, sold = watch(clients, state, watch_until(start), on_sale=saved)
        if looks:
            eq = risk.equity(state)
            line += f" | watched {looks}x every {config.WATCH_EVERY_SEC:.0f}s, sold {sold}, " \
                    f"equity now ${eq:.2f} holding {len(state['positions'])}"
    save_state(state)
    from crypto import trend
    tline = trend.daily_all(clients.notify)           # trend, breakout, hold + basket wallets; once a day
    if tline:
        line += " | " + tline
    append_run_log(line)
    dashboard_export.write(state, dt.datetime.now(dt.timezone.utc))
    live.finish(dashboard_export.OUT_FILE)
    return line


def main():
    if config.MODE != "paper":
        print(f"CRYPTO_MODE={config.MODE!r}: only 'paper' exists. Live trading is not built. Exiting.")
        return 1
    from crypto.clients import Clients
    print(cycle(Clients(), pause_file=config.PAUSE_FILE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
