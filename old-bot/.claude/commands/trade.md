---
description: Manually propose a trade, checked against the buy gate
argument-hint: SYMBOL [notes]
---
Read CLAUDE.md and memory/TRADING-STRATEGY.md. For $ARGUMENTS: get the quote and 60 daily bars, run the
entry checklist and every BUY GATE check, and show PASS/FAIL. Ask the **skeptic** agent for its objections.
Propose qty, stop (at most 7% below entry, never within 3% of the price), target and dollar risk (at most 2% of equity).
Only after the user replies "yes", start the **trader** agent with the exact instruction (qty, stop,
target, dollar risk); never place the order yourself. The order still has to pass `scripts/pretrade.py`.
Log it in memory/TRADE-LOG.md either way, with reasoning, Skeptic objections, size, stop and dollar risk.
