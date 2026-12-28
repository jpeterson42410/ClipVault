#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

python3 -m pip install --upgrade pip
pip install -r macos/requirements-macos.txt

python3 macos/make_icns.py
iconutil -c icns macos/ClipVault.iconset -o macos/ClipVault.icns

pyinstaller \
  --noconfirm \
  --clean \
  --onedir \
  --windowed \
  --name "ClipVault" \
  --icon "macos/ClipVault.icns" \
  --osx-bundle-identifier "org.clipvault.desktop" \
  desktop/clipvault_desktop.py

rm -rf dist/dmg-staging dist/ClipVault-macOS.dmg
mkdir -p dist/dmg-staging
cp -R dist/ClipVault.app dist/dmg-staging/
ln -s /Applications dist/dmg-staging/Applications

hdiutil create \
  -volname "ClipVault" \
  -srcfolder dist/dmg-staging \
  -ov \
  -format UDZO \
  dist/ClipVault-macOS.dmg

echo "Built dist/ClipVault-macOS.dmg"
