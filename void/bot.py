"""VOID bot run: loops like the app did (prices every 15 s, new coins every 2 minutes) for about
25 minutes, then saves its state to the repo. The workflow starts the next run as soon as this one
ends, so the bot runs back to back around the clock.

    python -m void.bot

PAPER ONLY. Discord alerts go to the VOID_DISCORD_WEBHOOK_URL secret if it is set."""
import datetime as dt
import json
import os
import sys
import time

import requests

from warroom.feed import VoidLive

from void import config, engine

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(HERE, "state", "state.json")
RUN_LOG = os.path.join(HERE, "state", "runs.log")
OUTBOX = os.path.join(HERE, "state", "outbox.md")          # weekly review report, sent once then deleted
CRYPTO_STATE = os.path.join(os.path.dirname(HERE), "crypto", "state", "paper_state.json")
OVERRIDES = os.path.join(HERE, "rule_changes.json")       # rule changes Wyatt approved, applied once each
HOOK = "https://discord.com/api/webhooks/"


class Clients:
    """Real network clients (DexScreener, RugCheck, Discord). Tests use a fake with the same methods."""

    def __init__(self):
        from crypto.clients import Clients as Shared      # the crypto bot's tested DexScreener client
        self.shared = Shared()
        self.last_sources = {}
        self.extra, self.extra_at = [], -1e18

    def discover(self):
        """Coin list: DexScreener top + latest boosts and latest profiles, plus the extra
        lists when config.USE_EXTRA_SOURCES is on (see more_coins). Solana only."""
        from crypto.clients import _get
        out = []
        for path in ("token-boosts/top/v1", "token-boosts/latest/v1", "token-profiles/latest/v1"):
            data = _get(f"https://api.dexscreener.com/{path}")
            if isinstance(data, dict):
                data = [data]
            for t in data or []:
                a = t.get("tokenAddress") or ""
                if t.get("chainId") == "solana" and engine.ADDR.match(a):
                    out.append(a)
        out = list(dict.fromkeys(out))[:config.MAX_DISCOVERED]
        if config.USE_EXTRA_SOURCES:
            if time.time() - self.extra_at >= config.EXTRA_SEC:
                lists = self.shared.more_coins() or {}
                # take turns between the lists so one long list can't crowd out the others
                merged, seen = [], set(out)
                for i in range(max((len(v) for v in lists.values()), default=0)):
                    for name, found in lists.items():
                        if i < len(found) and found[i] not in seen and engine.ADDR.match(found[i]):
                            seen.add(found[i])
                            merged.append((name, found[i]))
                merged = merged[:config.EXTRA_MAX]
                self.extra = [a for _, a in merged]
                self.last_sources = {n: sum(1 for k, _ in merged if k == n) for n in lists}
                self.extra_at = time.time()
            out += [a for a in self.extra if a not in out]
        return out

    def pairs(self, mints):
        return self.shared.pairs_for_tokens(mints)

    def crypto_held(self):
        """Coins the crypto bot holds right now (from its saved state), so VOID won't buy them too."""
        try:
            with open(CRYPTO_STATE) as f:
                return set((json.load(f).get("positions") or {}).keys())
        except (OSError, ValueError, AttributeError):
            return set()

    def rugcheck(self, mint):
        from crypto.clients import _get
        return _get(f"https://api.rugcheck.xyz/v1/tokens/{mint}/report/summary")

    def send(self, text):
        url = os.environ.get("VOID_DISCORD_WEBHOOK_URL", "").strip()
        print("[discord]", text.replace("\n", " | "))
        if not url.startswith(HOOK):
            return
        try:
            requests.post(url, json={"username": "VOID Trader", "content": text[:1900]}, timeout=15)
            time.sleep(1)                                   # stay under Discord's rate limit
        except requests.RequestException:
            pass


def load_state(path=STATE_FILE):
    try:
        with open(path) as f:
            return engine.fix_state(json.load(f))
    except (OSError, ValueError):
        return engine.new_state()


def save_state(s, path=STATE_FILE):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, separators=(",", ":"))
    os.replace(tmp, path)


def run_until(start):
    """Each run loops for MAX_RUN_MIN minutes; the workflow then starts the next run right away."""
    return start + dt.timedelta(minutes=config.MAX_RUN_MIN)


class Runner:
    """One run of the loop. clock/sleep are swappable so tests run instantly."""

    def __init__(self, clients, state, clock=None, sleep=time.sleep, state_path=STATE_FILE, paused=False):
        self.c, self.s = clients, state
        self.paused = paused     # void/PAUSE: no new buys (sells, watching and saving go on)
        self.clock = clock or (lambda: dt.datetime.now(dt.timezone.utc))
        self.sleep, self.state_path = sleep, state_path
        self.coins, self.discovered = {}, []
        self.avoid = set()
        self.fails, self.down = 0, False
        self.counts = {"ticks": 0, "buys": 0, "sells": 0, "fails": 0}
        self.skips = {}          # why coins were not bought: rule -> coin checks that failed it first
        self.s.setdefault("staleWarned", {})
        self.live = VoidLive(self.s)   # War Room page feed (reporting only; off without GITHUB_TOKEN)

    def ms(self):
        return self.clock().timestamp() * 1000

    def notify(self, kind, text):
        if kind == "trades":
            self.counts["buys" if "Bought" in text else "sells"] += 1
        self.c.send(text)

    def refresh_rug(self, addrs, now_ms, budget):
        """Asks RugCheck about coins with no answer, a failed answer (after 5 min), or an old one (30 min)."""
        rug = self.s["rug"]
        for a in addrs:
            if budget <= 0:
                return
            r = rug.get(a)
            age = now_ms - (r or {}).get("at", 0)
            if r and not (r.get("err") and age > config.RUG_RETRY_SEC * 1000) and age <= config.RUG_RECHECK_SEC * 1000:
                continue
            ans = engine.rug_summary(self.c.rugcheck(a))
            if ans:
                ans["at"] = now_ms
                rug[a] = ans
            elif not (r and not r.get("err")):
                rug[a] = {"err": True, "at": now_ms}          # a failed re-check keeps the last good answer
            else:
                r["at"] = now_ms - (config.RUG_RECHECK_SEC - config.RUG_RETRY_SEC) * 1000
            budget -= 1
            self.sleep(config.RUG_SPACING_SEC)

    def tick(self, last_discover):
        now_ms = self.ms()
        if now_ms - last_discover >= config.DISCOVER_SEC * 1000:
            found = self.c.discover()
            if found:
                self.discovered = found
            held = getattr(self.c, "crypto_held", None)
            self.avoid = held() if held else set()
            last_discover = now_ms
        addrs = list(dict.fromkeys(self.discovered + list(self.s["pos"])))
        ok = True
        if addrs:
            pairs = self.c.pairs(addrs)
            if not pairs:
                ok = False
                self.fails += 1
                self.counts["fails"] += 1
                self.s["stats"]["priceFails"] += 1
                if self.fails == 4 and not self.down:
                    self.down = True
                    self.c.send("⚠️ VOID bot can't load prices. It is paused until they come back.")
            else:
                if self.down:
                    self.down = False
                    self.c.send("VOID bot is back online. Prices are loading again.")
                self.fails = 0
                for a, p in engine.best_pairs(pairs, set(addrs)).items():
                    engine.ingest(self.coins, a, p, now_ms)
        self.refresh_rug(addrs, now_ms, budget=6)
        now_ms = self.ms()
        for c in self.coins.values():
            engine.score_coin(c, self.s["rug"], now_ms)
        if ok:
            engine.step(self.s, self.coins, self.s["rug"], now_ms, self.notify, self.skips, self.avoid, self.paused)
            self.live.sync(self.s)
        self.stale_alerts(now_ms)
        engine.daily(self.s, self.coins, now_ms, self.notify)
        self.counts["ticks"] += 1
        return last_discover

    def stale_alerts(self, now_ms):
        warned = self.s["staleWarned"]
        for a, p in self.s["pos"].items():
            c = self.coins.get(a)
            if c and c.get("at") and now_ms - c["at"] < 5 * 60000:
                warned.pop(a, None)
            elif a not in warned and (not c or now_ms - (c.get("at") or 0) >= 5 * 60000) and self.counts["ticks"] >= 20:
                warned[a] = now_ms
                self.c.send(f"⚠️ No fresh price for {p['sym']} in over 5 minutes. The VOID bot is holding it and "
                            f"won't sell until prices come back. It may have been delisted or rugged; check DexScreener.")
        for a in list(warned):
            if a not in self.s["pos"]:
                warned.pop(a)

    def run(self, until):
        last_discover, last_save = -1e18, self.ms()
        while True:
            t0 = self.clock()
            if t0 + dt.timedelta(seconds=config.REFRESH_SEC) > until and self.counts["ticks"]:
                break
            last_discover = self.tick(last_discover)
            if self.ms() - last_save >= config.SAVE_EVERY_SEC * 1000:
                self.s["updated"] = self.ms()
                save_state(self.s, self.state_path)
                last_save = self.ms()
            wait = config.REFRESH_SEC - (self.clock() - t0).total_seconds()
            if self.clock() + dt.timedelta(seconds=max(wait, 0)) > until:
                break
            if wait > 0:
                self.sleep(wait)
        self.finish()

    def finish(self):
        now_ms = self.ms()
        keep = set(self.s["pos"]) | set(self.discovered)
        self.s["rug"] = {a: r for a, r in self.s["rug"].items()
                         if a in keep or now_ms - r.get("at", 0) < 2 * 3600 * 1000}
        self.s["stats"]["runs"] += 1
        self.s["updated"] = now_ms
        self.s["equity"] = round(engine.equity(self.s, self.coins), 2)
        self.s["prices"] = {a: {"price": c["price"], "at": c["at"], "sym": c["sym"]}
                            for a, c in self.coins.items() if a in self.s["pos"]}
        save_state(self.s, self.state_path)
        self.live.finish(self.s, self.skips, now_ms)


def send_outbox(clients, path=OUTBOX, can_send=True):
    """Sends the weekly review's report (written by the reviewer) to Discord once, then deletes it."""
    try:
        with open(path) as f:
            text = f.read().strip()
    except OSError:
        return False
    if not text or not can_send:
        return False
    for i in range(0, len(text), 1900):                    # Discord's limit is 2000 characters per message
        clients.send(text[i:i + 1900])
    os.remove(path)
    return True


def apply_rule_changes(s, notify, path=OVERRIDES):
    """Applies an approved rule change from rule_changes.json once: {"id": "...", "rules": {"minM5": 4}}.
    Only known rule names with numbers are used. The bot's own learning keeps working afterwards."""
    try:
        with open(path) as f:
            ch = json.load(f)
    except (OSError, ValueError):
        return False
    cid, rules = ch.get("id"), ch.get("rules") or {}
    if not cid or cid == s.get("ruleChangeApplied") or not isinstance(rules, dict):
        return False
    done = []
    for k, v in rules.items():
        if k in config.RULES and isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            done.append(f"{config.LABELS[k]} {s['rules'][k]} -> {v}")
            s["rules"][k] = v
    s["ruleChangeApplied"] = cid
    if done:
        notify("learn", f"🛠️ VOID rule change you approved ({cid}): " + ", ".join(done) + ".")
    return bool(done)


def pause_notice(s, paused, send):
    """One Discord message when the pause switch (void/PAUSE) is turned on or off, not every run."""
    if paused == bool(s.get("paused")):
        return False
    s["paused"] = paused
    send("⏸️ VOID bot paused: no new buys. Its dip rule lost money in every realistic test and on paper, so buying "
         "more teaches nothing new. It keeps watching coins (the Friday forward test needs that) and still sells "
         "anything it holds. Resume = delete void/PAUSE." if paused else
         "▶️ VOID bot resumed: new buys are back on.")
    return True


def main():
    if config.MODE != "paper":
        print(f"VOID_MODE={config.MODE!r}: only 'paper' exists. Live trading is not built. Exiting.")
        sys.exit(1)
    start = dt.datetime.now(dt.timezone.utc)
    s = load_state()
    clients = Clients()
    if os.environ.get("VOID_SEND_TEST", "").lower() == "true":
        if os.environ.get("VOID_DISCORD_WEBHOOK_URL", "").strip().startswith(HOOK):
            clients.send(f"👋 VOID bot is connected and running 24/7 on GitHub. Paper equity ${s['cash'] + sum(p['cost'] for p in s['pos'].values()):.2f}, "
                         f"holding {len(s['pos'])}. Rule: {config.DIP_TEXT}. Buy, sell and 8 PM summary alerts will show up here.")
        else:
            print("VOID_SEND_TEST: no valid VOID_DISCORD_WEBHOOK_URL secret found")
    hook_ok = os.environ.get("VOID_DISCORD_WEBHOOK_URL", "").strip().startswith(HOOK)
    engine.switch_strategy(s, start.timestamp() * 1000, lambda kind, text: clients.send(text))
    apply_rule_changes(s, lambda kind, text: clients.send(text))
    paused = os.path.exists(config.PAUSE_FILE)
    if hook_ok:
        pause_notice(s, paused, clients.send)
    r = Runner(clients, s, paused=paused)
    send_outbox(clients, can_send=hook_ok)
    r.run(run_until(start))
    line = (f"{start.isoformat(timespec='minutes')} {r.counts['ticks']} price checks, {r.counts['buys']} buys, "
            f"{r.counts['sells']} sells, {r.counts['fails']} failed updates | equity ${s['equity']:.2f} "
            f"cash ${s['cash']:.2f} holding {len(s['pos'])} | watching {len(r.discovered)} coins"
            + (" | PAUSED: no new buys (void/PAUSE)" if paused else ""))
    src = getattr(clients, "last_sources", {})
    if src:
        line += " (extra lists: " + ", ".join(f"{k} +{n}" for k, n in src.items()) + ")"
    if r.skips:
        top = sorted(r.skips.items(), key=lambda kv: -kv[1])[:5]
        line += " | no buy because: " + ", ".join(f"{k} x{v}" for k, v in top)
    print(line)
    with open(RUN_LOG, "a") as f:
        f.write(line + "\n")


if __name__ == "__main__":
    main()
