"""SEC filings: each watched company's new filings from SEC EDGAR, for the bots' Discord messages. INFO ONLY.

Added 2026-12-17. On 2026-12-16 Wyatt chose INFO ONLY, like the chart read (chartread/), because no backtest shows
that filings improve the rules. Who shows what:
  - the stock bot: a block after its chart read in the nightly message (STOCK: new 8-K, 10-Q and 10-K filings)
  - the crypto bot: the same block once a day in its daily summary (CRYPTO)
  - spacex/: SpaceX's filings, more forms (SPACEX, SPACEX_FORMS), with its daily close
NOTHING HERE CHANGES A TRADE: no rule in rules/signals.py or crypto/trend.py reads it (tests/test_filings.py checks).

How it reads SEC:
- data.sec.gov/submissions/CIK##########.json: one request per company, its latest filings.
- SEC's fair-access rules: a declared User-Agent with a contact email (without the email SEC answers 403
  "Undeclared Automated Tool") and under 10 requests a second (here at least GAP seconds apart, so at most about 7
  a second). One check stops starting new requests after BUDGET seconds, so it can't hold up a bot.
- Never raises: a filings problem must never stop a bot or its Discord message. Any problem becomes a short note,
  and the next run catches up (a filing counts as new for MAX_AGE_DAYS days). A check that takes over HARD_LIMIT
  seconds is dropped for that run, however slow SEC is, so it can't push a bot's GitHub job past its time limit.
- Each filing is posted once: the accession numbers already posted are kept in a small JSON file in each bot's state
  folder, written only after Discord took the message (prepare() then posted()), so a post Discord refused shows
  them again next time. Only filings from the last MAX_AGE_DAYS days count as new, so a first run or a long outage
  posts at most a week of filings, never years.
- 8-K labels: LABELS and PRIORITY are copied from Wyatt's Brain 3D dashboard (its crawler/brain_update.py), so both
  name an 8-K the same way.
Pure Python + requests (the crypto bot's GitHub job only installs requests).
"""
import datetime as dt
import json
import os
import threading
import time
import zoneinfo

UA = "WB Capital Trading-bot wyattboening@gmail.com"      # SEC wants a name and a contact email
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
FILING_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{nodash}/{acc}-index.htm"
COMPANY_URL = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik:010d}&owner=include&count=40"
ET = zoneinfo.ZoneInfo("America/New_York")                # EDGAR dates its filings in Eastern time
GAP = 0.15             # seconds between SEC requests (at most ~7 a second; SEC allows 10)
BUDGET = 60            # seconds: after this, no new request starts this run (the rest wait for the next run)
HARD_LIMIT = 90        # seconds: a whole check that runs longer is dropped for this run (see prepare)
TIMEOUT = 10           # seconds per request
MAX_AGE_DAYS = 7       # a filing counts as new for this many days (covers weekends, holidays, a missed run)
KEEP_DAYS = 30         # posted accession numbers are remembered this long (well past MAX_AGE_DAYS)
MAX_LINES = 15         # filings listed one by one in a block; the rest are counted in one line
TITLE = "🏛️ SEC filings (info only)"
FORMS = ("8-K", "10-Q", "10-K")                         # and their amendments (/A), like the Brain 3D dashboard

# Who each check watches: {ticker: SEC CIK}. CIKs checked against SEC's company_tickers.json on 2026-12-16.
# ETF holdings move, so refresh the QQQ and XLI lists now and then.
STOCK = {
    # what the stock bot trades that files 8-K/10-Q/10-K (QQQ, IEF and XLI are funds that don't)
    "AAPL": 320193, "GLD": 1222333,
    # QQQ's 10 biggest companies on 2026-12-15 (Invesco's holdings): Apple (above), Microsoft, Alphabet (GOOGL and
    # GOOG are one company), NVIDIA, Amazon, Micron, Meta, Tesla, AMD, Broadcom. SpaceX is also in QQQ's top 10 but
    # is left out here: spacex/ posts every SpaceX filing to the same Discord channel, and each filing posts once.
    "MSFT": 789019, "GOOGL": 1652044, "NVDA": 1045810, "AMZN": 1018724, "MU": 723125, "META": 1326801,
    "TSLA": 1318605, "AMD": 2488, "AVGO": 1730168,
    # XLI's 10 biggest on 2026-12-15 (State Street's holdings)
    "GE": 40545, "RTX": 101829, "CAT": 18230, "GEV": 1996810, "UNP": 100885, "DE": 315189, "LMT": 936468,
    "ADP": 8670, "ETN": 1551182, "BA": 12927,
}
CRYPTO = {"COIN": 1679788, "HOOD": 1783879, "MSTR": 1050446}   # Coinbase, Robinhood, Strategy
SPACEX = {"SPCX": 1181412}                                     # Space Exploration Technologies Corp
# "424B*" = every 424B prospectus (424B1 ... 424B8). Schedules 13D/13G are named "SCHEDULE 13D/13G" on EDGAR since
# Dec 2024 ("SC 13D/13G" before); both count.
SPACEX_FORMS = ("8-K", "10-Q", "10-K", "4", "144", "S-1", "S-1MEF", "S-3", "S-3ASR", "S-3MEF", "424B*",
                "SC 13D", "SC 13G", "SCHEDULE 13D", "SCHEDULE 13G")

# 8-K items: copied on 2026-12-17 from Wyatt's Brain 3D dashboard (Claude artifact a00bee3e-bb76-4ac3-a690-b7d291c988a2,
# its crawler/brain_update.py). Keep the two the same.
LABELS = {
    '1.01': 'Material agreement', '1.02': 'Agreement ended', '1.03': 'Bankruptcy',
    '1.04': 'Mine safety', '1.05': 'Cybersecurity incident',
    '2.01': 'Acquisition or sale', '2.02': 'Earnings results', '2.03': 'New debt obligation',
    '2.04': 'Debt obligation triggered', '2.05': 'Restructuring costs', '2.06': 'Impairment',
    '3.01': 'Listing notice', '3.02': 'Unregistered share sale', '3.03': 'Shareholder rights change',
    '4.01': 'Auditor change', '4.02': 'Non-reliance on financials',
    '5.01': 'Change in control', '5.02': 'Leadership change', '5.03': 'Bylaws change',
    '5.04': 'Benefit plan blackout', '5.05': 'Ethics code change', '5.06': 'Shell status change',
    '5.07': 'Shareholder vote results', '5.08': 'Director nominations',
    '7.01': 'Reg FD disclosure', '8.01': 'Other events', '9.01': 'Exhibits',
}
PRIORITY = ['1.03', '4.02', '1.05', '5.01', '2.01', '2.02', '1.01', '1.02', '2.05', '2.06',
            '5.02', '2.03', '2.04', '3.01', '4.01', '3.03', '5.07', '5.03', '3.02', '5.08',
            '5.05', '5.04', '5.06', '1.04', '8.01', '7.01', '9.01']

# Plain labels for the other forms
FORM_LABELS = {
    "10-Q": "Quarterly report", "10-K": "Annual report",
    "4": "Insider bought or sold shares",
    "144": "Insider plans to sell shares",
    "S-1": "Registers shares for sale",
    "S-1MEF": "Adds shares to a registration",
    "S-3": "Shelf registration (shares it can sell later)",
    "S-3ASR": "Automatic shelf registration (shares it can sell later)",
    "S-3MEF": "Adds shares to a shelf registration",
    "424B": "Prospectus: the final terms of a sale",
    "SC 13D": "A 5%+ owner reports its stake (and may push for changes)",
    "SCHEDULE 13D": "A 5%+ owner reports its stake (and may push for changes)",
    "SC 13G": "A 5%+ owner reports a passive stake",
    "SCHEDULE 13G": "A 5%+ owner reports a passive stake",
}
LOW_TIER = ("4", "144")      # insider forms come in bunches: listed after everything else
HINTS = {("MSTR", "8.01"): "often Strategy's bitcoin buys"}     # a word on what a company's 8-Ks usually are


# ---------------------------------------------------------------- labels
def base_form(form):
    """'8-K/A' -> '8-K': an amendment counts as its form."""
    form = (form or "").strip()
    return form[:-2] if form.endswith("/A") else form


def wanted(form, forms):
    """True if `form` (or its amendment) is one of `forms` ('424B*' = every form starting with 424B)."""
    b = base_form(form)
    return bool(b) and any(b == w or (w.endswith("*") and b.startswith(w[:-1])) for w in forms)


def items_of(items):
    return [i.strip() for i in (items or "").split(",") if i.strip()]


def label_8k(items):
    """A plain label for an 8-K's items, most important first (PRIORITY): '2.02,9.01' -> 'Earnings results'.
    Item 9.01 (exhibits) is named only when it is the only item."""
    its = items_of(items)
    ranked = [i for i in PRIORITY if i in its] + [i for i in its if i not in PRIORITY]
    main = [i for i in ranked if i != "9.01"] or ranked
    if not main:
        return "Current report"
    names = [LABELS.get(i, f"Item {i}") for i in main[:3]]
    return " + ".join(names) + (f" + {len(main) - 3} more" if len(main) > 3 else "")


def _date(iso):
    try:
        return dt.date.fromisoformat(str(iso)[:10])
    except ValueError:
        return None


def long_date(iso):
    d = _date(iso)
    return f"{d:%b} {d.day}, {d.year}" if d else str(iso)


def short_date(iso):
    d = _date(iso)
    return f"{d:%b} {d.day}" if d else str(iso)


def label(f):
    """The plain label for one filing, e.g. 'Earnings results' or 'Quarterly report for the quarter ended Sep 30, 2026'."""
    form = f["form"]
    b = base_form(form)
    if b == "8-K":
        text = label_8k(f.get("items"))
        hint = next((HINTS[(f["ticker"], i)] for i in items_of(f.get("items")) if (f["ticker"], i) in HINTS), None)
        if hint:
            text += f" ({hint})"
    elif b in ("10-Q", "10-K"):
        text = FORM_LABELS[b]
        if f.get("period"):
            text += (" for the year ended " if b == "10-K" else " for the quarter ended ") + long_date(f["period"])
    elif b.startswith("424B"):
        text = FORM_LABELS["424B"]
    else:
        text = FORM_LABELS.get(b, "Filing")
    return text + (" (amended)" if form.endswith("/A") else "")


def form_name(form):
    return f"Form {form}" if base_form(form) in LOW_TIER else form


def line(f):
    """One Discord line: ticker, form, plain label, filing day and the EDGAR link (in <> so Discord shows no preview)."""
    return f"{f['ticker']} {form_name(f['form'])}: {label(f)}, filed {short_date(f['day'])} <{f['url']}>"


# ---------------------------------------------------------------- reading SEC
class SecError(Exception):
    pass


def _http_get(url, headers, timeout):
    import requests                                   # imported here: a missing package is just a problem note
    return requests.get(url, headers=headers, timeout=timeout)


class Sec:
    """SEC EDGAR reads with SEC's fair-access rules: the declared User-Agent, at least `gap` seconds between requests,
    and no new request after `budget` seconds. `get`, `sleep` and `clock` are swapped in tests."""

    def __init__(self, get=None, sleep=time.sleep, clock=time.monotonic, gap=GAP, budget=BUDGET):
        self.get, self.sleep, self.clock = get or _http_get, sleep, clock
        self.gap, self.budget = gap, budget
        self.start, self.last, self.calls = clock(), None, 0

    def out_of_time(self):
        return self.clock() - self.start >= self.budget

    def _pace(self):
        if self.last is not None:
            wait = self.gap - (self.clock() - self.last)
            if wait > 0:
                self.sleep(wait)
        self.last = self.clock()

    def json(self, url):
        """The JSON at `url`. Busy or failing answers (429, 5xx) are tried once more after 2 seconds; anything else
        raises SecError with a short reason."""
        for attempt in (1, 2):
            self._pace()
            self.calls += 1
            r = self.get(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip, deflate"}, timeout=TIMEOUT)
            code = getattr(r, "status_code", 0)
            if code == 200:
                return r.json()
            if code in (429, 500, 502, 503, 504) and attempt == 1 and not self.out_of_time():
                self.sleep(2)
                continue
            if code == 403:
                undeclared = "ndeclared" in (getattr(r, "text", "") or "")
                raise SecError("SEC refused the request (403" + (", undeclared automated tool" if undeclared else "")
                               + ")")
            raise SecError(f"SEC answered {code}")
        raise SecError("SEC answered nothing")


def company_filings(js, ticker, cik, forms, since):
    """The wanted filings filed on or after `since` (YYYY-MM-DD) in one company's submissions JSON, as dicts."""
    r = (js.get("filings") or {}).get("recent") or {}
    keys = ("accessionNumber", "filingDate", "reportDate", "acceptanceDateTime", "form", "items")
    cols = {k: r.get(k) or [] for k in keys}
    out = []
    for i in range(len(cols["accessionNumber"])):
        row = {k: (cols[k][i] if i < len(cols[k]) else "") or "" for k in keys}
        acc, day, form = row["accessionNumber"], row["filingDate"], row["form"]
        if not acc or not day or day < since or not wanted(form, forms):
            continue
        out.append({"ticker": ticker, "cik": int(cik), "form": form, "day": day, "accepted": row["acceptanceDateTime"],
                    "period": row["reportDate"], "items": row["items"], "acc": acc,
                    "url": FILING_URL.format(cik=int(cik), nodash=acc.replace("-", ""), acc=acc)})
    return out


def reason(e):
    """A short reason for a problem note."""
    if isinstance(e, SecError):
        return str(e)
    name = type(e).__name__
    if "Timeout" in name:
        return "SEC timed out"
    if "Connection" in name:
        return "couldn't connect to SEC"
    if isinstance(e, ValueError):
        return "SEC sent something unreadable"
    return name


def check(watch, seen=(), forms=FORMS, now=None, sec=None, max_age_days=MAX_AGE_DAYS):
    """(new filings, problems) for {ticker: CIK}: the wanted filings filed in the last max_age_days days that are not
    in `seen` (accession numbers already posted), newest first; problems = [(ticker, reason)]. One company's problem
    never stops the others; after the time budget the rest wait for the next run."""
    now = now or dt.datetime.now(dt.timezone.utc)
    since = (now.astimezone(ET).date() - dt.timedelta(days=max_age_days)).isoformat()
    sec = sec or Sec()
    new, got, problems = [], set(seen or ()), []
    for ticker, cik in watch.items():
        if sec.out_of_time():
            problems.append((ticker, "not checked, out of time"))
            continue
        try:
            for f in company_filings(sec.json(SUBMISSIONS.format(cik=int(cik))), ticker, cik, forms, since):
                if f["acc"] not in got:
                    got.add(f["acc"])
                    new.append(f)
        except Exception as e:  # noqa: BLE001 - one company's problem must never stop the others
            problems.append((ticker, reason(e)))
    new.sort(key=lambda f: f["accepted"] or f["day"], reverse=True)
    return new, problems


# ---------------------------------------------------------------- the Discord block
def more_line(rest):
    counts = {}
    for f in rest:
        counts[form_name(f["form"])] = counts.get(form_name(f["form"]), 0) + 1
    what = ", ".join(f"{k} ×{n}" for k, n in counts.items())
    ciks = {f["cik"] for f in rest}
    where = f" <{COMPANY_URL.format(cik=ciks.pop())}>" if len(ciks) == 1 else " (all on EDGAR)"
    return f"+{len(rest)} more: {what}{where}"


def problem_line(problems, watched):
    by = {}
    for who, why in problems:
        by.setdefault(why, []).append(who)
    if len(by) == 1 and watched and len(problems) >= watched:
        return f"Couldn't check SEC this time: {next(iter(by))}. The next run catches up."
    return ("Couldn't check " + "; ".join(f"{', '.join(who)} ({why})" for why, who in by.items())
            + ". The next run catches up.")


def block(new, problems=(), watched=0, title=TITLE, max_lines=MAX_LINES, nothing=None):
    """The Discord block: the title and one line per new filing (all other forms first, then Form 4 and Form 144;
    newest first within each), or one 'nothing new' line. Problems are said in one line at the end."""
    problems = list(problems or ())
    if new:
        ordered = sorted(new, key=lambda f: base_form(f["form"]) in LOW_TIER)    # stable: keeps newest first
        out = [f"{title}: {len(new)} new filing{'' if len(new) == 1 else 's'} (no trading rule reads these)"]
        out += [line(f) for f in ordered[:max_lines]]
        if len(ordered) > max_lines:
            out.append(more_line(ordered[max_lines:]))
    elif problems and watched and len(problems) >= watched:
        note = problem_line(problems, watched)
        return f"{title}: {note[0].lower()}{note[1:]}"
    else:
        n = max(0, watched - len(problems))
        default = f"nothing new from the {n} compan{'y' if n == 1 else 'ies'} {'checked' if problems else 'watched'}"
        out = [f"{title}: {nothing or default}."]
    if problems:
        out.append(problem_line(problems, watched))
    return "\n".join(out)


# ---------------------------------------------------------------- what was posted
def load(path):
    """The record of what was posted: {"seen": {accession number: filing day}, ...}. Empty if missing or unreadable."""
    try:
        with open(path) as f:
            s = json.load(f)
        if not isinstance(s, dict):
            raise ValueError("not a dict")
    except (OSError, ValueError):
        s = {}
    if not isinstance(s.get("seen"), dict):
        s["seen"] = {}
    return s


def remember(state, posted, now=None):
    """Marks filings as posted and forgets ones filed over KEEP_DAYS ago (too old to count as new anyway)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    seen = state.setdefault("seen", {})
    for f in posted:
        seen[f["acc"]] = f["day"]
    cut = (now.astimezone(ET).date() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    for acc in [a for a, d in seen.items() if not d or str(d) < cut]:
        del seen[acc]
    state["last_check"] = now.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    return state


def save(path, state):
    """Writes the record in one step (a crash mid-write can't leave half a file)."""
    path = str(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(state, f, indent=1, sort_keys=True)
    os.replace(path + ".tmp", path)


def _nothing():
    return None


def _note(title, e):
    try:
        return f"{title}: skipped this time ({type(e).__name__})."
    except Exception:  # noqa: BLE001
        return None


def prepare(watch, state_path, forms=FORMS, now=None, sec=None, title=TITLE, limit=HARD_LIMIT):
    """One check for a bot's Discord message, in two steps: returns (block, posted). Send the block, then call
    posted() once Discord took the message: only then are its filings remembered as posted (in `state_path`), so a
    post Discord refused shows them again next time. NEVER RAISES, and neither does posted(): any problem gives a
    short note instead, and the bot's message goes out as usual. The check runs in a helper thread and is dropped
    after `limit` seconds however slow SEC is; nothing is saved from a dropped check."""
    try:
        now = now or dt.datetime.now(dt.timezone.utc)
        state = load(state_path)
        box = {}

        def work():
            try:
                box["result"] = check(watch, state["seen"], forms, now, sec)
            except Exception as e:  # noqa: BLE001 - handed back below
                box["error"] = e

        helper = threading.Thread(target=work, name="sec-filings", daemon=True)
        helper.start()
        helper.join(limit)
        if helper.is_alive():
            return f"{title}: skipped this time (SEC was too slow). The next run catches up.", _nothing
        if "error" in box:
            raise box["error"]
        new, problems = box["result"]
        text = block(new, problems, len(watch), title)

        def posted():
            try:
                save(state_path, remember(state, new, now))
            except Exception:  # noqa: BLE001 - not remembered: they show again next time, nothing worse
                pass
        return text, posted
    except Exception as e:  # noqa: BLE001 - a filings problem must never stop a bot or its Discord message
        return _note(title, e), _nothing


def report(watch, state_path, forms=FORMS, now=None, sec=None, title=TITLE):
    """prepare() and posted() in one go: the block, remembered as posted right away. Never raises."""
    text, posted = prepare(watch, state_path, forms, now, sec, title)
    posted()
    return text
