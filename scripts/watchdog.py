"""WATCHDOG: checks both bots (crypto + stock) every 30 minutes (.github/workflows/watchdog.yml) and tells the owner on
Discord when one has stopped. Read-only for trading: it never places, changes or skips a trade.

- Crypto bot: alarm if their state hasn't been saved for STALE_MIN minutes and no
  run has started recently, or if their last runs keep failing. A stalled bot is restarted (the same
  thing the workflow's hourly timer does). Alarm if the repo is private (free GitHub minutes are limited then).
- Stock (rules) bot: on market days, alarm if its nightly commit ("rules-bot YYYY-MM-DD") is missing
  past its deadline (the alarm stays until the bot runs again), or if its last run failed. If GitHub never started
  the night's run, the watchdog starts it (from 9:30 PM, or until 8 AM the next morning: the bot still acts on that
  close before the open). Added 2026-12-11.
- SpaceX watcher (info only, added 2026-12-18): on market days, alarm if its "spacex-watch YYYY-MM-DD" commit is
  missing by SPACEX_DUE (it runs at 4:47 PM Central), or if its last FAILS runs failed. If GitHub never started that
  day's run, the watchdog starts it once.
- One alert per problem, a reminder every REMIND_H hours while it lasts, an "all clear" when fixed, and
  a daily status line after 11 PM Central (after the stock bot's deadline, so it reports the real result); if GitHub
  skipped the watchdog that late (it often runs only every 1-2 hours), the line comes on its next run instead.
  Alert memory lives in watchdog/state.json.

    python scripts/watchdog.py          (needs GITHUB_TOKEN, GITHUB_REPOSITORY; DISCORD_WEBHOOK_URL optional)
"""
import base64
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

CT = ZoneInfo("America/Chicago")
API = "https://api.github.com"
STATE_PATH = "watchdog/state.json"
STALE_MIN = 150                # the crypto bot runs hourly (GitHub's timer can run late); was 50 while it ran nonstop
RECENT_START_MIN = 15          # a run that started this recently may still be going (runs time out at 10)
FAILS = 2                      # this many failed runs in a row = problem
REMIND_H = 6
DAILY_HOUR = 23                # after the stock bot's deadline below, so the daily line is accurate
BOTS = {"crypto": ("crypto-bot.yml", "crypto/state", "Crypto bot")}
STOCK_WF = "rules-bot.yml"
STOCK_RESTART = (21, 30)       # no stock run yet by 9:30 PM Central (due 7:31 PM): the watchdog starts it
STOCK_LATE_UNTIL = 8           # ...or the next morning until 8 AM Central (the bot acts on the close until the open)
RUNNING = ("in_progress", "queued", "pending", "waiting", "requested")
STOCK_START = dt.date(2026, 12, 8)     # rules bot replaced the Claude stock team on Dec 7
STOCK_DUE = [("rules-bot", 22, 30)]   # rules bot commits "rules-bot YYYY-MM-DD" after its 7:31 PM run;
                                      # GitHub's timer often starts it an hour+ late (Dec 7: 8:40 PM), so allow until 10:30
SPACEX_WF = "spacex-watch.yml"
SPACEX_START = dt.date(2026, 12, 18)  # first full day the watchdog checks it (the watcher was added Dec 17)
SPACEX_DUE = (21, 30)                 # its post (due ~4:47 PM Central) must be committed by 9:30 PM Central
# NYSE full-day closures (no stock routines expected)
HOLIDAYS = {"2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
            "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"}


def market_day(d):
    return d.weekday() < 5 and d.isoformat() not in HOLIDAYS and d >= STOCK_START


def last_due_night(local):
    """The latest market day whose stock run is past its deadline (STOCK_DUE), or None."""
    d = local.date()
    if (local.hour, local.minute) < STOCK_DUE[0][1:]:
        d -= dt.timedelta(days=1)
    for _ in range(10):
        if market_day(d):
            return d
        d -= dt.timedelta(days=1)
    return None


def stock_ran(info, d, or_later=False):
    """True if the stock bot's commit for night d ("rules-bot YYYY-MM-DD") is there (or_later: or one for a later night)."""
    days = [x.split()[1] for x in info.get("stock", []) if x.startswith("rules-bot ") and len(x.split()) > 1]
    return any(x == str(d) or (or_later and x > str(d)) for x in days)


def find_problems(now, info):
    """now: aware datetime. info: {"public": bool, "bots": {key: {"last": dt|None, "started": dt|None,
    "running": bool, "fails": int}}, "stock": [rules/state commit messages of the last few days],
    "stock_running": bool, "stock_failed": bool (its last finished run failed), "stock_restarted": "YYYY-MM-DD" (the
    night the watchdog last started it), "spacex": {"commits": [spacex/state commit messages], "running": bool,
    "fails": int} (optional), "spacex_restarted": "YYYY-MM-DD"}.
    Returns ({problem_key: message}, [bots to restart: "crypto", "stock:YYYY-MM-DD" or "spacex:YYYY-MM-DD"])."""
    probs, restart = {}, []
    if info.get("public") is False:
        probs["private"] = "The repo is private, so GitHub's free run-time is limited and the bots may stop when it runs out."
    for key, b in info.get("bots", {}).items():
        name = BOTS[key][2]
        last, started = b.get("last"), b.get("started")
        quiet = (now - last).total_seconds() / 60 if last else 1e9
        recent = started and (now - started).total_seconds() / 60 < RECENT_START_MIN
        if quiet > STALE_MIN and not recent:
            probs[f"{key}-stale"] = (f"{name} hasn't saved anything for {quiet / 60:.1f} hours" if last else
                                     f"{name} has never saved its state") + "."
            if info.get("public") is not False and not b.get("running"):
                restart.append(key)
        if b.get("fails", 0) >= FAILS:
            probs[f"{key}-failing"] = f"{name}: its last {b['fails']} runs failed. Check the Actions tab on GitHub."
    local = now.astimezone(CT)
    night = last_due_night(local)
    if night and not stock_ran(info, night, or_later=True):   # open until the bot runs again (no false all-clear at midnight)
        routine, h, m = STOCK_DUE[0]
        probs[f"stock-{routine}"] = (f"Stock bot: no run logged for {night:%a %b %d} "
                                     f"(due by {h % 12 or 12}:{m:02d} {'AM' if h < 12 else 'PM'}).")
    if info.get("stock_failed"):
        probs["stock-failed"] = ("Stock bot: its last run failed on GitHub. It says what happened on Discord when it "
                                 "can; check the Actions tab.")
    sx = info.get("spacex")
    if sx is not None:                                        # SpaceX watcher (info only)
        d = local.date() if (local.hour, local.minute) >= SPACEX_DUE else local.date() - dt.timedelta(days=1)
        for _ in range(10):                                   # the latest market day past its deadline
            if market_day(d):
                break
            d -= dt.timedelta(days=1)
        if d >= SPACEX_START and f"spacex-watch {d}" not in sx.get("commits", []):   # open until it posts (no all-clear at midnight)
            probs["spacex-missing"] = f"SpaceX watcher: no post logged for {d:%a %b %d} (due by 9:30 PM)."
            if (d == local.date() and not sx.get("running") and info.get("public") is not False
                    and info.get("spacex_restarted") != str(d)):
                restart.append(f"spacex:{d}")
        if sx.get("fails", 0) >= FAILS:
            probs["spacex-failing"] = (f"SpaceX watcher: its last {sx['fails']} runs failed. Check the Actions tab "
                                       "on GitHub.")
    for d, due in ((local.date(), (local.hour, local.minute) >= STOCK_RESTART),
                   (local.date() - dt.timedelta(days=1), local.hour < STOCK_LATE_UNTIL)):
        if (due and market_day(d) and not stock_ran(info, d) and not info.get("stock_running")
                and info.get("public") is not False and info.get("stock_restarted") != str(d)):
            restart.append(f"stock:{d}")
            break
    return probs, restart


def report_day(local):
    """The day the daily check reports on: today from DAILY_HOUR on, else yesterday. So when GitHub skips the
    watchdog's late runs, the check still comes, on its next run."""
    return local.date() if local.hour >= DAILY_HOUR else local.date() - dt.timedelta(days=1)


def plan_messages(now, probs, state, status_line):
    """Decides what to post. Returns (messages, new_state)."""
    state = dict(state, open=dict(state.get("open") or {}), daily=state.get("daily", ""))
    out, iso = [], now.isoformat(timespec="minutes")
    for k, msg in probs.items():
        o = state["open"].get(k)
        if not o:
            state["open"][k] = {"since": iso, "alerted": iso}
            out.append(f"🚨 Watchdog: {msg}")
        elif now - dt.datetime.fromisoformat(o["alerted"]) >= dt.timedelta(hours=REMIND_H):
            o["alerted"] = iso
            out.append(f"⏰ Watchdog reminder (since {dt.datetime.fromisoformat(o['since']).astimezone(CT):%a %I:%M %p}): {msg}")
    for k in [k for k in state["open"] if k not in probs]:
        del state["open"][k]
        out.append(f"✅ Watchdog: fixed — {k.replace('-', ' ')} is back to normal.")
    day = report_day(now.astimezone(CT))
    if state["daily"] < day.isoformat():
        state["daily"] = day.isoformat()
        head = f"✅ Watchdog daily check ({day:%a %b %d}): both bots are running." if not probs else \
               f"⚠️ Watchdog daily check ({day:%a %b %d}): {len(probs)} problem(s) open."
        out.append(head + "\n" + (status_line(day) if callable(status_line) else status_line))
    return out, state


# ------------------------------------------------------------------ GitHub + Discord (not unit-tested)

def _gh(http, token, path, method="GET", **kw):
    return http.request(method, f"{API}{path}", timeout=20, **kw,
                        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})


def _when(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def gather(http, token, repo, now):
    info = {"bots": {}, "stock": []}
    r = _gh(http, token, f"/repos/{repo}")
    info["public"] = (not r.json().get("private")) if r.status_code == 200 else None
    for key, (wf, path, _) in BOTS.items():
        b = {}
        c = _gh(http, token, f"/repos/{repo}/commits", params={"path": path, "per_page": 1})
        if c.status_code == 200 and c.json():
            b["last"] = _when(c.json()[0]["commit"]["committer"]["date"])
        runs = _gh(http, token, f"/repos/{repo}/actions/workflows/{wf}/runs", params={"per_page": 10})
        rs = runs.json().get("workflow_runs", []) if runs.status_code == 200 else []
        b["running"] = any(x["status"] in RUNNING for x in rs)
        starts = [_when(x.get("run_started_at") or x["created_at"]) for x in rs]
        b["started"] = max(starts) if starts else None
        fails = 0
        for x in rs:
            if x["status"] != "completed" or x["conclusion"] in ("cancelled", "skipped"):
                continue
            if x["conclusion"] != "failure":
                break
            fails += 1
        b["fails"] = fails
        info["bots"][key] = b
    since = now.astimezone(CT).replace(hour=0, minute=0, second=0, microsecond=0) - dt.timedelta(days=5)
    c = _gh(http, token, f"/repos/{repo}/commits", params={"path": "rules/state", "since": since.isoformat(), "per_page": 50})
    if c.status_code == 200:
        info["stock"] = [x["commit"]["message"].split("\n")[0] for x in c.json()]
    runs = _gh(http, token, f"/repos/{repo}/actions/workflows/{STOCK_WF}/runs", params={"per_page": 5})
    rs = runs.json().get("workflow_runs", []) if runs.status_code == 200 else []
    info["stock_running"] = any(x["status"] in RUNNING for x in rs)
    done = [x for x in rs if x["status"] == "completed" and x["conclusion"] not in ("cancelled", "skipped")]
    info["stock_failed"] = bool(done) and done[0]["conclusion"] in ("failure", "timed_out", "startup_failure")
    sx = {"commits": []}
    c = _gh(http, token, f"/repos/{repo}/commits", params={"path": "spacex/state", "since": since.isoformat(), "per_page": 20})
    if c.status_code == 200:
        sx["commits"] = [x["commit"]["message"].split("\n")[0] for x in c.json()]
    runs = _gh(http, token, f"/repos/{repo}/actions/workflows/{SPACEX_WF}/runs", params={"per_page": 5})
    rs = runs.json().get("workflow_runs", []) if runs.status_code == 200 else []
    sx["running"] = any(x["status"] in RUNNING for x in rs)
    fails = 0
    for x in rs:
        if x["status"] != "completed" or x["conclusion"] in ("cancelled", "skipped"):
            continue
        if x["conclusion"] not in ("failure", "timed_out", "startup_failure"):
            break
        fails += 1
    sx["fails"] = fails
    info["spacex"] = sx
    return info


def status_line(now, info, day=None):
    """One line on both bots for the daily check. day: the night the stock part reports on (default: today, Central)."""
    parts = []
    for key, b in info["bots"].items():
        last = b.get("last")
        parts.append(f"{BOTS[key][2]}: last save {int((now - last).total_seconds() // 60)} min ago" if last else f"{BOTS[key][2]}: no saves")
    day = day or now.astimezone(CT).date()
    if market_day(day):
        when = "tonight" if day == now.astimezone(CT).date() else f"on {day:%a %b %d}"
        if stock_ran(info, day):
            parts.append(f"Stock bot: ran {when}" + (" (the watchdog had to start it)"
                                                     if info.get("stock_restarted") == str(day) else ""))
        else:
            parts.append(f"Stock bot: no run logged {when}")
    else:
        parts.append("Stock bot: market closed" + (" today" if day == now.astimezone(CT).date() else f" on {day:%a %b %d}"))
    sx = info.get("spacex")
    if sx is not None and market_day(day) and day >= SPACEX_START:
        parts.append("SpaceX: posted" if f"spacex-watch {day}" in sx.get("commits", []) else "SpaceX: no post logged")
    return " · ".join(parts)


def main():
    import requests
    token, repo = os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repo:
        print("watchdog: needs GITHUB_TOKEN and GITHUB_REPOSITORY")
        return 1
    http = requests.Session()
    now = dt.datetime.now(dt.timezone.utc)
    f = _gh(http, token, f"/repos/{repo}/contents/{STATE_PATH}", params={"ref": "main"})
    sha, state = None, {}
    if f.status_code == 200:
        sha = f.json()["sha"]
        state = json.loads(base64.b64decode(f.json()["content"]))
    saved = state
    info = gather(http, token, repo, now)
    info["stock_restarted"] = state.get("stock_restart", "")
    info["spacex_restarted"] = state.get("spacex_restart", "")
    probs, restart = find_problems(now, info)
    for key in restart:
        stock = key.startswith("stock:")
        spacex = key.startswith("spacex:")
        wf = STOCK_WF if stock else SPACEX_WF if spacex else BOTS[key][0]
        r = _gh(http, token, f"/repos/{repo}/actions/workflows/{wf}/dispatches", "POST", json={"ref": "main"})
        print(f"restart {key}: {r.status_code}")
        if r.status_code == 204 and stock:
            state = dict(state, stock_restart=key.split(":", 1)[1])
            info["stock_restarted"] = state["stock_restart"]
            if "stock-rules-bot" in probs:
                probs["stock-rules-bot"] += " GitHub never started it, so the watchdog did."
        elif r.status_code == 204 and spacex:
            state = dict(state, spacex_restart=key.split(":", 1)[1])
            probs["spacex-missing"] += " GitHub never started it, so the watchdog did."
        elif r.status_code == 204:
            probs[f"{key}-stale"] += " The watchdog restarted it."
    msgs, new_state = plan_messages(now, probs, state, lambda day: status_line(now, info, day))
    hook = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    for m in msgs:
        print(m)
        if hook:
            try:
                http.post(hook, json={"username": "Bot Watchdog", "content": m[:1900]}, timeout=15)
            except requests.RequestException as e:
                print(f"discord failed: {e}")
    if new_state != saved:
        body = {"message": "watchdog: state", "branch": "main",
                "content": base64.b64encode(json.dumps(new_state, indent=1).encode()).decode(),
                "committer": {"name": "watchdog", "email": "watchdog@users.noreply.github.com"}}
        if sha:
            body["sha"] = sha
        r = _gh(http, token, f"/repos/{repo}/contents/{STATE_PATH}", "PUT", json=body)
        print(f"state save: {r.status_code}")
    print("problems:", probs or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
