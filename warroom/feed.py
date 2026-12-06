"""Live feed for the Bot War Room page (docs/index.html).

Each time a bot buys, sells or kills a coin, it turns that decision into a short "fight" script and
saves it to warroom/live/<bot>.json on main through the GitHub API, so the page can play it within
seconds. Reporting only: it never changes a trade, every error is swallowed, and with no
GITHUB_TOKEN (tests, local runs) it does nothing.
"""
import base64
import csv
import datetime as dt
import json
import math
import os
import re

API = "https://api.github.com"
KEEP = 40
MAX_NEW = 12          # newest events kept from one batch (a scout pass can reject many coins)


def _money(v, nd=2):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "?"
    return f"-${abs(v):,.{nd}f}" if v < 0 else f"${v:,.{nd}f}"


def _price(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "?"
    if v >= 1:
        return f"${v:,.2f}"
    if v <= 0:
        return "$0"
    digits = max(2, 3 - math.floor(math.log10(v)))
    return f"${v:.{digits}f}"


def _age(minutes):
    if minutes is None:
        return "unknown age"
    m = float(minutes)
    if m < 120:
        return f"{m:.0f} min old"
    if m < 48 * 60:
        return f"{m / 60:.0f} hours old"
    if m < 60 * 24 * 365:
        return f"{m / 1440:.0f} days old"
    return f"{m / 525600:.1f} years old"


def _cap(text, n=190):
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def _iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ crypto bot scripts

SIG_RE = re.compile(r"signal ([\d.]+) \((.*?)\); (.*?); (.*)$")


def crypto_trade_event(row):
    sym, t, act = row.get("symbol") or "?", row.get("time") or "", (row.get("action") or "").upper()
    eid = f"c-{t}-{act}-{sym}"
    if act == "BUY":
        lines = [["sct", f"{sym} just showed up on the radar.", 10]]
        m = SIG_RE.match(row.get("reason") or "")
        if m:
            score, details, rug, newsn = m.groups()
            lines.append(["sig", f"Signal {score}. {details.replace(' / ', ' vs ')}.", 40 if float(score) >= 50 else 30])
            rug = rug.replace("sell test ok", "Sell test passed")
            lines.append(["rug", f"{_cap(rug, 120)}. No rug flags. It lives.", 15])
            if "skipped" not in newsn:
                lines.append(["rug", _cap(f"Second opinion. {newsn}.", 150), 5])
        else:
            lines.append(["sig", _cap(row.get("reason")), 30])
        lines += [["rsk", f"Approved. {_money(row.get('usd'))} in, stop and trailing stop set.", 20],
                  ["exe", f"Bought at {_price(row.get('price'))}.", 15]]
        return {"id": eid, "t": t, "sym": sym, "v": "go", "lines": lines,
                "out": [f"Bought {sym} for {_money(row.get('usd'))}", "flat"]}
    pct = row.get("pnl_pct") or ""
    try:
        up = float(pct) >= 0
    except ValueError:
        up = True
    lines = [["exe", _cap(f"Selling {sym}: {row.get('reason')}."), 20 if up else -20],
             ["rsk", f"Closed {pct}% ({_money(row.get('pnl_usd'))}).", 15 if up else -15]]
    return {"id": eid, "t": t, "sym": sym, "v": "win" if up else "loss", "lines": lines,
            "out": [f"{pct}% ({_money(row.get('pnl_usd'))}) · {_cap(row.get('reason'), 60)}", "up" if up else "down"]}


def crypto_reject_event(row):
    sym, t = row.get("symbol") or "?", row.get("time") or ""
    parts = [p.replace("RugCheck danger: ", "RugCheck: ") for p in (row.get("reason") or "").split("; ") if p]
    who = "rug"
    try:
        liq = f"{_money(row.get('liquidity'), 0)} pool"
    except Exception:
        liq = "a pool"
    lines = [["sct", f"{sym}: {liq}, price {_price(row.get('price'))}.", 20],
             ["sig", "It has a buy signal. Sending it to the safety check.", 10],
             [who, _cap(". ".join(parts[:3]) + ".", 200), -70],
             ["rsk", "Dead. Not touching it.", -20]]
    if row.get("stage") == "news":
        lines[2][1] = _cap("Second opinion says no. " + (row.get("reason") or ""), 200)
    return {"id": f"c-{t}-REJECT-{sym}", "t": t, "sym": sym, "v": "kill", "lines": lines,
            "out": [f"Killed: {_cap(parts[0] if parts else 'failed checks', 70)}", "flat"]}


def _read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


# ------------------------------------------------------------------ VOID bot scripts

DIP_RE = re.compile(r"5m (-?[\d.]+)%, score (\d+)")
BOUNCE_RE = re.compile(r"bounced \+([\d.]+)% off its (\d+)-min low")


def void_event(entry, pos=None, rules=None, held=None):
    sym, side, t = (entry.get("sym") or "?").strip(), entry.get("side"), entry.get("t") or 0
    eid = f"v-{int(t)}-{side}-{sym}"
    R = rules or {}
    if side == "BUY":
        f = (pos or {}).get("f") or {}
        m = DIP_RE.search(entry.get("why") or "")
        m5 = float(m.group(1)) if m else f.get("m5")
        score = m.group(2) if m else f.get("score")
        lines = []
        if m5 is not None:
            lines.append(["dip", f"{sym} dropped {abs(float(m5)):.1f}% in 5 minutes. Dip alert!", 35 if abs(float(m5)) >= 15 else 25])
        bm = BOUNCE_RE.search(entry.get("why") or "")
        if bm:
            lines.append(["dip", f"And it stopped falling: up {bm.group(1)}% off its {bm.group(2)}-minute low. Not a falling knife.", 15])
        lines.append(["saf", f"Safety score {score}. Clears the {R.get('minScore', 78)} bar.", 20])
        if f.get("liq") is not None:
            lines.append(["pool", f"{_money(f['liq'], 0)} pool, {_age(f.get('age'))}. Passes.", 15])
        slot = f"{held} of {R.get('maxPos', 4)} slots used" if held is not None else "Slot open"
        lines.append(["gate", f"{slot}, cooldown clear. {_money(entry.get('usd'), 0)} in.", 15])
        lines.append(["exe", f"Bought {_money(entry.get('usd'), 0)} at {_price(entry.get('price'))}.", 15])
        return {"id": eid, "t": _iso(t), "sym": sym, "v": "go", "lines": lines,
                "out": [f"Bought {_money(entry.get('usd'), 0)} of {sym}", "flat"]}
    pnl = float(entry.get("pnl") or 0)
    up = pnl >= 0
    why = entry.get("why") or "Sold"
    lines = [["exe", f"{why}! Selling {sym} after {entry.get('held_min', '?')} min.", 20 if up else -20],
             ["gate", f"{'+' if up else ''}{_money(pnl)} on a {_money(entry.get('cost') or 50, 0)} bet.", 15 if up else -15]]
    return {"id": eid, "t": _iso(t), "sym": sym, "v": "win" if up else "loss", "lines": lines,
            "out": [f"{why}: {'+' if up else ''}{_money(pnl)}", "up" if up else "down"]}


CULL_WHO = {"5m dip too small": "dip", "5m dip too big": "dip", "do not buy": "saf", "safety score too low": "saf",
            "no RugCheck answer": "saf", "old price": "pool", "pool too small": "pool", "too new": "pool",
            "crypto bot holds it": "gate", "cooldown": "gate", "still falling": "dip", "waiting for price history": "dip"}


def void_cull(skips, now_ms):
    top = sorted(((k, n) for k, n in (skips or {}).items() if n), key=lambda kv: -kv[1])[:4]
    if not top:
        return None
    total = sum(n for n in skips.values())
    lines = [[CULL_WHO.get(k, "gate"), f"{n:,} coin checks killed: {k}.", -15] for k, n in top]
    return {"id": f"v-{int(now_ms)}-CULL", "t": _iso(now_ms), "sym": "THE CULL", "v": "kill", "lines": lines,
            "out": [f"{total:,} coin checks killed this run.", "flat"]}


# ------------------------------------------------------------------ GitHub file

class Feed:
    def __init__(self, bot, token=None, repo=None, session=None):
        self.bot, self.path = bot, f"warroom/live/{bot}.json"
        self.token = os.environ.get("GITHUB_TOKEN", "") if token is None else token
        self.repo = repo or os.environ.get("GITHUB_REPOSITORY", "")
        self.on = bool(self.token and self.repo)
        self.http = session
        self.sha = None
        self.data = {"bot": bot, "events": [], "stats": [], "grave": [], "marks": {}, "updated": ""}
        if self.on:
            if self.http is None:
                import requests
                self.http = requests
            self._load()

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}", "Accept": "application/vnd.github+json"}

    def _load(self):
        try:
            r = self.http.get(f"{API}/repos/{self.repo}/contents/{self.path}", headers=self._headers(),
                              params={"ref": "main"}, timeout=10)
            if r.status_code == 200:
                j = r.json()
                self.sha = j.get("sha")
                self.data.update(json.loads(base64.b64decode(j.get("content") or "")))
            elif r.status_code != 404:
                print(f"[warroom] load {r.status_code}")
        except Exception as e:                           # never let the page's feed hurt the bot
            print(f"[warroom] load failed: {e}")

    def publish(self, events=(), stats=None, grave=None, marks=None):
        events = list(events)[-MAX_NEW:]
        if marks:
            self.data["marks"].update(marks)
        if not self.on or not (events or stats is not None or grave is not None):
            self._merge(events, stats, grave)
            return False
        for attempt in range(2):
            self._merge(events, stats, grave)
            body = {"message": f"warroom: {self.bot} " + (f"{len(events)} new" if events else "stats"),
                    "content": base64.b64encode(json.dumps(self.data, separators=(",", ":")).encode()).decode(),
                    "branch": "main", "committer": {"name": f"{self.bot}-bot", "email": f"{self.bot}-bot@users.noreply.github.com"}}
            if self.sha:
                body["sha"] = self.sha
            try:
                r = self.http.put(f"{API}/repos/{self.repo}/contents/{self.path}", headers=self._headers(),
                                  json=body, timeout=15)
                if r.status_code in (200, 201):
                    self.sha = r.json().get("content", {}).get("sha")
                    return True
                print(f"[warroom] save {r.status_code}")
                if r.status_code in (409, 422) and attempt == 0:
                    keep = dict(self.data)
                    self._load()                         # someone else saved first: reload, merge, retry
                    self.data["marks"].update(keep.get("marks") or {})
                    continue
            except Exception as e:
                print(f"[warroom] save failed: {e}")
            return False
        return False

    def _merge(self, events, stats, grave):
        have = {e["id"] for e in self.data["events"]}
        self.data["events"] = (self.data["events"] + [e for e in events if e["id"] not in have])[-KEEP:]
        if stats is not None:
            self.data["stats"] = stats
        if grave is not None:
            self.data["grave"] = grave
        self.data["updated"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ per-bot glue

class CryptoLive:
    """Call sync() after every save: it posts new trades.csv / rejects.csv rows as fights."""
    def __init__(self, state_dir, feed=None):
        self.dir = state_dir
        self.feed = feed or Feed("crypto")
        marks = self.feed.data["marks"]
        if "trades" not in marks:                        # first run: start from now, no backfill
            marks["trades"] = max((r["time"] for r in _read_csv(self._p("trades.csv"))), default="")
            marks["rejects"] = max((r["time"] for r in _read_csv(self._p("rejects.csv"))), default="")

    def _p(self, name):
        return os.path.join(self.dir, name)

    def _new(self):
        m = self.feed.data["marks"]
        trades = [r for r in _read_csv(self._p("trades.csv")) if r.get("time", "") > m.get("trades", "")]
        rejects = [r for r in _read_csv(self._p("rejects.csv")) if r.get("time", "") > m.get("rejects", "")]
        evs = [crypto_trade_event(r) for r in trades] + [crypto_reject_event(r) for r in rejects]
        marks = {}
        if trades:
            marks["trades"] = max(r["time"] for r in trades)
        if rejects:
            marks["rejects"] = max(r["time"] for r in rejects)
        return sorted(evs, key=lambda e: e["t"]), marks

    def sync(self):
        try:
            evs, marks = self._new()
            if evs:
                self.feed.publish(evs, marks=marks)
        except Exception as e:
            print(f"[warroom] crypto sync failed: {e}")

    def finish(self, dashboard_path):
        try:
            evs, marks = self._new()
            with open(dashboard_path) as f:
                d = json.load(f)
            s = (d.get("summary") or [{}])[0]
            stats = [["Wallet", _money(s.get("wallet")), ""],
                     [f"Since start ({_money(s.get('start'), 0)})", f"{s.get('change_pct', 0):+.2f}%",
                      "up" if (s.get("change_pct") or 0) >= 0 else "down"],
                     ["Closed trades", f"{s.get('trades', 0)} · {s.get('wins', 0)} wins", ""],
                     ["Open now", str(s.get("open_count", 0)), ""]]
            grave = [[k.get("reason"), k.get("count")] for k in (d.get("skips") or [])][:8]
            self.feed.publish(evs, stats=stats, grave=grave, marks=marks)
        except Exception as e:
            print(f"[warroom] crypto finish failed: {e}")


class VoidLive:
    """Call sync(state) after every tick: it posts new BUY/SELL log entries as fights."""
    def __init__(self, state, feed=None):
        self.feed = feed or Feed("void")
        m = self.feed.data["marks"]
        if "t" not in m:
            m["t"] = max((x.get("t", 0) for x in state.get("log", [])), default=0)

    def _new(self, s):
        last = self.feed.data["marks"].get("t", 0)
        new = sorted((x for x in s.get("log", []) if x.get("t", 0) > last and x.get("side") in ("BUY", "SELL")),
                     key=lambda x: x["t"])
        evs = []
        for x in new:
            evs.append(void_event(x, s.get("pos", {}).get(x.get("a")), s.get("rules"), len(s.get("pos", {}))))
        return evs, ({"t": new[-1]["t"]} if new else {})

    def sync(self, s):
        try:
            evs, marks = self._new(s)
            if evs:
                self.feed.publish(evs, marks=marks)
        except Exception as e:
            print(f"[warroom] void sync failed: {e}")

    def finish(self, s, skips, now_ms):
        try:
            evs, marks = self._new(s)
            cull = void_cull(skips, now_ms)
            if cull:
                evs.append(cull)
            eq = float(s.get("equity") or 0)
            start = 1000.0
            ch = (eq / start - 1) * 100 if eq else 0
            ss = s.get("strategyStart") or {}
            dip = [x for x in s.get("log", []) if x.get("side") == "SELL" and x.get("rule") == ss.get("id")]
            stats = [["Wallet", _money(eq), ""], [f"Since start ({_money(start, 0)})", f"{ch:+.2f}%", "up" if ch >= 0 else "down"],
                     ["Dip rule closed", f"{len(dip)} · {sum(1 for x in dip if (x.get('pnl') or 0) > 0)} wins", ""],
                     ["Open now", str(len(s.get("pos", {}))) + (f" ({', '.join(p['sym'].strip() for p in s['pos'].values())})" if s.get("pos") else ""), ""]]
            grave = [[k, n] for k, n in sorted((skips or {}).items(), key=lambda kv: -kv[1])[:6]]
            self.feed.publish(evs, stats=stats, grave=grave, marks=marks)
        except Exception as e:
            print(f"[warroom] void finish failed: {e}")
