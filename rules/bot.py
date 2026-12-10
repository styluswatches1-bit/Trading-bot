"""The rules bot: plain Python, no AI in the loop. Runs once each trading evening after the close.

It reads rules/approved.json (written from a PASSING Colab backtest v9 run), works out tonight's
signals with rules/signals.py (the same code the backtest uses), and queues market orders that fill
at the next open. It must be the ONLY thing trading its Alpaca paper account.

Safety (can only make the bot do LESS, never change a rule):
  - rules/PAUSE exists     -> no new sleeve buys and no core switch-ins; exits and stops keep working.
  - rules/SELL_ALL exists  -> sell everything, then pause.
  - account down >5% today -> the bot creates rules/PAUSE itself and alerts you.
  - account down >3% today -> no new sleeve buys tonight (clears itself tomorrow).
  - equity under 90% of the start -> PAUSE (Wyatt's 10% max drawdown).
  - positions it didn't place / that don't match its records -> it stops trading and alerts you.
  - no borrowing: core 70% + at most 3 sleeves x 10% = 100% of equity, never more.
Run:  python -m rules.bot   (needs ALPACA_API_KEY / ALPACA_SECRET_KEY)
"""
import csv
import datetime as dt
import json
import math
import os
import pathlib
import sys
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


def load_json(path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


class Bot:
    def __init__(self, broker, state_dir=STATE_DIR, approved_path=APPROVED, pause_path=PAUSE,
                 sell_all_path=SELL_ALL, today=None, notify=None):
        self.b = broker
        self.dir = pathlib.Path(state_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.dir / "state.json"
        self.approved_path, self.pause_path, self.sell_all_path = map(pathlib.Path, (approved_path, pause_path, sell_all_path))
        self.today = today or dt.datetime.now(ET).date()
        self.notify_fn = notify or discord
        self.msgs, self.alerts = [], []
        self.state = load_json(self.state_path, {})
        self.state.setdefault("core", {"symbol": None, "qty": 0})
        self.state.setdefault("sleeves", {})
        self.state.setdefault("pending", [])
        self.bars = None     # today's daily bars, set in run(); used by the fill check
        self.chart_text = None   # tonight's chart read (info only), sent at the end of the Discord message

    # ---------- helpers ----------
    def say(self, m):
        self.msgs.append(m)

    def alert(self, m):
        self.alerts.append(m)

    def save(self):
        self.state_path.write_text(json.dumps(self.state, indent=1, default=str))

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
            self.notify_fn(body)
        return status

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
        clock = self.b.clock()
        if clock.get("is_open"):
            return self.finish("skipped: market open (this bot runs after the close)")
        core, sleeves = ap["core"], ap.get("sleeves", [])
        syms = sorted({core["engine"], core["safe"], "SPY"} | {s["ticker"] for s in sleeves}
                      | {r["symbol"] for r in self.state["sleeves"].values()}
                      | ({self.state["core"]["symbol"]} if self.state["core"]["symbol"] else set()))
        bars = self.b.daily_bars(syms)
        self.bars = bars
        C = bars["C"]
        if C.empty or C.index[-1].date() != self.today:
            return self.finish("skipped: no completed bar for today (holiday or data not ready)")
        self.chart_text = self.chart_read(bars, [core["engine"], core["safe"]] + [s["ticker"] for s in sleeves] + ["SPY"])

        self.check_pending()
        self.check_stops()
        acct = self.b.account()
        equity, last = float(acct["equity"]), float(acct.get("last_equity") or acct["equity"])
        self.state.setdefault("start_equity", equity)
        self.state["peak"] = max(self.state.get("peak", equity), equity)
        day = equity / last - 1 if last else 0.0
        self.state["worst_drop"] = min(self.state.get("worst_drop", 0.0), equity / self.state["peak"] - 1)
        self.say(f"Equity ${equity:,.0f} ({day:+.2%} today, {equity / self.state['start_equity'] - 1:+.2%} since start).")
        yard = self.spy_yardstick(C, equity)
        if yard:
            self.say(yard)
        for m in self.checkpoints(equity):
            self.say(m)

        if not self.reconcile():
            return self.finish("HALTED: positions don't match the bot's records")
        if day <= BAD_DAY_PAUSE and not self.pause_path.exists():
            self.pause_path.write_text(f"auto-paused {self.today}: account fell {day:.1%} in one day\n")
            self.alert(f"Account fell {day:.1%} today -> bot PAUSED (delete rules/PAUSE to resume).")
        if equity < FLOOR * self.state["start_equity"] and not self.pause_path.exists():
            self.pause_path.write_text(f"auto-paused {self.today}: equity under {FLOOR:.0%} of start\n")
            self.alert("Equity is 10%+ below the start -> bot PAUSED (Wyatt's max drawdown).")

        if self.sell_all_path.exists():
            self.sell_everything()
            self.sell_all_path.unlink()
            self.pause_path.write_text(f"paused {self.today} after SELL_ALL\n")
            return self.finish("SELL_ALL: selling everything, now paused")

        paused = self.pause_path.exists()
        if paused:
            self.say("PAUSED: no new sleeve buys or core switch-ins; exits and stops still work.")
        self.do_core(core, C, equity, paused)
        self.do_sleeves(ap, sleeves, bars, equity, paused or day <= BAD_DAY_SKIP)
        self.say(self.scorecard())
        fs = self.fill_summary()
        if fs:
            self.say(fs)
        return self.finish("ok" if not self.alerts else "warning")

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
            for name, days in CHECKPOINTS:
                due = dt.date.fromisoformat(start_date) + dt.timedelta(days=days)
                if name in done or self.today < due:
                    continue
                met = bot_worst > spy_worst
                done[name] = {"date": str(self.today), "bot_return": round(bot_ret, 4), "spy_return": round(spy_ret, 4),
                              "bot_worst_drop": round(bot_worst, 4), "spy_worst_drop": round(spy_worst, 4), "goal_met": met}
                out.append(f"{name.upper()} CHECK: bot {bot_ret:+.1%} vs SPY {spy_ret:+.1%}; worst drop bot {bot_worst:.1%} "
                           f"vs SPY {spy_worst:.1%} -> goal (smaller drops than SPY) {'MET' if met else 'NOT met'}.")
        except Exception:  # noqa: BLE001 - reporting must never break a run
            return []
        return out

    def chart_read(self, bars, symbols):
        """REPORTING ONLY (added 2026-12-10; Wyatt: "add everything you see fit"): the AI trading course's chart read
        (chartread/: swing trend daily and weekly, support/resistance zones, MACD 3/10/16, 50-day average) for each
        asset the bot trades, plus SPY. Saved in state["chart_read"] for the Flow screen and in chart_reads.csv;
        returned as the text block that ends tonight's Discord message. No rule reads it. Never raises."""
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

    # ---------- order bookkeeping ----------
    def pend(self, order, **info):
        rec = {"oid": order["id"], "date": str(self.today), **info}
        px = self.bar_px("C", info.get("symbol"), self.today)
        if px:
            rec["decide_px"] = round(px, 4)          # the close the bot decided on (for the fill check)
        self.state["pending"].append(rec)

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
                                                  "stop_order": legs[0]["id"] if legs else None}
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

    def check_stops(self):
        for sid, rec in list(self.state["sleeves"].items()):
            if not rec.get("stop_order"):
                continue
            o = self.b.order(rec["stop_order"])
            if o.get("status") == "filled":
                px = float(o["filled_avg_price"])
                self.state["sleeves"].pop(sid)
                self.log_trade(date=self.today, role="sleeve", id=sid, side="sell", symbol=rec["symbol"],
                               qty=rec["qty"], price=px, ret=f"{px / rec['entry_px'] - 1:.4f}", why="stop")
                self.say(f"Stop hit: {sid} sold at ${px:.2f} ({px / rec['entry_px'] - 1:+.1%}).")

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
                self.pend(self.b.sell(target, -diff), role="core", side="sell", symbol=target, qty=-diff, why="core resize")
                self.say(f"Core: SELL {-diff} {target} at the open ({target} jumpier than usual; {size}).")
            elif paused:
                self.say(f"Core: would buy {diff} more {target} ({size}), but the bot is paused.")
            else:
                self.pend(self.b.buy(target, diff), role="core", side="buy", symbol=target, qty=diff, why="core resize")
                self.say(f"Core: BUY {diff} more {target} at the open ({target} calmer again; {size}).")
            return
        if cur["symbol"] and cur["qty"]:
            self.pend(self.b.sell(cur["symbol"], cur["qty"]), role="core", side="sell", symbol=cur["symbol"], qty=cur["qty"], why="core switch")
            self.say(f"Core: SELL {cur['qty']} {cur['symbol']} at the open (switching to {target}).")
        if paused:
            self.say(f"Core: would buy {target}, but the bot is paused.")
            return
        if want > 0:
            self.pend(self.b.buy(target, want), role="core", side="buy", symbol=target, qty=want, why="core switch")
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
                if rec.get("stop_order"):
                    self.b.cancel(rec["stop_order"])
                self.pend(self.b.sell(rec["symbol"], rec["qty"]), role="sleeve", id=sid, side="sell",
                          symbol=rec["symbol"], qty=rec["qty"], why=why)
                self.say(f"Sleeve {sid}: SELL {rec['qty']} at the open ({why}).")
        for s in sleeves:                                              # then entries
            sid = s["id"]
            if sid in self.state["sleeves"] or self.has_pending(id=sid):
                continue
            c = C[s["ticker"]].dropna()
            if not bool(sg.entry_signal(s["kind"], c, s["params"]).iloc[-1]):
                continue
            if no_new:
                self.say(f"Sleeve {sid}: buy signal skipped (paused or a bad day).")
                continue
            w = s.get("weight", 0.10) * (0.5 if ap.get("half_size_volatile") and volatile else 1)
            px = float(c.iloc[-1])
            qty = math.floor(w * equity / px)
            if qty <= 0:
                continue
            stop = px * (1 - s["params"].get("stop", 0.08))
            self.pend(self.b.buy(s["ticker"], qty, stop_price=stop), role="sleeve", id=sid, side="buy",
                      symbol=s["ticker"], qty=qty, why="entry signal")
            self.say(f"Sleeve {sid}: BUY {qty} {s['ticker']} at the open, stop ${stop:.2f}.")

    def sell_everything(self):
        for sid, rec in list(self.state["sleeves"].items()):
            if rec.get("stop_order"):
                self.b.cancel(rec["stop_order"])
            self.pend(self.b.sell(rec["symbol"], rec["qty"]), role="sleeve", id=sid, side="sell",
                      symbol=rec["symbol"], qty=rec["qty"], why="SELL_ALL")
        c = self.state["core"]
        if c["symbol"] and c["qty"]:
            self.pend(self.b.sell(c["symbol"], c["qty"]), role="core", side="sell", symbol=c["symbol"], qty=c["qty"], why="SELL_ALL")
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
    Without a webhook, or if a piece fails, the whole message goes to state/outbox.md."""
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
            return
    with (STATE_DIR / "outbox.md").open("a") as fh:
        fh.write(f"- {dt.datetime.utcnow():%Y-%m-%dT%H:%MZ} {msg}\n")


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
    status = Bot(broker).run()
    print(status)
    return 0


if __name__ == "__main__":
    sys.exit(main())
