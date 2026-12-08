# Crypto backtest c4 - the 20-day breakout rule (BRK) on years c3 never looked at: 2018-2019 and 2020-2021.
# Runs on GitHub Actions (.github/workflows/crypto-backtest-c4.yml); also works in one Colab cell next to the c3 file.
# Results: research/results/crypto_c4_results.md and the crypto bot's Discord channel.
#
# WHY: in c3 (2022-now, 62 coins) BRK was the only rule that made money (+16% vs holding -70%), but it was one of
# four rules shown for reference, so picking it after seeing that could be luck. The honest check is on prices it
# has never been judged on. c3 could not use 2018-2021 (it needed 200 days of history), so those years are unseen.
# RULE (unchanged from c2/c3): buy when the daily close beats the highest close of the 20 days before, sell when it
#   falls below the lowest close of the 10 days before; decide at the close, trade at the next close; 0.3% cost.
# COINS: the same Yahoo coins as c3. A coin joins a period if it has 30+ days of prices before the period starts.
# PASS (fixed in advance, stricter than c3: two separate periods), in BOTH 2018-2019 AND 2020-2021: the BRK
#   portfolio made money after costs, its worst drop was smaller than holding, and the coin flip p < 0.05
#   (average growth per coin, 1,000 flips). Paper only: a pass means "worth a paper test".

import os, sys, time, importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c3", os.path.join(HERE, "backtest_c3_trend_many_coins.py"))
c3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c3)                     # the c3 file only defines things; its run is behind __main__

c3.MIN_HISTORY = 30
c3.OUT_MD = os.environ.get("BT_OUT", "research/results/crypto_c4_results.md")
PERIODS = {"2018-2019": ("2018-01-01", "2019-12-31"), "2020-2021": ("2020-01-01", "2021-12-31")}


def main():
    lines = []
    def out(s=""):
        lines.append(s); print(s, flush=True)
    rng = np.random.default_rng(c3.SEED + 4)
    px = c3.load()
    pos = c3.positions(px)
    out(f"# Crypto backtest c4: the 20-day breakout rule on unseen years{' [SYNTHETIC TEST DATA]' if c3.SYNTHETIC else ''}")
    out(f"{px.shape[1]} coins from Yahoo, daily closes {px.index[0].date()} to {px.index[-1].date()}. "
        f"Cost {c3.COST * 100:.1f}% per buy/sell, {c3.N_FLIPS} coin flips.")
    out("PASS (fixed in advance), in 2018-2019 AND 2020-2021: made money, smaller worst drop than holding, coin flip p < 0.05.")
    ok_all = True
    for lab, (s, e) in PERIODS.items():
        v = c3.evaluate(px, pos, "BRK", s, e, rng)
        if not v:
            out(f"- {lab}: too few coins"); ok_all = False; continue
        ok = v["ret"] > 0 and v["dd"] > v["hold_dd"] and v["p"] < 0.05
        ok_all &= ok
        out(f"- {lab} ({v['coins']} coins): BRK {v['ret'] * 100:+.0f}% (worst drop {v['dd'] * 100:.0f}%) vs holding "
            f"{v['hold'] * 100:+.0f}% (drop {v['hold_dd'] * 100:.0f}%); beat holding on {v['beat'] * 100:.0f}% of coins; "
            f"in the market {v['in_mkt'] * 100:.0f}% of days, {v['trades']} trades; growth per coin {v['g'] * 100:+.0f}%/yr "
            f"vs holding {v['hg'] * 100:+.0f}%/yr, coin flip median {v['flip_med'] * 100:+.0f}%/yr (p={v['p']:.3f}) -> "
            f"{'ok' if ok else 'FAIL'}")
    out("")
    out(f"**RESULT: BRK {'PASSED both unseen periods' if ok_all else 'did not pass'}.**")
    return lines


if __name__ == "__main__":
    try:
        lines = main()
    except Exception:
        import traceback
        err = traceback.format_exc()
        print(err)
        lines = ["# Crypto backtest c4", "Stopped with an error:", "```", err[-3000:], "```"]
    os.makedirs(os.path.dirname(c3.OUT_MD) or ".", exist_ok=True)
    with open(c3.OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    if c3.WEBHOOK and not c3.SYNTHETIC:
        import requests
        text = "\n".join(lines) + "\nFull results: research/results/crypto_c4_results.md"
        for k in range(0, len(text), 1900):
            try:
                requests.post(c3.WEBHOOK, json={"content": text[k:k + 1900]}, timeout=20)
                time.sleep(1)
            except requests.RequestException:
                pass
