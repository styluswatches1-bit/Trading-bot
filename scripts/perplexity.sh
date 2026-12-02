#!/usr/bin/env bash
# Market research via Perplexity. OPTIONAL: exits with code 3 if no key,
# so the agent falls back to its own web search and notes that in the log.
set -uo pipefail
q="${1:?usage: scripts/perplexity.sh \"question\"}"
if [[ -z "${PERPLEXITY_API_KEY:-}" ]]; then
  echo "NO_PERPLEXITY_KEY: use web search instead" >&2
  exit 3
fi
body=$(python3 -c 'import json,sys; print(json.dumps({"model": sys.argv[2], "messages":[{"role":"user","content":sys.argv[1]}]}))' "$q" "${PERPLEXITY_MODEL:-sonar}")
curl -sS https://api.perplexity.ai/chat/completions \
  -H "Authorization: Bearer $PERPLEXITY_API_KEY" -H "Content-Type: application/json" -d "$body" \
  | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["choices"][0]["message"]["content"])'
