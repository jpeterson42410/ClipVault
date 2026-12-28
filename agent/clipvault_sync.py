#!/usr/bin/env python3
"""
ClipVault Optional Auto-Sync Helper (Zero Third-Party Dependencies)

Watches your local system clipboard and optionally syncs text clips with a
ClipVault server. Works on Linux (Wayland wl-clipboard / X11 xclip), macOS
(pbpaste/pbcopy), and Windows (PowerShell Get-Clipboard/Set-Clipboard).

Safety note:
  Auto-sync is OPT-IN. Don't leave --push running when copying sensitive
  passwords, or use --pull-only to only receive clips into your clipboard.

Examples:
  python3 clipvault_sync.py --server http://192.168.1.50:8095 --device MyLaptop
  python3 clipvault_sync.py --server http://192.168.1.50:8095 --push-only
  python3 clipvault_sync.py --server http://192.168.1.50:8095 --pull-only
"""

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Optional


def detect_backend() -> str:
    sys_name = platform.system()
    if sys_name == "Darwin":
        return "macos"
    if sys_name == "Windows":
        return "windows"
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("wl-paste") and shutil.which("wl-copy"):
        return "wayland"
    if shutil.which("xclip"):
        return "xclip"
    if shutil.which("xsel"):
        return "xsel"
    if shutil.which("wl-paste") and shutil.which("wl-copy"):
        return "wayland"
    return "none"


def read_clipboard(backend: str) -> Optional[str]:
    try:
        if backend == "wayland":
            r = subprocess.run(["wl-paste", "--no-newline", "--type", "text/plain"], capture_output=True, text=True, timeout=2)
            return r.stdout if r.returncode == 0 else None
        if backend == "xclip":
            r = subprocess.run(["xclip", "-o", "-selection", "clipboard"], capture_output=True, text=True, timeout=2)
            return r.stdout if r.returncode == 0 else None
        if backend == "xsel":
            r = subprocess.run(["xsel", "--clipboard", "--output"], capture_output=True, text=True, timeout=2)
            return r.stdout if r.returncode == 0 else None
        if backend == "macos":
            r = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=2)
            return r.stdout if r.returncode == 0 else None
        if backend == "windows":
            r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"], capture_output=True, text=True, timeout=3)
            return r.stdout if r.returncode == 0 else None
    except Exception:
        return None
    return None


def write_clipboard(backend: str, text: str) -> bool:
    try:
        if backend == "wayland":
            p = subprocess.Popen(["wl-copy", "--type", "text/plain"], stdin=subprocess.PIPE)
            p.communicate(text.encode("utf-8"), timeout=2)
            return p.returncode == 0
        if backend == "xclip":
            p = subprocess.Popen(["xclip", "-i", "-selection", "clipboard"], stdin=subprocess.PIPE)
            p.communicate(text.encode("utf-8"), timeout=2)
            return p.returncode == 0
        if backend == "xsel":
            p = subprocess.Popen(["xsel", "--clipboard", "--input"], stdin=subprocess.PIPE)
            p.communicate(text.encode("utf-8"), timeout=2)
            return p.returncode == 0
        if backend == "macos":
            p = subprocess.Popen(["pbcopy"], stdin=subprocess.PIPE)
            p.communicate(text.encode("utf-8"), timeout=2)
            return p.returncode == 0
        if backend == "windows":
            p = subprocess.Popen(["clip"], stdin=subprocess.PIPE)
            p.communicate(text.encode("utf-8"), timeout=2)
            return p.returncode == 0
    except Exception:
        return False
    return False


def api_get_latest(server: str) -> Optional[dict]:
    req = urllib.request.Request(f"{server}/api/clips/latest")
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("clip")


def api_push_clip(server: str, content: str, device: str) -> Optional[dict]:
    body = json.dumps({"content": content, "device": device}).encode("utf-8")
    req = urllib.request.Request(
        f"{server}/api/clips",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data.get("clip")


def main() -> int:
    parser = argparse.ArgumentParser(description="ClipVault optional clipboard auto-sync helper")
    parser.add_argument("--server", default=os.environ.get("CLIPVAULT_SERVER", "http://localhost:8095"))
    parser.add_argument("--device", default=socket.gethostname())
    parser.add_argument("--interval", type=float, default=1.5, help="Poll interval in seconds (default: 1.5)")
    parser.add_argument("--max-chars", type=int, default=50000, help="Skip syncing text larger than this")
    parser.add_argument("--push-only", action="store_true", help="Only push local clipboard to ClipVault")
    parser.add_argument("--pull-only", action="store_true", help="Only pull latest ClipVault text to local clipboard")
    args = parser.parse_args()

    server = args.server.rstrip("/")
    backend = detect_backend()
    if backend == "none":
        print("Error: No clipboard tool found. Install wl-clipboard (Wayland) or xclip (X11).", file=sys.stderr)
        return 1

    do_push = not args.pull_only
    do_pull = not args.push_only
    mode = "two-way" if (do_push and do_pull) else ("push-only" if do_push else "pull-only")
    print(f"ClipVault Sync started ({mode}) | backend={backend} | device={args.device} | server={server}")
    print("Press Ctrl+C to stop.")

    last_local = read_clipboard(backend) or ""
    last_remote_id = 0
    try:
        latest = api_get_latest(server)
        if latest:
            last_remote_id = int(latest.get("id", 0))
    except Exception as e:
        print(f"Warning: initial server check failed ({e}); will keep retrying...")

    while True:
        try:
            # 1. Local -> Remote
            if do_push:
                cur_local = read_clipboard(backend)
                if cur_local and cur_local != last_local:
                    last_local = cur_local
                    trimmed = cur_local.strip()
                    if trimmed and len(trimmed) <= args.max_chars:
                        clip = api_push_clip(server, trimmed, args.device)
                        if clip:
                            last_remote_id = max(last_remote_id, int(clip.get("id", 0)))
                            print(f"[PUSH] #{clip.get('id')} ({len(trimmed)} chars)")

            # 2. Remote -> Local
            if do_pull:
                latest = api_get_latest(server)
                if latest and int(latest.get("id", 0)) > last_remote_id:
                    last_remote_id = int(latest["id"])
                    if latest.get("kind") in ("text", "link") and latest.get("content"):
                        remote_txt = latest["content"]
                        if remote_txt != last_local:
                            if write_clipboard(backend, remote_txt):
                                last_local = remote_txt
                                print(f"[PULL] #{last_remote_id} from {latest.get('device', '?')} ({len(remote_txt)} chars)")
        except KeyboardInterrupt:
            print("\nStopped.")
            return 0
        except (urllib.error.URLError, TimeoutError):
            pass
        except Exception as e:
            print(f"[WARN] {e}", file=sys.stderr)

        time.sleep(max(0.4, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
