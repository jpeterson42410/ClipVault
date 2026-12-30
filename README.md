# ClipVault

Self-hosted LAN Clipboard & Instant File Drop inbox — AirDrop-style file drops, screenshot paste (`Ctrl+V`), searchable clipboard history, QR code handoff, live WebSocket sync, and native clients for **KDE Plasma 6**, **Windows**, **macOS**, and **Universal Linux**.

## Downloads

### Fedora Linux (COPR — Recommended)

Install the KDE Plasma 6 widget, desktop launcher (`clipvault-desktop`), and optional clipboard sync CLI (`clipvault-sync`) directly via DNF:

```bash
sudo dnf copr enable valhallatechrecovery/vtr-plasma-tools
sudo dnf install clipvault
```

### Other Platforms & Releases

Grab the latest pre-built binaries from [Releases](https://github.com/jpeterson42410/ClipVault/releases):

| Platform | Download / Install | Notes |
| --- | --- | --- |
| **KDE Plasma 6** | `ClipVault-Plasma.plasmoid` (or `./install-plasmoid.sh`) | Native panel widget with unread badge & 1-click Paste |
| **Windows 10 / 11** | `ClipVault-Windows.exe` | Native WebView2 app + system tray with 1-click Paste & Send |
| **macOS** | `ClipVault-macOS.dmg` | Native WKWebView `.app` with menu bar Paste & Send |
| **Linux (Any DE)** | `./linux/install-linux.sh` | App launcher for GNOME, XFCE, Cinnamon, COSMIC, Hyprland, Sway |
| **Phones & Tablets** | Open server URL in browser | Installable Web PWA with drag/drop, `Ctrl+V`, and QR handoff |

## Features

- **Instant File & Screenshot Drops:** Drag and drop files up to **1 GB** on LAN (configurable via `CLIPVAULT_MAX_UPLOAD_MB`) or press `Ctrl+V` anywhere to paste screenshots directly.
  - **File Size Note (LAN vs. Off-LAN):** Direct LAN uploads support up to **1 GB** by default (or higher via `CLIPVAULT_MAX_UPLOAD_MB`, limited only by server storage). If accessed remotely through **Cloudflare Tunnel (free tier)**, single-file uploads are capped at **100 MB** by Cloudflare; use a private VPN (e.g., Tailscale/WireGuard) for full 1 GB+ off-LAN transfers.
- **Real-Time Multi-Device Sync:** WebSocket updates appear immediately across phones, tablets, desktops, and laptops.
- **1-Click Copy & QR Handoff:** Copy text/links/images with one click or display a scannable QR code for instant phone downloads.
- **Smart Auto-Expiration:** Unpinned clips auto-expire after a configurable retention period (default 7 days); starred/pinned clips stay forever.
- **LAN-First + Cloudflare Tunnel Ready:** Zero login friction on your local LAN, with an automatic password login gate whenever accessed through a Cloudflare Tunnel (`CF-Connecting-IP` / `CLIPVAULT_PUBLIC_HOST`).
- **Optional Zero-Dependency Auto-Sync Helper:** `agent/clipvault_sync.py` mirrors your system clipboard on Linux (Wayland `wl-clipboard` / X11 `xclip`), macOS, and Windows.

## Quick Start — Server (Docker)

```bash
docker compose up -d
```

Open `http://localhost:8095` in your browser, then point your desktop clients/widgets at your server URL.

## Quick Start — Server (Python / systemd)

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8095
```

A ready-to-use systemd unit is included in `deploy/clipvault.service`.

## Optional Auto-Sync Helper

```bash
python3 agent/clipvault_sync.py --server http://<your-server>:8095 --device Desktop
```

Use `--push-only` or `--pull-only` for one-way sync.

## License

MIT
