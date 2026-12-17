"""The rules bot: plain Python, no AI in the loop. Runs once each trading evening after the close.

It reads rules/approved.json (written from a PASSING Colab backtest v9 run), works out tonight's
signals with rules/signals.py (the same code the backtest uses), and queues market orders that fill
at the next open. It must be the ONLY thing trading its Alpaca paper account.

Safety (can only make the bot do LESS, never change a rule):
  - rules/PAUSE exists     -> no new sleeve buys and no core switch-ins; exits and stops keep working.
  - rules/SELL_ALL exists  -> sell everything the account holds, then pause (works even when halted, below).
  - account down >5% today -> the bot creates rules/PAUSE itself and alerts you.
  - account down >3% today -> no new sleeve buys tonight (clears itself tomorrow).
  - equity under 90% of the start -> PAUSE (Wyatt's 10% max drawdown).
  - positions it didn't place / that don't match its records -> it stops trading and alerts you.
  - no borrowing: core 70% + at most 3 sleeves x 10% = 100% of equity, never more.
Added 2026-12-11 (plumbing only; no rule changed):
  - every sleeve's 8% stop is checked each night; one that Alpaca no longer runs (cancelled, expired, rejected) is
    put back, or the shares are sold at the open if the price already fell through it.
  - an order Alpaca refuses is reported (ALERT) instead of stopping the run; a core switch never buys the new asset
    if the old one couldn't be sold.
  - every order carries the bot's own name for it, so a run started twice in one night never sends it twice.
  - a crash saves what was done so far (every order already sent), logs it and alerts.
  - a run GitHub starts late (after midnight, before the 9:30 AM open) still acts on the last close.
Added 2026-12-12 (quant review; each makes the live bot do what the v9/v10 backtests already assume, no rule changed):
  - a sleeve whose stop sold it today doesn't buy again tonight (the backtest waits a day after a stop).
  - when a sleeve buy fills, its stop moves to 8% below the price paid (the backtest's stop), not 8% below the close.
  - a crossover from a night the bot didn't run is bought on the next run while the fast average is still above the
    slow one (the backtest takes every crossover; at most CATCH_UP_DAYS trading days back).
  - prices come from all US exchanges (SIP), like the backtests' official prices; an ALERT says when Alpaca refused
    and IEX-only prices were used.
  - reporting: the 3/6/12-month checks also compare the bot with SPY held at the bot's own worst drop.
Added 2026-12-17 (reporting only, no rule changed; Wyatt chose info only on Dec 16):
  - the nightly message ends with "SEC filings (info only)" after the chart read: new 8-K, 10-Q and 10-K filings of
    AAPL, GLD and the biggest companies in QQQ and XLI (filings/). Fetched after every order of the night was sent;
    a filings problem never stops the run or its message.
Run:  python -m rules.bot   (needs ALPACA_API_KEY / ALPACA_SECRET_KEY)
"""
import csv
import datetime as dt
import json
import math
import os
import pathlib
import sys
import time
import traceback
import zoneinfo

import requests

from rules import signals as sg

ROOT = pathlib.Path(__file__).resolve().parent
APPROVED = ROOT / "approved.json"
PAUSE = ROOT / "PAUSE"
SELL_ALL = ROOT / "SELL_ALL"
STATE_DIR = ROOT / "state"
ET = zoneinfo.ZoneInfo("America/New_York")
BAD_DAY_PAUSE = -0.05
BAD_DAY_SKIP = -0.03
FLOOR = 0.90
CHECKPOINTS = [("3-month", 91), ("6-month", 182), ("12-month", 365)]   # reporting only: bot vs SPY verdicts
SCORECARD_MIN_TRADES = 50   # closed paper trades (with a net gain) before real money is even discussed
BACKTEST_COST = 0.0005    # the v9 backtest charges 0.05% a trade on top of the open price (fill check compares to this)
OPEN_TIME = dt.time(9, 30)  # a run that starts after midnight still acts on the last close if it is before the open
DEAD = ("canceled", "expired", "rejected", "done_for_day", "suspended")   # Alpaca order states that no longer work
CANCEL_WAIT = 10            # seconds to wait for Alpaca to confirm a cancelled stop before selling its shares
DEFAULT_STOP = 0.08         # the sleeves' stop when approved.json has none for a sleeve
CATCH_UP_DAYS = 5           # a crossover from a night the bot didn't run is caught up at most this many trading days on
STOP_MOVE_MIN = 0.001       # a stop is moved to the fill price only if that changes it by 0.1%+ (not for a cent of rounding)


def load_json(path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


class Bot:
    def __init__(self, broker, state_dir=STATE_DIR, approved_path=APPROVED, pause_path=PAUSE,
                 sell_all_path=SELL_ALL, today=None, notify=None, now=None, sleep=None, filings=None):
        self.b = broker
        self.dir = pathlib.Path(state_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.dir / "state.json"
        self.approved_path, self.pause_path, self.sell_all_path = map(pathlib.Path, (approved_path, pause_path, sell_all_path))
        if now is None:              # tests pass only `today`: they run at the usual 8:31 PM Eastern
            now = dt.datetime.combine(today, dt.time(20, 31), ET) if today else dt.datetime.now(ET)
        self.now = now
        self.today = today or now.date()
        self.notify_fn = notify or discord
        self.sleep = sleep or time.sleep
        self.msgs, self.alerts = [], []
        self.state = load_json(self.state_path, {})
        self.state.setdefault("core", {"symbol": None, "qty": 0})
        self.state.setdefault("sleeves", {})
        self.state.setdefault("pending", [])
        self.ap = {}
        self.bars = None     # today's daily bars, set in run(); used by the fill check
        self.chart_text = None   # tonight's chart read (info only), near the end of the message (before SEC filings)
        # SEC filings block (info only, filings/; added 2026-12-17). Off unless main() passes the real check, so tests
        # never reach SEC. Fetched in finish(), after every order of the night was sent, on trading nights only.
        self.filings_fn, self.filings_on = filings, False
        self.dead_stops, self.stop_note = [], None
        self.stopped_today = set()   # sleeves whose stop sold them on tonight's session (no new buy tonight)
        self.names = set()   # order names used this run

    # ---------- helpers ----------
    def say(self, m):
        self.msgs.append(m)

    def alert(self, m):
        self.alerts.append(m)

    def save(self):
        """Writes state.json in one step (a crash mid-write can't leave half a file)."""
        tmp = self.state_path.with_name(self.state_path.name + ".tmp")
        tmp.write_text(json.dumps(self.state, indent=1, default=str))
        tmp.replace(self.state_path)

    def log_trade(self, **row):
        f = self.dir / "trades.csv"
        new = not f.exists()
        with f.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["date", "role", "id", "side", "symbol", "qty", "price", "ret", "why"])
            if new:
                w.writeheader()
            w.writerow({k: row.get(k, "") for k in w.fieldnames})

    def finish(self, status):
        self.state["last_run"] = str(self.today)
        self.state["last_status"] = status
        self.save()
        with (self.dir / "runs.log").open("a") as fh:
            fh.write(f"{self.today} {status} | " + " | ".join(self.alerts + self.msgs)[:900] + "\n")
        if self.alerts or self.msgs:
            head = f"Rules bot {self.today}: {status}"
            body = "\n".join([head] + ["ALERT: " + a for a in self.alerts] + self.msgs)
            if self.chart_text:                              # info only; kept out of runs.log
                body += "\n\n" + self.chart_text
            filings_text, filings_posted = self.filings_read()   # info only, after the chart read; not in runs.log
            if filings_text:
                body += "\n\n" + filings_text
            try:
                sent = self.notify_fn(body)
            except Exception as e:  # noqa: BLE001 - a Discord problem must never undo the night's bookkeeping
                print(f"[discord] failed: {type(e).__name__}: {e}")
                sent = False
            if filings_posted and sent is not False:     # False = Discord didn't take it: show them again next time
                try:
                    filings_posted()
                except Exception:  # noqa: BLE001
                    pass
        return status

    def crashed(self, err):
        """The run stopped on an error (Alpaca down, odd data, a bug). Saves what was done so far (every order already
        sent is in state["pending"], saved as it was sent), logs it and alerts on Discord. Added 2026-12-11: before, a
        crash lost the night's state and sent nothing, so orders already sent were later seen as foreign positions."""
        self.alert(f"The run stopped with an error: {type(err).__name__}: {str(err)[:200]}. Orders it sent before "
                   "that are saved and checked tomorrow; nothing else was done tonight.")
        try:
            return self.finish("CRASHED")
        except Exception as e:  # noqa: BLE001 - last resort: at least say it in the GitHub log
            print(f"could not save after the crash: {type(e).__name__}: {e}")
            return "CRASHED"

    # ---------- main ----------
    def run(self):
        ap = load_json(self.approved_path, None)
        if not ap or ap.get("synthetic") or not ap.get("backtester_ok") or not ap.get("core_ok"):
            try:                                    # prove the keys work while waiting for approval
                acct = self.b.account()
                self.say(f"Alpaca keys work (paper equity ${float(acct['equity']):,.0f}).")
            except Exception as e:                  # noqa: BLE001 - report any login problem
                self.alert(f"Alpaca rejected the keys: {str(e)[:150]}")
            if self.state.get("not_approved_said") != str(self.today):
                self.state["not_approved_said"] = str(self.today)
                self.say("No approved rules yet (rules/approved.json missing or from a failed/synthetic backtest). Not trading.")
            return self.finish("not approved")
        self.ap = ap
        clock = self.b.clock()
        if clock.get("is_open"):
            return self.finish("skipped: market open (this bot runs after the close)")
        core, sleeves = ap["core"], ap.get("sleeves", [])
        syms = sorted({core["engine"], core["safe"], "SPY"} | {s["ticker"] for s in sleeves}
                      | {r["symbol"] for r in self.state["sleeves"].values()}
                      | ({self.state["core"]["symbol"]} if self.state["core"]["symbol"] else set()))
        bars = self.b.daily_bars(syms)
        self.bars = bars
        if getattr(self.b, "feed", "sip") == "iex":
            why = getattr(self.b, "feed_error", None)
            self.alert("The all-exchange (SIP) prices failed tonight" + (f" ({why})" if why else "") + ", so the rules "
                       "used IEX-only prices (one exchange; the backtests use all-exchange prices). Close calls may "
                       "differ from the backtest.")
        C = bars["C"]
        session = self.session_day(C)
        if session is None:
            return self.finish("skipped: no completed bar for today (holiday or data not ready)")
        if session != self.today:
            self.say(f"Late start (GitHub started this run at {self.now:%a %I:%M %p} Eastern): acting on the "
                     f"{session} close; orders still fill at the next open.")
            self.today = session
        self.chart_text = self.chart_read(bars, [core["engine"], core["safe"]] + [s["ticker"] for s in sleeves] + ["SPY"])
        self.filings_on = True       # a trading night: the SEC filings block comes after the chart read (finish())

        self.check_pending()
        self.check_stops()
        acct = self.b.account()
        last = float(acct.get("last_equity") or acct["equity"])
        equity, at_close = self.close_equity(acct, C)
        closes = self.state.setdefault("closes", {})
        if at_close:                                 # "today" from the bot's own value at the last close, if it has it
            prev = str(C.index[-2].date()) if len(C.index) > 1 else None
            last = closes.get(prev) or last
            closes[str(self.today)] = round(equity, 2)
            for d in sorted(closes)[:-10]:
                del closes[d]
        self.state.setdefault("start_equity", equity)
        self.state["peak"] = max(self.state.get("peak", equity), equity)
        day = equity / last - 1 if last else 0.0
        self.state["worst_drop"] = min(self.state.get("worst_drop", 0.0), equity / self.state["peak"] - 1)
        self.say(f"Equity ${equity:,.0f}{' at the close' if at_close else ''} ({day:+.2%} today, "
                 f"{equity / self.state['start_equity'] - 1:+.2%} since start).")
        yard = self.spy_yardstick(C, equity)
        if yard:
            self.say(yard)
        for m in self.checkpoints(equity):
            self.say(m)

        matched = self.reconcile()
        if day <= BAD_DAY_PAUSE and not self.pause_path.exists():
            self.pause_path.write_text(f"auto-paused {self.today}: account fell {day:.1%} in one day\n")
            self.alert(f"Account fell {day:.1%} today -> bot PAUSED (delete rules/PAUSE to resume).")
        if equity < FLOOR * self.state["start_equity"] and not self.pause_path.exists():
            self.pause_path.write_text(f"auto-paused {self.today}: equity under {FLOOR:.0%} of start\n")
            self.alert("Equity is 10%+ below the start -> bot PAUSED (Wyatt's max drawdown).")

        if self.sell_all_path.exists():              # read even when positions don't match: the panic button must work
            self.sell_everything()
            self.sell_all_path.unlink()
            self.pause_path.write_text(f"paused {self.today} after SELL_ALL\n")
            return self.finish("SELL_ALL: selling everything, now paused")
        if not matched:
            return self.finish("HALTED: positions don't match the bot's records")

        self.guard_stops()
        paused = self.pause_path.exists()
        if paused:
            self.say("PAUSED: no new sleeve buys or core switch-ins; exits and stops still work.")
        self.do_core(core, C, equity, paused)
        self.do_sleeves(ap, sleeves, bars, equity, paused or day <= BAD_DAY_SKIP)
        if self.stop_note:
            self.say(self.stop_note)
        self.say(self.scorecard())
        fs = self.fill_summary()
        if fs:
            self.say(fs)
        return self.finish("ok" if not self.alerts else "warning")

    def session_day(self, C):
        """The trading day whose close this run acts on, or None (holiday, data not ready). Normally today. GitHub
        sometimes starts the 7:31 PM run hours late: a run after midnight but before the 9:30 AM open still acts on the
        last trading day's close, and its orders still fill at that next open, as the backtest assumes. Only the
        weekday right before counts (after a holiday it skips, as before). Added 2026-12-11: before, a run that
        started after midnight Eastern skipped the night."""
        if C.empty:
            return None
        last = C.index[-1].date()
        early = self.now.time() < OPEN_TIME
        if last == self.today:
            return None if early else last          # a bar dated today before the open is pre-market, not a close
        before = self.today - dt.timedelta(days={0: 3, 6: 2}.get(self.today.weekday(), 1))   # Mon -> Fri, Sun -> Fri
        if early and last == before:
            return last
        return None

    def close_equity(self, acct, C):
        """(the account's value at this session's close, True): cash + shares x the session's closing price, from the
        same daily bars the rules use. If Alpaca sent no cash or a held symbol has no bar for the session, it falls
        back to (Alpaca's live equity, False), as before. Added 2026-12-11: after the close, Alpaca's live 'equity'
        prices positions at after-hours trades, which were 0.5-1% below the close on Dec 8-10, 2026 (Dec 10 read
        -3.18% for the day, past the -3% bad-day line, vs about -2.4% close to close). The backtests, the SPY
        yardstick, the sizing and the bad-day rules all mean the close."""
        live = float(acct["equity"])
        try:
            total = float(acct["cash"])
            for sym, qty in self.b.positions().items():
                px = C[sym].dropna() if sym in C.columns else None
                if px is None or px.empty or px.index[-1].date() != self.today:
                    return live, False
                total += qty * float(px.iloc[-1])
            return total, True
        except (KeyError, TypeError, ValueError):
            return live, False

    def first_equity_date(self):
        """Date of the first runs.log line that reported equity (when the bot's money started), or None."""
        f = self.dir / "runs.log"
        if f.exists():
            for line in f.read_text().splitlines():
                if " | Equity $" in line or line[11:].startswith("ok | Equity $"):
                    return line[:10]
        return None

    def spy_yardstick(self, C, equity):
        """REPORTING ONLY (added 2026-12-10, Wyatt said go): what the starting money would be worth sitting in plain
        SPY since the bot started. Saves SPY's close for each night since the start in state["bench"] (read by
        rules/dashboard_export.py). Changes no trade and no rule; any problem just skips the line."""
        try:
            b = self.state.setdefault("bench", {"symbol": "SPY", "closes": {}})
            b.setdefault("closes", {})
            b.setdefault("start_date", self.first_equity_date() or str(self.today))
            for d, px in C["SPY"].dropna().items():
                if str(d.date()) >= b["start_date"]:
                    b["closes"][str(d.date())] = round(float(px), 4)
            closes = b["closes"]
            if not closes:
                return None
            start = self.state["start_equity"]
            spy = start * closes[max(closes)] / closes[min(closes)]
            gap = (equity / start - spy / start) * 100
            side = "ahead of" if gap >= 0 else "behind"
            return f"SPY yardstick: ${spy:,.0f} ({spy / start - 1:+.2%} since start); bot is {abs(gap):.2f} pts {side} SPY."
        except Exception:  # noqa: BLE001 - reporting must never break a run
            return None

    def checkpoints(self, equity):
        """REPORTING ONLY (added 2026-12-10, Wyatt said go): at 3, 6 and 12 months after the start, one verdict each:
        the bot's return and worst drop vs plain SPY over the same time. The bot's goal is smaller drops than SPY,
        so 'goal met' = its worst drop was smaller. Each verdict is said once and saved in state["checkpoints"].
        Changes no trade and no rule; any problem just skips it."""
        out = []
        try:
            b = self.state.get("bench") or {}
            closes, start_date = b.get("closes") or {}, b.get("start_date")
            if not closes or not start_date:
                return out
            done = self.state.setdefault("checkpoints", {})
            start = self.state["start_equity"]
            c0 = closes[min(closes)]
            peak, spy_worst = None, 0.0
            for d in sorted(closes):
                v = closes[d]
                peak = v if peak is None else max(peak, v)
                spy_worst = min(spy_worst, v / peak - 1)
            bot_ret, spy_ret = equity / start - 1, closes[max(closes)] / c0 - 1
            bot_worst = self.state.get("worst_drop", 0.0)
            # Same risk (added 2026-12-12, quant review): SPY held at the share that gives the bot's own worst drop, the
            # rest in cash at 0% (as in the bot's backtests). A bot that holds cash gets smaller drops than SPY
            # automatically; this asks whether it earned more than SPY at the SAME risk. Over 100% = SPY alone had the
            # smaller drop.
            share = bot_worst / spy_worst if spy_worst < 0 else None
            for name, days in CHECKPOINTS:
                due = dt.date.fromisoformat(start_date) + dt.timedelta(days=days)
                if name in done or self.today < due:
                    continue
                met = bot_worst > spy_worst
                done[name] = {"date": str(self.today), "bot_return": round(bot_ret, 4), "spy_return": round(spy_ret, 4),
                              "bot_worst_drop": round(bot_worst, 4), "spy_worst_drop": round(spy_worst, 4), "goal_met": met}
                line = (f"{name.upper()} CHECK: bot {bot_ret:+.1%} vs SPY {spy_ret:+.1%}; worst drop bot {bot_worst:.1%} "
                        f"vs SPY {spy_worst:.1%} -> goal (smaller drops than SPY) {'MET' if met else 'NOT met'}.")
                if share is not None:
                    same = share * spy_ret
                    beat = bot_ret > same
                    done[name].update({"spy_same_risk_share": round(share, 4), "spy_same_risk_return": round(same, 4),
                                       "beat_same_risk": beat})
                    line += (f" Same risk: SPY held at the bot's worst drop ({share:.0%} SPY, rest in cash) {same:+.1%} "
                             f"vs bot {bot_ret:+.1%} -> bot {'AHEAD' if beat else 'BEHIND'} at equal risk"
                             + (" (over 100%: SPY alone had the smaller drop)." if share > 1 else "."))
                out.append(line)
        except Exception:  # noqa: BLE001 - reporting must never break a run
            return []
        return out

    def chart_read(self, bars, symbols):
        """REPORTING ONLY (added 2026-12-10; Wyatt: "add everything you see fit"): the AI trading course's chart read
        (chartread/: swing trend daily and weekly, support/resistance zones, MACD 3/10/16, 50-day average) for each
        asset the bot trades, plus SPY. Saved in state["chart_read"] for the Flow screen and in chart_reads.csv;
        returned as the text block near the end of tonight's Discord message (only the SEC filings block comes after
        it). No rule reads it. Never raises."""
        try:
            import chartread
            reads = []
            for sym in dict.fromkeys(symbols):
                c = bars["C"][sym].dropna()
                if c.empty:
                    continue
                h, lo = bars["H"][sym].reindex(c.index).fillna(c), bars["L"][sym].reindex(c.index).fillna(c)
                r = chartread.read(sym, [str(d.date()) for d in c.index], h.tolist(), lo.tolist(), c.tolist())
                if r:
                    reads.append(r)
            if not reads:
                return None
            self.state["chart_read"] = {"day": str(self.today), "rows": reads}
            chartread.append_history(self.dir / "chart_reads.csv", reads)
            return chartread.block(reads)
        except Exception:  # noqa: BLE001 - reporting must never break a run
            return None

    def filings_read(self):
        """REPORTING ONLY (added 2026-12-17; on 2026-12-16 Wyatt chose info only because no backtest shows filings
        improve the rules): new SEC filings (8-K, 10-Q, 10-K) of AAPL, GLD and the biggest companies in QQQ and XLI
        (filings.STOCK), as the block after the chart read. Fetched in finish(), after every order of the night was
        sent, so no rule can read it. Only on trading nights, only when main() turned it on. Returns (text, posted):
        posted() is called once Discord took the message (None if there is nothing to remember). Never raises."""
        if not (self.filings_on and self.filings_fn):
            return None, None
        try:
            got = self.filings_fn(self.now)
            return got if isinstance(got, tuple) else (got, None)
        except Exception:  # noqa: BLE001 - reporting must never break a run or its message
            return None, None

    def scorecard(self):
        """Track record of closed sleeve trades (reporting only; changes no trade). Added 2026-12-08 from
        TJR's video: prove it on paper before real money. Win rate and expectancy (the average trade) added
        2026-12-10 from the AI trading course's backtest numbers."""
        rets = []
        f = self.dir / "trades.csv"
        if f.exists():
            with f.open(newline="") as fh:
                for r in csv.DictReader(fh):
                    try:
                        rets.append(float(r["ret"]))
                    except (KeyError, TypeError, ValueError):
                        continue
        wins, losses = [r for r in rets if r > 0], [r for r in rets if r <= 0]
        parts = [f"{len(rets)}/{SCORECARD_MIN_TRADES} closed trades", f"{len(wins)} wins"
                 + (f" ({len(wins) / len(rets):.0%})" if rets else "")]
        if wins:
            parts.append(f"avg win {sum(wins) / len(wins):+.1%}")
        if losses:
            parts.append(f"avg loss {sum(losses) / len(losses):+.1%}")
        if rets:
            parts.append(f"expectancy {sum(rets) / len(rets):+.1%} a trade")
        parts.append(f"worst drop from peak {self.state.get('worst_drop', 0.0):.1%}")
        ready = len(rets) >= SCORECARD_MIN_TRADES and sum(rets) > 0
        return "Scorecard: " + ", ".join(parts) + (" -> READY to talk about real money." if ready else ".")

    # ---------- sending orders ----------
    def send(self, what, tag, fn):
        """Sends one order under the bot's own name for it ("rb-<night>-<tag>", Alpaca's client_order_id) and returns
        it, or None. If Alpaca refuses it or its answer is lost, the bot looks the name up: an order sent under it
        earlier tonight (a run started twice, or a lost answer) is kept instead of sending a second one. Otherwise
        it says so (ALERT) and the rest of the run goes on. Added 2026-12-11: before, one refused order stopped the
        whole run, and a run started again after a crash could send the same order twice."""
        cid, n = f"rb-{self.today}-{tag}", 2
        while cid in self.names:                    # the same order type twice in one run: keep the names apart
            cid, n = f"rb-{self.today}-{tag}-{n}", n + 1
        self.names.add(cid)
        try:
            return fn(cid)
        except Exception as e:  # noqa: BLE001 - Alpaca refused it, or the answer was lost
            try:
                o = self.b.order_by_cid(cid)
            except Exception:  # noqa: BLE001
                o = None
            if o and o.get("id") and o.get("status") not in DEAD:
                self.say(f"{what}: already sent under the same name earlier tonight; kept that order.")
                return o
            self.alert(f"{what}: Alpaca refused the order ({str(e)[:160]}).")
            return None

    # ---------- order bookkeeping ----------
    def pend(self, order, **info):
        if any(p["oid"] == order["id"] for p in self.state["pending"]):
            return                                   # already waiting for it (an order kept from earlier tonight)
        rec = {"oid": order["id"], "date": str(self.today), **info}
        px = self.bar_px("C", info.get("symbol"), self.today)
        if px:
            rec["decide_px"] = round(px, 4)          # the close the bot decided on (for the fill check)
        self.state["pending"].append(rec)
        self.save()                                  # saved at once: a crash later tonight can't lose the order

    def bar_px(self, field, sym, day):
        """One price from today's bars (field "O" or "C"), or None if it isn't there."""
        try:
            col = self.bars[field][sym].dropna()
            hit = col[col.index.date == (dt.date.fromisoformat(str(day)[:10]))]
            return float(hit.iloc[-1]) if len(hit) else None
        except Exception:                           # noqa: BLE001 - reporting only, never stops the bot
            return None

    def fill_check(self, p, qty, px, o):
        """Reporting only (added 2026-12-10): how far a fill landed from the opening price the backtest
        assumes (it allows 0.05% a trade), and from the close the bot decided on (the overnight gap).
        Positive cost = the fill was worse for us. Running totals live in state["fill_check"]."""
        try:
            if not qty or not px:
                return None
            sign = 1 if p["side"] == "buy" else -1
            fill_day = (o.get("filled_at") or "")[:10] or str(self.today)
            opn, close = self.bar_px("O", p["symbol"], fill_day), p.get("decide_px")
            fc = self.state.setdefault("fill_check", {"fills": 0, "vs_open_usd": 0.0, "vs_open_pct_sum": 0.0,
                                                      "vs_close_usd": 0.0, "vs_close_pct_sum": 0.0})
            parts = []
            if opn:
                pct = sign * (px / opn - 1)
                fc["vs_open_usd"] += sign * (px - opn) * qty
                fc["vs_open_pct_sum"] += pct
                fc["vs_open_fills"] = fc.get("vs_open_fills", 0) + 1
                parts.append(f"vs the open ${opn:.2f}: {pct:+.2%} ({'within' if pct <= BACKTEST_COST else 'OVER'} "
                             f"the {BACKTEST_COST:.2%} the backtest allows)")
            if close:
                pct = sign * (px / close - 1)
                fc["vs_close_usd"] += sign * (px - close) * qty
                fc["vs_close_pct_sum"] += pct
                fc["vs_close_fills"] = fc.get("vs_close_fills", 0) + 1
                parts.append(f"vs the close it decided on ${close:.2f}: {pct:+.2%} (overnight gap)")
            if not parts:
                return None
            fc["fills"] += 1
            return "Fill check: " + "; ".join(parts) + "."
        except Exception:                           # noqa: BLE001 - reporting only
            return None

    def fill_summary(self):
        fc = self.state.get("fill_check")
        if not fc or not fc.get("fills"):
            return None
        out = [f"Fill check so far: {fc['fills']} fills"]
        if fc.get("vs_open_fills"):
            out.append(f"vs the open avg {fc['vs_open_pct_sum'] / fc['vs_open_fills']:+.2%} "
                       f"(${fc['vs_open_usd']:+,.0f} total; backtest allows {BACKTEST_COST:.2%})")
        if fc.get("vs_close_fills"):
            out.append(f"overnight gaps avg {fc['vs_close_pct_sum'] / fc['vs_close_fills']:+.2%} "
                       f"(${fc['vs_close_usd']:+,.0f} total)")
        return ", ".join(out) + ". Positive = cost us money."

    def check_pending(self):
        keep = []
        for p in self.state["pending"]:
            o = self.b.order(p["oid"])
            st = o.get("status")
            qty = int(float(o.get("filled_qty") or 0))
            px = float(o.get("filled_avg_price") or 0)
            if st == "filled" or (st in ("canceled", "expired") and qty > 0):
                self.apply_fill(p, qty, px, o)
            elif st in ("canceled", "expired", "rejected"):
                self.alert(f"{p['side']} {p['symbol']} ({p['role']} {p.get('id', '')}) was {st}, nothing filled.")
            else:
                keep.append(p)
                if p["date"] != str(self.today):
                    self.alert(f"Order {p['side']} {p['symbol']} from {p['date']} still {st}.")
        self.state["pending"] = keep

    def apply_fill(self, p, qty, px, o):
        note = self.fill_check(p, qty, px, o)
        if note:
            self.say(note)
        core = self.state["core"]
        if p["role"] == "sell_all":
            self.apply_sell_all(p, qty, px)
            return
        if p["role"] == "core":
            if p["side"] == "buy":
                core["symbol"], core["qty"] = p["symbol"], core["qty"] + qty if core["symbol"] == p["symbol"] else qty
            else:
                core["qty"] -= qty
                if core["qty"] <= 0:
                    core["symbol"], core["qty"] = None, 0
        else:
            if p["side"] == "buy":
                legs = o.get("legs") or []
                self.state["sleeves"][p["id"]] = {"symbol": p["symbol"], "qty": qty, "entry_px": px,
                                                  "entry_date": o.get("filled_at", "")[:10] or str(self.today),
                                                  "stop_order": legs[0]["id"] if legs else None,
                                                  "stop_px": p.get("stop_px")}
                self.stop_to_fill(p["id"], self.state["sleeves"][p["id"]])
            else:
                rec = self.state["sleeves"].pop(p["id"], None)
                if rec:
                    self.log_trade(date=self.today, role="sleeve", id=p["id"], side="sell", symbol=p["symbol"], qty=qty,
                                   price=px, ret=f"{px / rec['entry_px'] - 1:.4f}", why=p.get("why", "rule exit"))
                    self.say(f"Sold {p['id']} at ${px:.2f} ({px / rec['entry_px'] - 1:+.1%}).")
                    return
        self.log_trade(date=self.today, role=p["role"], id=p.get("id", ""), side=p["side"], symbol=p["symbol"],
                       qty=qty, price=px, why=p.get("why", ""))
        self.say(f"Filled: {p['side']} {qty} {p['symbol']} at ${px:.2f} ({p['role']} {p.get('id', '')}).".replace(" )", ")"))

    def apply_sell_all(self, p, qty, px):
        """A SELL_ALL sale filled: the records it closed (core, sleeves) are cleared; each sleeve's trade is logged with
        its result, so the scorecard keeps counting."""
        sold = 0
        for sid, r in (p.get("sleeves") or {}).items():
            rec = self.state["sleeves"].pop(sid, None) or r
            q = min(int(rec["qty"]), qty - sold)
            sold += q
            self.log_trade(date=self.today, role="sleeve", id=sid, side="sell", symbol=p["symbol"], qty=q, price=px,
                           ret=f"{px / rec['entry_px'] - 1:.4f}", why="SELL_ALL")
        if p.get("core") and self.state["core"]["symbol"] == p["symbol"]:
            self.state["core"] = {"symbol": None, "qty": 0}
        if qty > sold:
            self.log_trade(date=self.today, role="core" if p.get("core") else "sell_all", side="sell",
                           symbol=p["symbol"], qty=qty - sold, price=px, why="SELL_ALL")
        self.say(f"Sold {qty} {p['symbol']} at ${px:.2f} (SELL_ALL).")

    # ---------- stops (each sleeve's 8% stop, held at Alpaca) ----------
    def stop_pct(self, sid):
        s = next((s for s in self.ap.get("sleeves", []) if s.get("id") == sid), None)
        return float((s or {}).get("params", {}).get("stop", DEFAULT_STOP))

    def check_stops(self):
        """Each held sleeve's stop at Alpaca, every night before anything else:
        - filled: the stop sold the shares; the trade is logged and the sleeve closed.
        - working: listed in tonight's message ("Stops held at Alpaca").
        - no longer working (cancelled, expired, rejected; e.g. Alpaca cancels open orders around a split or
          merger): kept in self.dead_stops; guard_stops() puts it back once the positions check out.
        Added 2026-12-11: before, only 'filled' was checked, so a stop Alpaca had cancelled left the sleeve
        without its 8% stop and nobody was told."""
        self.dead_stops, working = [], []
        for sid, rec in list(self.state["sleeves"].items()):
            if self.has_pending(id=sid, side="sell"):
                continue                             # its sell is waiting for the open: the stop was dropped for it
            oid = rec.get("stop_order")
            if not oid:
                self.dead_stops.append((sid, None))
                continue
            try:
                o = self.b.order(oid)
                for _ in range(3):                   # Alpaca replaced it (e.g. adjusted for a split): follow it
                    if o.get("status") != "replaced" or not o.get("replaced_by"):
                        break
                    rec["stop_order"] = o["replaced_by"]
                    o = self.b.order(rec["stop_order"])
            except Exception as e:  # noqa: BLE001
                self.alert(f"Sleeve {sid}: couldn't check its stop at Alpaca ({str(e)[:120]}).")
                continue
            st = o.get("status")
            if st == "filled":
                px = float(o["filled_avg_price"])
                if ((o.get("filled_at") or "")[:10] or str(self.today)) >= str(self.today):
                    self.stopped_today.add(sid)      # sold by its stop today: like the backtest, no new buy tonight
                self.state["sleeves"].pop(sid)
                self.log_trade(date=self.today, role="sleeve", id=sid, side="sell", symbol=rec["symbol"],
                               qty=rec["qty"], price=px, ret=f"{px / rec['entry_px'] - 1:.4f}", why="stop")
                self.say(f"Stop hit: {sid} sold at ${px:.2f} ({px / rec['entry_px'] - 1:+.1%}).")
            elif st in DEAD:
                self.dead_stops.append((sid, o))
            else:
                at = float(o.get("stop_price") or rec.get("stop_px") or 0)
                working.append(f"{sid} sells {rec['qty']} {rec['symbol']} at ${at:.2f}" if at else f"{sid} ({st})")
        self.stop_note = ("Stops held at Alpaca: " + "; ".join(working) + ".") if working else None

    def guard_stops(self):
        """Puts back each stop check_stops found not working (same stop price), so a sleeve is never held without its
        stop. If the price already closed at or below that stop, the shares are sold at the open instead, as the stop
        would have done. Runs only when the positions match the bot's records; also while paused (it only cuts risk)."""
        for sid, old in self.dead_stops:
            rec = self.state["sleeves"].get(sid)
            if not rec or self.has_pending(id=sid):
                continue
            if old and float(old.get("filled_qty") or 0) > 0:
                self.alert(f"Sleeve {sid}: its stop sold part of the shares, then stopped working. Check Alpaca.")
                continue
            why = f"was {old.get('status')} at Alpaca" if old else "was missing"
            px = self.stop_price(sid, rec, old)
            close = self.bar_px("C", rec["symbol"], self.today)
            if close is not None and close <= px:
                self.alert(f"Sleeve {sid}: its stop {why} and the close ${close:.2f} is at or below its stop price "
                           f"${px:.2f}, so it sells at the open, as the stop would have.")
                self.exit_sleeve(sid, rec, "stop (it had stopped working)")
            else:
                self.replace_stop(sid, rec, px, why)

    def stop_to_fill(self, sid, rec):
        """Added 2026-12-12 (quant review; no rule changed): the backtest puts a sleeve's stop 8% below the price paid
        (the open), but the buy order had to set it 8% below the evening close, before the price was known. Once the
        buy has filled, the stop is moved to 8% below the fill (a 1% gap up had left it about 8.9% below). If Alpaca
        refuses the new stop, the old one is put back (replace_stop alerts if that fails too)."""
        want = round(rec["entry_px"] * (1 - self.stop_pct(sid)), 2)
        have, oid = rec.get("stop_px"), rec.get("stop_order")
        if not oid or have is None or abs(want - float(have)) < STOP_MOVE_MIN * want:
            return
        st = self.cancel_wait(oid)
        if st == "filled":
            return                                   # the stop already sold the shares today; check_stops logs it
        if st not in DEAD:
            self.alert(f"Sleeve {sid}: couldn't move its stop to ${want:.2f}; it stays at ${float(have):.2f}.")
            return
        o = self.send(f"Sleeve {sid} stop", f"{sid}-stop",
                      lambda cid: self.b.stop_sell(rec["symbol"], rec["qty"], want, cid=cid))
        if o:
            rec["stop_order"], rec["stop_px"] = o["id"], want
            self.save()
            self.say(f"Sleeve {sid}: stop moved to ${want:.2f}, {self.stop_pct(sid):.0%} below the "
                     f"${rec['entry_px']:.2f} paid (as the backtest assumes).")
        else:
            self.replace_stop(sid, rec, float(have), "could not be moved to the fill price")

    def stop_price(self, sid, rec, old=None):
        return round(float(rec.get("stop_px") or (old or {}).get("stop_price") or 0)
                     or rec["entry_px"] * (1 - self.stop_pct(sid)), 2)

    def replace_stop(self, sid, rec, px, why):
        o = self.send(f"Sleeve {sid} stop", f"{sid}-stop",
                      lambda cid: self.b.stop_sell(rec["symbol"], rec["qty"], px, cid=cid))
        if o:
            rec["stop_order"], rec["stop_px"] = o["id"], px
            self.save()
            self.alert(f"Sleeve {sid}: its stop {why}, so the bot placed it again (sells {rec['qty']} {rec['symbol']} "
                       f"if the price falls to ${px:.2f}).")
            return True
        self.alert(f"Sleeve {sid}: holding {rec['qty']} {rec['symbol']} WITHOUT a stop. Set one in Alpaca or sell it.")
        return False

    def cancel_wait(self, oid):
        """Cancels an order (a stop, or an order still open from an earlier night), then waits up to CANCEL_WAIT seconds
        until Alpaca says it is gone: while a stop is open its shares are held for it, and a sell sent too soon is
        refused. Returns the order's last status ("canceled" etc., "filled", or None if unknown)."""
        st = None
        try:
            self.b.cancel(oid)
            for i in range(CANCEL_WAIT + 1):
                st = self.b.order(oid).get("status")
                if st in DEAD or st == "filled":
                    return st
                if i < CANCEL_WAIT:
                    self.sleep(1)
        except Exception as e:  # noqa: BLE001
            self.alert(f"Couldn't cancel order {str(oid)[:8]} at Alpaca: {str(e)[:120]}")
        return st

    def stop_working(self, oid):
        """True if this stop order is still open at Alpaca (unknown counts as open: never stack a second stop on it)."""
        try:
            return self.b.order(oid).get("status") not in DEAD + ("filled",)
        except Exception:  # noqa: BLE001
            return True

    def exit_sleeve(self, sid, rec, why):
        """Sells a sleeve at the next open: its stop first (waiting until Alpaca confirms it is gone), then the market
        sell. If Alpaca refuses the sell, the stop is put back, so the shares are never left without one; the exit is
        tried again on the next night its rule still says sell."""
        oid = rec.get("stop_order")
        if oid and self.cancel_wait(oid) == "filled":
            self.say(f"Sleeve {sid}: its stop already sold it; it is recorded on the next run.")
            return
        o = self.send(f"Sleeve {sid} sell", f"{sid}-sell", lambda cid: self.b.sell(rec["symbol"], rec["qty"], cid=cid))
        if o:
            self.pend(o, role="sleeve", id=sid, side="sell", symbol=rec["symbol"], qty=rec["qty"], why=why)
            self.say(f"Sleeve {sid}: SELL {rec['qty']} at the open ({why}).")
        elif oid and self.stop_working(oid):
            self.alert(f"Sleeve {sid}: the sell was refused, but its stop is still in place at Alpaca.")
        else:
            self.replace_stop(sid, rec, self.stop_price(sid, rec), "was cancelled for a sell Alpaca refused")

    def expected(self):
        exp = {}
        c = self.state["core"]
        if c["symbol"] and c["qty"]:
            exp[c["symbol"]] = exp.get(c["symbol"], 0) + c["qty"]
        for r in self.state["sleeves"].values():
            exp[r["symbol"]] = exp.get(r["symbol"], 0) + r["qty"]
        return exp

    def reconcile(self):
        have, exp = self.b.positions(), self.expected()
        bad = {s: (have.get(s, 0), exp.get(s, 0)) for s in set(have) | set(exp) if have.get(s, 0) != exp.get(s, 0)}
        if bad:
            self.alert("Positions don't match the bot's records (account has, bot expects): "
                       + ", ".join(f"{s} {a}/{b}" for s, (a, b) in sorted(bad.items()))
                       + ". Trading stopped until this is fixed. Nothing else may trade this account.")
            return False
        return True

    # ---------- strategy ----------
    def has_pending(self, **match):
        return any(all(p.get(k) == v for k, v in match.items()) for p in self.state["pending"])

    def do_core(self, core, C, equity, paused):
        if self.has_pending(role="core"):
            return
        eng, safe = core["engine"], core["safe"]
        on = bool(sg.core_in_engine(C[eng].dropna(), core.get("n", 200), core.get("kind", "sma")).iloc[-1])
        target = eng if on else safe
        why = f"{eng} {'above' if on else 'below'} its 200-day"
        c = C[target].dropna()
        px = float(c.iloc[-1])
        vc = sg.CORE_VOL
        mult = float(sg.core_scale(c, vc["n"], vc["median"]).iloc[-1]) if vc else 1.0
        size = f"core at {mult:.0%} of full size" if vc else "full size"
        want = math.floor(core.get("weight", 0.7) * mult * equity / px)
        cur = self.state["core"]
        if cur["symbol"] == target:
            diff = want - cur["qty"]
            band = vc["band"] * equity if vc else math.inf          # no control: never resize (the old behavior)
            if diff == 0 or abs(diff) * px < band:
                self.say(f"Core: holding {cur['qty']} {target} ({why}; {size}).")
                return
            if diff < 0:                                             # jumpier than usual: hold less (allowed even when paused)
                o = self.send(f"Core sell {target}", f"core-sell-{target}", lambda cid: self.b.sell(target, -diff, cid=cid))
                if o:
                    self.pend(o, role="core", side="sell", symbol=target, qty=-diff, why="core resize")
                    self.say(f"Core: SELL {-diff} {target} at the open ({target} jumpier than usual; {size}).")
            elif paused:
                self.say(f"Core: would buy {diff} more {target} ({size}), but the bot is paused.")
            else:
                o = self.send(f"Core buy {target}", f"core-buy-{target}", lambda cid: self.b.buy(target, diff, cid=cid))
                if o:
                    self.pend(o, role="core", side="buy", symbol=target, qty=diff, why="core resize")
                    self.say(f"Core: BUY {diff} more {target} at the open ({target} calmer again; {size}).")
            return
        if cur["symbol"] and cur["qty"]:
            old, n = cur["symbol"], cur["qty"]
            o = self.send(f"Core sell {old}", f"core-sell-{old}", lambda cid: self.b.sell(old, n, cid=cid))
            if not o:                                # holding both would mean borrowing: no buy without the sell
                self.say(f"Core: not buying {target} tonight, because selling {old} was refused.")
                return
            self.pend(o, role="core", side="sell", symbol=old, qty=n, why="core switch")
            self.say(f"Core: SELL {n} {old} at the open (switching to {target}).")
        if paused:
            self.say(f"Core: would buy {target}, but the bot is paused.")
            return
        if want > 0:
            o = self.send(f"Core buy {target}", f"core-buy-{target}", lambda cid: self.b.buy(target, want, cid=cid))
            if o:
                self.pend(o, role="core", side="buy", symbol=target, qty=want, why="core switch")
                self.say(f"Core: BUY {want} {target} at the open ({why}; {size}).")

    def do_sleeves(self, ap, sleeves, bars, equity, no_new):
        O, H, L, C = bars["O"], bars["H"], bars["L"], bars["C"]
        approved = {s["id"]: s for s in sleeves}
        spy = C["SPY"].dropna().pct_change().rolling(20).std()
        volatile = bool(spy.iloc[-1] > spy.rolling(252, min_periods=120).median().iloc[-1])
        for sid, rec in list(self.state["sleeves"].items()):          # exits first
            if self.has_pending(id=sid):
                continue
            s = approved.get(sid)
            why = None
            if not s:
                why = "retired (no longer approved)"
            else:
                c = C[s["ticker"]].dropna()
                p = s["params"]
                days = int((c.index >= str(rec["entry_date"])).sum())
                if bool(sg.exit_signal(s["kind"], c, p).iloc[-1]):
                    why = "rule exit"
                elif p.get("max_days") and days >= p["max_days"]:
                    why = f"{p['max_days']}-day time limit"
            if why:
                self.exit_sleeve(sid, rec, why)
        for s in sleeves:                                              # then entries
            sid = s["id"]
            if sid in self.state["sleeves"] or self.has_pending(id=sid):
                continue
            c = C[s["ticker"]].dropna()
            sig = sg.entry_signal(s["kind"], c, s["params"])
            if not bool(sig.iloc[-1]) and not (s["kind"] == "cross" and self.missed_cross(sid, s, c, sig)):
                continue
            if sid in self.stopped_today:
                self.say(f"Sleeve {sid}: buy signal skipped tonight: its stop sold it today, and the backtest waits a "
                         "day after a stop.")
                continue
            if no_new:
                self.say(f"Sleeve {sid}: buy signal skipped (paused or a bad day).")
                continue
            w = s.get("weight", 0.10) * (0.5 if ap.get("half_size_volatile") and volatile else 1)
            px = float(c.iloc[-1])
            qty = math.floor(w * equity / px)
            if qty <= 0:
                continue
            stop = px * (1 - s["params"].get("stop", DEFAULT_STOP))
            o = self.send(f"Sleeve {sid} buy", f"{sid}-buy",
                          lambda cid: self.b.buy(s["ticker"], qty, stop_price=stop, cid=cid))
            if o:
                self.pend(o, role="sleeve", id=sid, side="buy", symbol=s["ticker"], qty=qty, why="entry signal",
                          stop_px=round(stop, 2))
                self.say(f"Sleeve {sid}: BUY {qty} {s['ticker']} at the open, stop ${stop:.2f}.")
        self.state["last_entries_day"] = str(self.today)   # this close's buy signals were seen (missed_cross)

    def missed_cross(self, sid, s, c, sig):
        """Added 2026-12-12 (quant review; no rule changed): a crossover buy fires only on the crossover night, so a
        night GitHub never ran (and the watchdog couldn't restart) used to lose a trade the backtest takes. True if
        the fast average crossed above the slow one on a close the bot never looked at (after the last night it
        checked buy signals, at most CATCH_UP_DAYS trading days ago) and is still above it tonight."""
        last = self.state.get("last_entries_day")
        if not last:
            return False                             # first run with this fix: nothing is known to be missed
        unseen = [d for d in sig.index if last < str(d.date()) < str(self.today)][-CATCH_UP_DAYS:]
        hits = [d for d in unseen if bool(sig.loc[d])]
        if not hits or bool(sg.exit_signal(s["kind"], c, s["params"]).iloc[-1]):
            return False
        self.say(f"Sleeve {sid}: catching up the {hits[-1].date()} crossover (the bot didn't run that night; "
                 "the fast average is still above the slow one).")
        return True

    def sell_everything(self):
        """SELL_ALL: queues a sale of everything the ACCOUNT holds at the next open (the caller then pauses the bot).
        Orders still open from earlier nights are cancelled and every stop is dropped first (waiting until Alpaca
        confirms, or the sells would be refused). Since 2026-12-11 it sells what the account really holds, so it also
        works when the positions don't match the bot's records: before, that mismatch halted the bot before SELL_ALL
        was read, so the panic button did nothing."""
        for p in list(self.state["pending"]):
            self.cancel_wait(p["oid"])
            self.state["pending"].remove(p)
            self.alert(f"SELL_ALL: cancelled the open {p['side']} {p['symbol']} order from {p['date']}.")
        for rec in self.state["sleeves"].values():
            if rec.get("stop_order"):
                self.cancel_wait(rec["stop_order"])
        have = self.b.positions()
        core = self.state["core"]
        for sym in sorted(set(have) | set(self.expected())):
            qty = have.get(sym, 0)
            sleeves = {sid: {"qty": r["qty"], "entry_px": r["entry_px"]}
                       for sid, r in self.state["sleeves"].items() if r["symbol"] == sym}
            is_core = core["symbol"] == sym
            if qty <= 0:
                if qty < 0:
                    self.alert(f"SELL_ALL: the account is SHORT {-qty} {sym}; the bot never shorts. Close it in Alpaca.")
                for sid in sleeves:                   # the records say it holds shares the account doesn't have
                    self.state["sleeves"].pop(sid)
                if is_core:
                    self.state["core"] = {"symbol": None, "qty": 0}
                if sleeves or is_core:
                    self.alert(f"SELL_ALL: the account holds no {sym}, although the bot's records said so; records cleared.")
                continue
            o = self.send(f"SELL_ALL {sym}", f"sellall-{sym}", lambda cid: self.b.sell(sym, qty, cid=cid))
            if o:
                self.pend(o, role="sell_all", side="sell", symbol=sym, qty=qty, why="SELL_ALL", sleeves=sleeves,
                          core=is_core)
        self.alert("SELL_ALL: every position queued to sell at the open; bot paused.")


def chunks(msg, size=1900):
    """Splits a message into Discord-sized pieces at line breaks (a single line longer than `size` is cut)."""
    out, cur = [], ""
    for line in msg.split("\n"):
        while len(line) > size:
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:size])
            line = line[size:]
        if cur and len(cur) + 1 + len(line) > size:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return out


def discord(msg):
    """Posts to Discord in pieces of up to 1,900 characters (since 2026-12-10; before, longer messages were cut).
    Without a webhook, or if a piece fails, the whole message goes to state/outbox.md. Returns True if Discord took
    every piece, False if the message went to the outbox (since 2026-12-17: the SEC filings block is remembered as
    posted only after True)."""
    url = os.environ.get("DISCORD_WEBHOOK_URL")
    if url:
        ok = True
        for part in chunks(msg):
            try:
                r = requests.post(url, json={"content": part}, timeout=15)
                print(f"[discord] status {r.status_code}" + ("" if r.ok else f": {r.text[:200]}"))
                ok = ok and r.ok
            except requests.RequestException as e:
                print(f"[discord] failed: {type(e).__name__}")
                ok = False
        if ok:
            return True
    with (STATE_DIR / "outbox.md").open("a") as fh:
        fh.write(f"- {dt.datetime.utcnow():%Y-%m-%dT%H:%MZ} {msg}\n")
    return False


def stock_filings(now, state_path=None, sec=None):
    """The real SEC check for the nightly message (filings/; info only, added 2026-12-17). Returns (block, posted);
    finish() calls posted() once Discord took the message, which records the filings in state/filings_seen.json so
    each is posted once. Never raises (filings.prepare doesn't)."""
    try:
        import filings
        return filings.prepare(filings.STOCK, state_path or STATE_DIR / "filings_seen.json", now=now, sec=sec)
    except Exception:  # noqa: BLE001 - e.g. the filings folder missing: the night goes on without the block
        return None, None


def run_safely(bot):
    """Runs one night. Returns (status, exit code): 1 after a crash, which is saved, logged and alerted first; the
    workflow still commits the state, so orders already sent are never forgotten."""
    try:
        return bot.run(), 0
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        return bot.crashed(e), 1


def main():
    STATE_DIR.mkdir(exist_ok=True)
    try:
        from rules.broker import Alpaca
        broker = Alpaca()
    except RuntimeError as e:
        today = dt.datetime.now(ET).date()
        with (STATE_DIR / "runs.log").open("a") as fh:      # nightly heartbeat for the watchdog
            fh.write(f"{today} not set up: {e}\n")
        print(f"Rules bot not set up: {e}. Nothing to do.")
        return 0
    status, code = run_safely(Bot(broker, filings=stock_filings))
    print(status)
    return code


if __name__ == "__main__":
    sys.exit(main())
