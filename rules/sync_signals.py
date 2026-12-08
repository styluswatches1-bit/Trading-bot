"""Copies the SIGNALS block from rules/signals.py into the Colab backtest so both trade the same rules.
Run after any change to rules/signals.py:  python -m rules.sync_signals"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "rules" / "signals.py"
DST = ROOT / "research" / "backtest_v9_rules_first.py"
PAT = re.compile(r"# === SIGNALS START ===\n.*?# === SIGNALS END ===", re.S)


def block(text):
    return PAT.search(text).group(0)


if __name__ == "__main__":
    src, dst = SRC.read_text(), DST.read_text()
    DST.write_text(PAT.sub(lambda m: block(src), dst, count=1))
    print("synced", DST.relative_to(ROOT))
