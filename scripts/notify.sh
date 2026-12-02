#!/usr/bin/env bash
# Sends a short notification. OPTIONAL services, tried in order:
#   1. ClickUp chat (CLICKUP_API_KEY, CLICKUP_WORKSPACE_ID, CLICKUP_CHANNEL_ID) - what the video uses
#   2. Discord webhook (DISCORD_WEBHOOK_URL) - easiest to set up on a phone
# If neither is set, the message is appended to memory/NOTIFICATIONS.md instead of failing.
set -uo pipefail
msg="${1:?usage: scripts/notify.sh \"message\"}"
dir="$(cd "$(dirname "$0")/.." && pwd)"

if [[ -n "${CLICKUP_API_KEY:-}" && -n "${CLICKUP_WORKSPACE_ID:-}" && -n "${CLICKUP_CHANNEL_ID:-}" ]]; then
  body=$(python3 -c 'import json,sys; print(json.dumps({"content": sys.argv[1]}))' "$msg")
  curl -sS -X POST "https://api.clickup.com/api/v3/workspaces/$CLICKUP_WORKSPACE_ID/chat/channels/$CLICKUP_CHANNEL_ID/messages" \
    -H "Authorization: $CLICKUP_API_KEY" -H "Content-Type: application/json" -d "$body" && echo && exit 0
fi
if [[ -n "${DISCORD_WEBHOOK_URL:-}" ]]; then
  body=$(python3 -c 'import json,sys; print(json.dumps({"content": sys.argv[1][:1900]}))' "$msg")
  curl -sS -X POST "$DISCORD_WEBHOOK_URL" -H "Content-Type: application/json" -d "$body" && echo "sent" && exit 0
fi
echo "- $(date -u +%Y-%m-%dT%H:%MZ) $msg" >> "$dir/memory/NOTIFICATIONS.md"
echo "No notification service set; saved to memory/NOTIFICATIONS.md"
