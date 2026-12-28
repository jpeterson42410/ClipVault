#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${HOME}/.local/share/plasma/plasmoids/org.clipvault.plasmoid"

mkdir -p "$(dirname "${TARGET_DIR}")"
if [ -L "${TARGET_DIR}" ] || [ -d "${TARGET_DIR}" ]; then
    rm -rf "${TARGET_DIR}"
fi

ln -s "${SCRIPT_DIR}/plasmoid" "${TARGET_DIR}"
echo "Installed ClipVault Plasma 6 widget -> ${TARGET_DIR}"
echo "Add 'ClipVault' to your KDE panel or desktop, then click the gear icon to set your Server URL."
