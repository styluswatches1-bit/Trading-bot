# Backtest v12b - FOLLOW-UP to v12's lesson L2: check the core switch once a month, ON THE LIVE BOT (Dec 11, 2026)
# Runs on GitHub (Actions -> rules-backtest-v12b). Research only: never trades, never changes rules/.
# Offline test on fake prices: BT_SYNTHETIC=1 python research/backtest_v12b_monthly_switch.py
#
# Why: v12's L2 (QQQ checked against its 200-day only at each month's last close, the published challengers' habit)
# passed on the plain core. v12 said it needs a re-test with the live volatility control (v10, banded) before it
# could go in the bot. Fixed on 2026-12-11 BEFORE this test's result was seen:
#   LIVE     the live bot: daily switch, banded volatility control (v10's RB), approved sleeves.
#   MONTHLY  the same, except the QQQ/GLD switch is decided only at each month's last close (sizing as before).
#   Neighbors: switch checked every 15 and every 30 trading days.
#   MONTHLY HELPS only if: 2012-22 return per unit of drop >= 1.1x LIVE's, 2023-24 better than LIVE's, and both
#   neighbors beat LIVE on 2012-22 (v10/v11's bar). 2025-now was already seen: reported, not a clean test.
#   HELPS would make it a candidate for Wyatt to decide on; a change would restart the paper evidence.

import contextlib
import io
import os
import pathlib
import runpy
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYNTHETIC = bool(os.environ.get("BT_SYNTHETIC"))
OUT_MD = os.environ.get("BT_OUT", str(ROOT / "research" / "results" / "rules_v12b_results.md"))
HELP_TUNE = 1.10
lines = []


def out(s=""):
    lines.append(s)
    print(s, flush=True)


out("=" * 60 + "\nBacktest v12b: monthly core switch on the live bot" + (" (SYNTHETIC DATA)" if SYNTHETIC else "")
    + "\n" + "=" * 60)
print("running v10 (and v9 inside it) quietly...", flush=True)
with contextlib.redirect_stdout(io.StringIO()):
    T = runpy.run_path(str(ROOT / "research" / "backtest_v10_drawdown.py"), run_name="v10")
stats, win, run, vol_scale = T["stats"], T["win"], T["run"], T["vol_scale"]
TUNE, CHECK, LOCKED, BAND, idx = T["TUNE"], T["CHECK"], T["LOCKED"], T["BAND"], T["idx"]
ON = np.asarray(T["ON"], dtype=float)
INFO_ONLY = {"matches approved numbers"}               # frozen Dec 8 figures that newer prices move (see v12)
checks = {f"v10: {k}": bool(v) for k, v in T["checks"].items() if k not in INFO_ONLY}

mon = pd.Series(idx.month, index=idx)
is_me = (mon != mon.shift(-1)).to_numpy().copy()
is_me[-1] = False


def sampled(every):
    pts = is_me.copy() if every == "month" else np.zeros(len(idx), dtype=bool)
    if every != "month":
        pts[::every] = True
    return pd.Series(ON).where(pts).ffill().fillna(0.0).to_numpy()


def bot(on):
    n = []
    r = run(on, scale=vol_scale(on=on), band=BAND, count=n)
    return r, n[0] / (len(idx) / 252)


LIVE, live_tpy = bot(ON)
checks["live bot rebuilt exactly"] = float((LIVE - T["RB"]).abs().max()) < 1e-12
MONTHLY, m_tpy = bot(sampled("month"))
NB = [bot(sampled(15))[0], bot(sampled(30))[0]]
OK = all(checks.values())


def fmt(r, w):
    s = stats(win(r, w))
    return f"{s['cagr']:+.1%}/yr drop {s['mdd']:.1%} r/d {s['rdd']:.2f}"


out("self-checks: " + str({k: ("PASS" if v else "FAIL") for k, v in checks.items()}))
out(f"  LIVE     2012-22 {fmt(LIVE, TUNE)} | 2023-24 {fmt(LIVE, CHECK)} | 2025-now* {fmt(LIVE, LOCKED)} | {live_tpy:.1f} core trades/yr")
out(f"  MONTHLY  2012-22 {fmt(MONTHLY, TUNE)} | 2023-24 {fmt(MONTHLY, CHECK)} | 2025-now* {fmt(MONTHLY, LOCKED)} | {m_tpy:.1f} core trades/yr")
bt, bc = stats(win(LIVE, TUNE))["rdd"], stats(win(LIVE, CHECK))["rdd"]
t, c = stats(win(MONTHLY, TUNE))["rdd"], stats(win(MONTHLY, CHECK))["rdd"]
nb = [stats(win(x, TUNE))["rdd"] for x in NB]
oks = [t >= HELP_TUNE * bt, c > bc, all(x > bt for x in nb)]
out(f"  2012-22 r/d {t:.2f} vs {bt:.2f} x{HELP_TUNE} {'PASS' if oks[0] else 'FAIL'} | 2023-24 {c:.2f} vs {bc:.2f} "
    f"{'PASS' if oks[1] else 'FAIL'} | every 15/30 days {nb[0]:.2f}/{nb[1]:.2f} {'PASS' if oks[2] else 'FAIL'}")
out("  * 2025-now was already seen in v9/v10: shown for interest, not a clean test")
if not OK:
    out("VERDICT: NOT TRUSTED - a self-check failed.")
elif all(oks):
    out("VERDICT: MONTHLY HELPS on the live bot. A candidate for Wyatt to decide on; switching restarts the paper evidence.")
else:
    out("VERDICT: does not help on the live bot. Keep the daily switch.")

os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
with open(OUT_MD, "w") as f:
    f.write(f"# v12b monthly core switch on the live bot, run {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
            f"Research only. rules/ is NOT changed by this run. "
            f"{'SYNTHETIC TEST DATA' if SYNTHETIC else f'Real data to {idx[-1].date()}.'}\n\n```\n" + "\n".join(lines) + "\n```\n")
