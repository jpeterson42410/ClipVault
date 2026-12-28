#!/usr/bin/env bash
set -euo pipefail

CONFIG_FILE="${HOME}/.clipvault/server_url"
URL="${CLIPVAULT_URL:-}"
if [ -z "$URL" ] && [ -f "$CONFIG_FILE" ]; then
    URL="$(cat "$CONFIG_FILE" | tr -d '[:space:]')"
fi
URL="${URL:-http://localhost:8095}"

for browser in chromium chromium-browser google-chrome brave-browser microsoft-edge vivaldi; do
    if command -v "$browser" >/dev/null 2>&1; then
        exec "$browser" --app="$URL" --window-size=540,740
    fi
done

if command -v firefox >/dev/null 2>&1; then
    exec firefox --new-window "$URL"
fi

exec xdg-open "$URL"
