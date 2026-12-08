#!/usr/bin/env bash
# Wrapper around the Alpaca REST API. The agent uses ONLY this script to touch the broker.
# Locked to PAPER trading unless ALLOW_LIVE=true is set on purpose.
set -euo pipefail

: "${ALPACA_API_KEY:?ALPACA_API_KEY is not set}"
: "${ALPACA_SECRET_KEY:?ALPACA_SECRET_KEY is not set}"

PAPER_URL="https://paper-api.alpaca.markets"
ENDPOINT="${ALPACA_ENDPOINT:-$PAPER_URL}"
DATA="${ALPACA_DATA_ENDPOINT:-https://data.alpaca.markets}"

if [[ "$ENDPOINT" != "$PAPER_URL" && "${ALLOW_LIVE:-false}" != "true" ]]; then
  echo "REFUSING: endpoint is not paper trading. Set ALLOW_LIVE=true only when you truly mean to use real money." >&2
  exit 2
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
hdr=(-H "APCA-API-KEY-ID: $ALPACA_API_KEY" -H "APCA-API-SECRET-KEY: $ALPACA_SECRET_KEY" -H "Content-Type: application/json")
get()  { curl -sS "${hdr[@]}" "$1"; echo; }
post() { curl -sS -X POST "${hdr[@]}" -d "$2" "$1"; echo; }
del()  { curl -sS -X DELETE "${hdr[@]}" "$1"; echo; }

cmd="${1:-help}"; shift || true
case "$cmd" in
  account)    get "$ENDPOINT/v2/account" ;;
  clock)      get "$ENDPOINT/v2/clock" ;;
  positions)  get "$ENDPOINT/v2/positions" ;;
  position)   get "$ENDPOINT/v2/positions/${1:?symbol}" ;;
  quote)      get "$DATA/v2/stocks/${1:?symbol}/quotes/latest" ;;
  bars)       n="${2:-60}"; start=$(date -u -d "-$(( n * 3 / 2 + 10 )) days" +%Y-%m-%d)
              get "$DATA/v2/stocks/${1:?symbol}/bars?timeframe=1Day&start=$start&limit=1000&feed=${ALPACA_FEED:-iex}&adjustment=split" \
                | python3 -c 'import json,sys; d=json.load(sys.stdin); d["bars"]=(d.get("bars") or [])[-'"$n"':]; print(json.dumps(d))' ;;
  asset)      get "$ENDPOINT/v2/assets/${1:?symbol}" ;;
  liquidity)  # last ~20 daily bars from the consolidated (SIP) feed, ending 16 min ago (free-plan delay)
              start=$(date -u -d "-45 days" +%Y-%m-%d); end=$(date -u -d "-16 min" +%Y-%m-%dT%H:%M:%SZ)
              get "$DATA/v2/stocks/${1:?symbol}/bars?timeframe=1Day&start=$start&end=$end&limit=1000&feed=sip&adjustment=split" ;;
  orders)     get "$ENDPOINT/v2/orders?status=${1:-open}" ;;
  order)      # Every order goes through the pre-trade check script first. If it fails, nothing is sent.
              body="${1:?json body}"; shift
              if ! python3 "$HERE/pretrade.py" "$body" "$@"; then
                echo "ORDER NOT SENT: pre-trade check BLOCKED it (see checks above)." >&2; exit 3
              fi
              post "$ENDPOINT/v2/orders" "$body" ;;
  cancel)     del "$ENDPOINT/v2/orders/${1:?order id}" ;;
  cancel-all) del "$ENDPOINT/v2/orders" ;;
  close)      del "$ENDPOINT/v2/positions/${1:?symbol}" ;;
  close-all)  del "$ENDPOINT/v2/positions" ;;
  activities) # order fills, oldest first; pass the last id as a page token for the next 100
              get "$ENDPOINT/v2/account/activities/FILL?direction=asc&page_size=100${1:+&page_token=$1}" ;;
  history)    get "$ENDPOINT/v2/account/portfolio/history?period=${1:-1M}&timeframe=1D" ;;
  movers)     # today's top % gainers and losers (Alpaca screener; read-only market data)
              get "$DATA/v1beta1/screener/stocks/movers?top=${1:-50}" ;;
  most-active) # today's most-traded stocks by volume (Alpaca screener; read-only market data)
              get "$DATA/v1beta1/screener/stocks/most-actives?by=volume&top=${1:-50}" ;;
  *) cat <<EOF
Usage: scripts/alpaca.sh <command>
  account | clock | positions | position SYM | quote SYM | bars SYM [N] | asset SYM | liquidity SYM
  orders [open|closed|all] | cancel ID | cancel-all | close SYM | close-all
  order '<json>' [--stop PRICE [--adv-cited]]   (buys need --stop)
  activities [PAGE_TOKEN] | history [1W|1M|3M|1A]
  movers [N] | most-active [N]   (idea scanners: read-only, never trade from these alone)
Every 'order' runs scripts/pretrade.py first; if any check fails the order is NOT sent.
Note: numbers in order JSON must be strings, e.g. "qty":"5", "trail_percent":"10".
EOF
  ;;
esac
