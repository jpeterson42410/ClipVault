# ClipVault

Self-hosted LAN Clipboard & Instant File Drop inbox — AirDrop-style file drops, screenshot paste (`Ctrl+V`), searchable clipboard history, QR code handoff, real-time WebSocket sync, a native **KDE Plasma 6** panel widget, and an optional cross-platform auto-sync script.

## Features

- **Instant File & Screenshot Drops:** Drag and drop files up to 500 MB or press `Ctrl+V` anywhere in the web app to paste screenshots directly.
- **Real-Time Multi-Device Sync:** WebSocket updates appear instantly across phones, tablets, desktops, and laptops.
- **1-Click Copy & QR Handoff:** Copy text/links/images with one click or pop up a scannable QR code for instant phone downloads.
- **Smart Auto-Expiration:** Unpinned clips auto-expire after a configurable retention period (default 7 days); starred/pinned clips stay forever.
- **LAN-First + Cloudflare Tunnel Ready:** Zero login friction on your local LAN, with automatic password protection whenever accessed through a Cloudflare Tunnel (`CF-Connecting-IP` / `CLIPVAULT_PUBLIC_HOST`).
- **Native KDE Plasma 6 Widget:** Pure QML panel widget with unread badge, 1-click **Paste & Send**, search/filter pills, and Pin-Open toggle.
- **Optional Zero-Dependency Auto-Sync Helper:** `agent/clipvault_sync.py` works on Linux (Wayland `wl-clipboard` / X11 `xclip`), macOS, and Windows.

## Quick Start (Docker)

```bash
docker compose up -d
```

Open `http://localhost:8095` in your browser.

## Quick Start (Python / systemd)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8095
```

A ready-to-use systemd unit is included in `deploy/clipvault.service`.

## KDE Plasma 6 Widget

```bash
./install-plasmoid.sh
```

Right-click your KDE panel → **Add Widgets** → search **ClipVault** → click the gear icon to point it at your server URL.

## Optional Auto-Sync Helper

```bash
python3 agent/clipvault_sync.py --server http://<your-server>:8095 --device Desktop
```

Use `--push-only` or `--pull-only` for one-way sync.

## License

MIT
