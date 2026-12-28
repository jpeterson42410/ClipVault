#!/usr/bin/env python3
"""
ClipVault Desktop Client — Native WebView app for Windows (.exe) and macOS (.app/.dmg).

Connects to any self-hosted ClipVault server (LAN or Cloudflare Tunnel).
Includes a built-in dark setup screen on first run, Windows system tray with
1-click Paste & Send, and remembers your Server URL in ~/.clipvault/config.json.
"""

from __future__ import annotations

import json
import os
import platform
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

CONFIG_DIR = Path.home() / ".clipvault"
CONFIG_FILE = CONFIG_DIR / "config.json"

WINDOW_W = 540
WINDOW_H = 740

SETUP_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ClipVault — Connect to Server</title>
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; min-height: 100vh; display: flex; align-items: center; justify-content: center;
    background: #0d111b; color: #e6ecf8; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, sans-serif;
    padding: 20px;
  }
  .card {
    width: 100%; max-width: 420px; background: #151b2b; border: 1px solid #27324d;
    border-radius: 16px; padding: 26px; box-shadow: 0 18px 48px rgba(0,0,0,0.45);
  }
  .brand { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
  .dot {
    width: 34px; height: 34px; border-radius: 9px; display: grid; place-items: center;
    background: linear-gradient(135deg, #00d4ff, #22e3a1); color: #09101b; font-weight: 800; font-size: 16px;
  }
  h1 { margin: 0; font-size: 20px; }
  p { margin: 0 0 18px; color: #8b98b8; font-size: 13px; line-height: 1.45; }
  label { display: block; font-size: 12px; color: #9fb0d1; margin: 0 0 6px; font-weight: 600; }
  input {
    width: 100%; padding: 10px 12px; border-radius: 10px; border: 1px solid #27324d;
    background: #0b101b; color: #e6ecf8; font-size: 14px; margin-bottom: 14px; outline: none;
  }
  input:focus { border-color: #00d4ff; }
  button {
    width: 100%; padding: 11px; border: none; border-radius: 10px; cursor: pointer;
    background: linear-gradient(135deg, #00d4ff, #22e3a1); color: #09101b;
    font-weight: 700; font-size: 14px;
  }
  button:disabled { opacity: 0.6; cursor: wait; }
  .status { margin-top: 12px; font-size: 12.5px; min-height: 18px; color: #ff6b81; }
  .hint { margin-top: 14px; font-size: 11.5px; color: #6e7f9f; line-height: 1.45; }
</style></head>
<body>
  <form class="card" id="setupForm">
    <div class="brand"><div class="dot">CV</div><h1>ClipVault</h1></div>
    <p>Enter your ClipVault server URL (LAN IP or public HTTPS URL).</p>
    <label for="url">Server URL</label>
    <input id="url" type="url" placeholder="http://192.168.1.50:8095" value="__SERVER_URL__" required autofocus>
    <label for="dev">Device Name</label>
    <input id="dev" type="text" placeholder="My Laptop" value="__DEVICE_NAME__">
    <button id="btn" type="submit">Connect</button>
    <div class="status" id="status"></div>
    <div class="hint">Tip: You can change this anytime from the system tray (Windows) or menu bar (macOS).</div>
  </form>
  <script>
    const f = document.getElementById('setupForm');
    const st = document.getElementById('status');
    const btn = document.getElementById('btn');
    f.addEventListener('submit', async (e) => {
      e.preventDefault();
      btn.disabled = true;
      st.style.color = '#8b98b8';
      st.textContent = 'Checking connection...';
      try {
        const res = await window.pywebview.api.save_and_connect(
          document.getElementById('url').value,
          document.getElementById('dev').value
        );
        if (!res.ok) {
          st.style.color = '#ff6b81';
          st.textContent = res.error || 'Could not reach server';
          btn.disabled = false;
        }
      } catch (err) {
        st.style.color = '#ff6b81';
        st.textContent = String(err);
        btn.disabled = false;
      }
    });
  </script>
</body></html>
"""


def load_config() -> dict:
    default = {"server_url": "", "device_name": socket.gethostname()}
    try:
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                default.update(data)
    except Exception:
        pass
    return default


def save_config(server_url: str, device_name: str) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(
        json.dumps({"server_url": server_url, "device_name": device_name}, indent=2),
        encoding="utf-8",
    )


def normalize_url(url: str) -> str:
    u = (url or "").strip().rstrip("/")
    if u and not u.startswith(("http://", "https://")):
        u = "http://" + u
    return u


def check_health(url: str) -> tuple[bool, str]:
    try:
        req = urllib.request.Request(f"{url}/api/health", headers={"User-Agent": "ClipVault-Desktop"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            if resp.status == 200:
                return True, ""
            return False, f"Server returned HTTP {resp.status}"
    except Exception as exc:
        return False, f"Could not reach {url} ({exc})"


def read_system_clipboard() -> str:
    sys_name = platform.system()
    try:
        if sys_name == "Windows":
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                capture_output=True,
                text=True,
                timeout=3,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return (r.stdout or "").strip() if r.returncode == 0 else ""
        if sys_name == "Darwin":
            r = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=2)
            return (r.stdout or "").strip() if r.returncode == 0 else ""
    except Exception:
        pass
    return ""


def quick_send_clipboard() -> None:
    cfg = load_config()
    url = normalize_url(cfg.get("server_url", ""))
    if not url:
        return
    txt = read_system_clipboard()
    if not txt:
        return
    payload = json.dumps({"content": txt, "device": cfg.get("device_name") or socket.gethostname()}).encode("utf-8")
    req = urllib.request.Request(
        f"{url}/api/clips",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urllib.request.urlopen(req, timeout=5).close()
    except Exception:
        pass


def render_setup_html(cfg: dict) -> str:
    url_val = (cfg.get("server_url") or "").replace('"', "&quot;")
    dev_val = (cfg.get("device_name") or socket.gethostname()).replace('"', "&quot;")
    return SETUP_HTML.replace("__SERVER_URL__", url_val).replace("__DEVICE_NAME__", dev_val)


def make_tray_icon():
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([4, 4, 60, 60], radius=14, fill=(16, 24, 40, 255), outline=(0, 212, 255, 255), width=3)
    d.rounded_rectangle([21, 10, 43, 18], radius=4, fill=(0, 212, 255, 255))
    d.rounded_rectangle([14, 15, 50, 54], radius=6, outline=(159, 179, 214, 255), width=2)
    d.rounded_rectangle([21, 26, 43, 30], radius=2, fill=(0, 212, 255, 255))
    d.rounded_rectangle([21, 34, 39, 38], radius=2, fill=(34, 227, 161, 255))
    d.rounded_rectangle([21, 42, 33, 46], radius=2, fill=(159, 179, 214, 255))
    return img


class SetupBridge:
    def __init__(self, win_ref: list):
        self._win_ref = win_ref

    def save_and_connect(self, url: str, device: str) -> dict:
        clean = normalize_url(url)
        dev = (device or socket.gethostname()).strip()[:48] or socket.gethostname()
        ok, err = check_health(clean)
        if not ok:
            return {"ok": False, "error": err}
        save_config(clean, dev)
        if self._win_ref:
            self._win_ref[0].load_url(clean)
        return {"ok": True}


def main() -> None:
    import webview

    cfg = load_config()
    saved_url = normalize_url(cfg.get("server_url", ""))
    win_ref: list = []
    bridge = SetupBridge(win_ref)

    kwargs = {
        "title": "ClipVault",
        "width": WINDOW_W,
        "height": WINDOW_H,
        "min_size": (400, 520),
        "background_color": "#0d111b",
        "resizable": True,
        "js_api": bridge,
    }
    if saved_url:
        kwargs["url"] = saved_url
    else:
        kwargs["html"] = render_setup_html(cfg)

    window = webview.create_window(**kwargs)
    win_ref.append(window)

    def open_setup() -> None:
        window.show()
        window.load_html(render_setup_html(load_config()))

    tray_icon = None
    if platform.system() == "Windows":
        try:
            import pystray

            quitting = {"flag": False}

            def on_closing():
                if quitting["flag"]:
                    return True
                window.hide()
                return False

            window.events.closing += on_closing

            def do_open(_icon, _item):
                window.show()

            def do_paste_send(_icon, _item):
                threading.Thread(target=quick_send_clipboard, daemon=True).start()

            def do_change_server(_icon, _item):
                open_setup()

            def do_quit(icon, _item):
                quitting["flag"] = True
                icon.stop()
                window.destroy()

            tray_icon = pystray.Icon(
                "ClipVault",
                make_tray_icon(),
                "ClipVault",
                menu=pystray.Menu(
                    pystray.MenuItem("Open ClipVault", do_open, default=True),
                    pystray.MenuItem("Paste & Send Clipboard", do_paste_send),
                    pystray.MenuItem("Change Server URL...", do_change_server),
                    pystray.Menu.SEPARATOR,
                    pystray.MenuItem("Quit", do_quit),
                ),
            )
            threading.Thread(target=tray_icon.run, daemon=True).start()
        except Exception:
            tray_icon = None

    app_menu = []
    if platform.system() == "Darwin":
        try:
            from webview.menu import Menu, MenuAction

            app_menu = [
                Menu(
                    "ClipVault",
                    [
                        MenuAction("Paste & Send Clipboard", lambda: threading.Thread(target=quick_send_clipboard, daemon=True).start()),
                        MenuAction("Change Server URL...", open_setup),
                    ],
                )
            ]
        except Exception:
            app_menu = []

    try:
        if app_menu:
            webview.start(debug=False, menu=app_menu)
        else:
            webview.start(debug=False)
    finally:
        if tray_icon is not None:
            try:
                tray_icon.stop()
            except Exception:
                pass


if __name__ == "__main__":
    main()
