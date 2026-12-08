---
description: Show account, positions, and open orders (smoke test)
---
Read CLAUDE.md. Load keys (`set -a; [ -f .env ] && . ./.env; set +a`). Run `scripts/alpaca.sh account`,
`scripts/alpaca.sh positions`, `scripts/alpaca.sh orders open`. Summarize equity, cash, buying power,
daytrade_count, each position's P&L and stop. Do not trade.
