#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
APP_DIR="${HOME}/.local/share/applications"
ICON_DIR="${HOME}/.local/share/icons/hicolor/scalable/apps"
CONFIG_DIR="${HOME}/.clipvault"

chmod +x "${SCRIPT_DIR}/clipvault-desktop.sh"
mkdir -p "$APP_DIR" "$ICON_DIR" "$CONFIG_DIR"

cp "${ROOT_DIR}/plasmoid/contents/images/clipvault.svg" "${ICON_DIR}/clipvault.svg"

DEFAULT_URL="${CLIPVAULT_URL:-http://localhost:8095}"
if [ -t 0 ]; then
    read -r -p "ClipVault Server URL [${DEFAULT_URL}]: " INPUT_URL || true
    URL="${INPUT_URL:-$DEFAULT_URL}"
else
    URL="$DEFAULT_URL"
fi
echo "$URL" > "${CONFIG_DIR}/server_url"

cat <<EOF > "${APP_DIR}/clipvault.desktop"
[Desktop Entry]
Type=Application
Name=ClipVault
Comment=Self-hosted LAN Clipboard & Instant File Drop Inbox
Exec=${SCRIPT_DIR}/clipvault-desktop.sh
Icon=clipvault
Terminal=false
Categories=Utility;Network;
EOF

update-desktop-database "$APP_DIR" 2>/dev/null || true

echo ""
echo "Installed ClipVault for Linux (GNOME / XFCE / Cinnamon / COSMIC / Hyprland / Sway)!"
echo "  Server URL:    ${URL} (edit ~/.clipvault/server_url anytime)"
echo "  App launcher:  ${APP_DIR}/clipvault.desktop"
echo ""
echo "Launch 'ClipVault' from your application menu or pin it to your dock."
