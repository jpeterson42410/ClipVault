#!/usr/bin/env bash
set -euo pipefail

rm -f "${HOME}/.local/share/applications/clipvault.desktop"
rm -f "${HOME}/.local/share/icons/hicolor/scalable/apps/clipvault.svg"
update-desktop-database "${HOME}/.local/share/applications" 2>/dev/null || true
echo "Uninstalled ClipVault Linux desktop launcher."
