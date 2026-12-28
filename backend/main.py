import asyncio
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import segno
from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("CLIPVAULT_DATA_DIR", str(BASE_DIR / "data")))
FILES_DIR = DATA_DIR / "files"
DB_PATH = DATA_DIR / "clipvault.db"
DATA_DIR.mkdir(parents=True, exist_ok=True)
FILES_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_MB = int(os.environ.get("CLIPVAULT_MAX_UPLOAD_MB", "1024"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
SESSION_COOKIE = "cv_session"

URL_RE = re.compile(r"^https?://[^\s]+$", re.IGNORECASE)

DEFAULT_SETTINGS = {
    "retention_days": "7",
    "max_upload_mb": str(MAX_UPLOAD_MB),
    "web_password_hash": "",
    "session_secret": "",
}


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return now_utc().isoformat()


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS clips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL DEFAULT 'text',        -- text | link | image | file
                content TEXT NOT NULL DEFAULT '',         -- text/url or caption
                filename TEXT NOT NULL DEFAULT '',        -- original filename
                stored_name TEXT NOT NULL DEFAULT '',     -- disk filename under FILES_DIR
                mime_type TEXT NOT NULL DEFAULT '',
                size_bytes INTEGER NOT NULL DEFAULT 0,
                device TEXT NOT NULL DEFAULT 'Web',
                pinned INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL DEFAULT ''
            );

            CREATE INDEX IF NOT EXISTS idx_clips_pinned_created
                ON clips (pinned DESC, id DESC);

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL DEFAULT ''
            );
            """
        )
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

        sec = conn.execute("SELECT value FROM settings WHERE key='session_secret'").fetchone()
        if not sec or not sec["value"]:
            conn.execute(
                "UPDATE settings SET value=? WHERE key='session_secret'",
                (secrets.token_hex(32),),
            )
        pw = conn.execute("SELECT value FROM settings WHERE key='web_password_hash'").fetchone()
        if not pw or not pw["value"]:
            default_pw = os.environ.get("CLIPVAULT_PASSWORD", "clipvault")
            conn.execute(
                "UPDATE settings SET value=? WHERE key='web_password_hash'",
                (hashlib.sha256(default_pw.encode()).hexdigest(),),
            )
        conn.commit()


def get_settings_raw() -> dict[str, str]:
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
    out = dict(DEFAULT_SETTINGS)
    for r in rows:
        out[r["key"]] = r["value"]
    return out


def set_setting(key: str, value: str) -> None:
    with get_db() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        conn.commit()


def row_to_dict(r: sqlite3.Row) -> dict[str, Any]:
    cid = r["id"]
    return {
        "id": cid,
        "kind": r["kind"],
        "content": r["content"],
        "filename": r["filename"],
        "mime_type": r["mime_type"],
        "size_bytes": r["size_bytes"],
        "device": r["device"],
        "pinned": bool(r["pinned"]),
        "created_at": r["created_at"],
        "expires_at": r["expires_at"],
        "file_url": f"/api/clips/{cid}/file" if r["stored_name"] else "",
        "download_url": f"/api/clips/{cid}/file?download=1" if r["stored_name"] else "",
        "qr_url": f"/api/clips/{cid}/qr.svg",
    }


def _delete_stored_file(stored_name: str) -> None:
    if not stored_name:
        return
    p = FILES_DIR / os.path.basename(stored_name)
    try:
        if p.exists():
            p.unlink()
    except OSError:
        pass


def purge_expired_clips() -> int:
    now = now_iso()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, stored_name FROM clips WHERE pinned = 0 AND expires_at != '' AND expires_at < ?",
            (now,),
        ).fetchall()
        for r in rows:
            _delete_stored_file(r["stored_name"])
        if rows:
            conn.execute(
                "DELETE FROM clips WHERE pinned = 0 AND expires_at != '' AND expires_at < ?",
                (now,),
            )
            conn.commit()
    return len(rows)


class ConnectionManager:
    def __init__(self) -> None:
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.active.discard(ws)

    async def broadcast(self, event: dict[str, Any]) -> None:
        dead = []
        msg = json.dumps(event)
        for ws in list(self.active):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.discard(ws)


hub = ConnectionManager()


async def cleanup_loop() -> None:
    while True:
        try:
            removed = purge_expired_clips()
            if removed:
                await hub.broadcast({"type": "refresh"})
        except Exception:
            pass
        await asyncio.sleep(600)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    task = asyncio.create_task(cleanup_loop())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(title="ClipVault", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _make_session_token(secret: str, pw_hash: str) -> str:
    return hmac.new(secret.encode(), pw_hash.encode(), hashlib.sha256).hexdigest()


def _is_public_headers(headers) -> bool:
    if headers.get("cf-connecting-ip") or headers.get("cf-ray"):
        return True
    pub_host = os.environ.get("CLIPVAULT_PUBLIC_HOST", "").strip().lower()
    host = (headers.get("host") or "").lower().split(":")[0]
    if pub_host and host == pub_host:
        return True
    return False


def _is_public_request(request: Request) -> bool:
    return _is_public_headers(request.headers)


def _has_valid_session(cookies) -> bool:
    s = get_settings_raw()
    expected = _make_session_token(s.get("session_secret", ""), s.get("web_password_hash", ""))
    cookie_val = cookies.get(SESSION_COOKIE, "")
    return bool(cookie_val and hmac.compare_digest(cookie_val, expected))


@app.middleware("http")
async def public_auth_middleware(request: Request, call_next):
    path = request.url.path
    if (
        not _is_public_request(request)
        or path in ("/api/health", "/login", "/api/auth/login", "/api/auth/logout")
        or path.startswith("/static/")
    ):
        return await call_next(request)

    if _has_valid_session(request.cookies):
        return await call_next(request)

    if path.startswith("/api/"):
        return JSONResponse({"detail": "Authentication required"}, status_code=401)
    return RedirectResponse("/login", status_code=302)


app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


class ClipCreate(BaseModel):
    content: str
    device: str = "Web"
    pinned: bool = False


class ClipUpdate(BaseModel):
    pinned: Optional[bool] = None
    content: Optional[str] = None


class SettingsUpdate(BaseModel):
    retention_days: Optional[int] = None
    web_password: Optional[str] = None


class LoginPayload(BaseModel):
    password: str


LOGIN_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ClipVault — Unlock</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0d111b;color:#e6ecf8;font-family:Inter,system-ui,sans-serif;padding:16px}
.box{width:100%;max-width:360px;background:#151b2b;border:1px solid #27324d;border-radius:16px;padding:24px}
h1{margin:0 0 6px;font-size:20px} .accent{color:#00d4ff} p{margin:0 0 16px;color:#8b98b8;font-size:13px}
input{width:100%;box-sizing:border-box;padding:10px 12px;border-radius:10px;border:1px solid #27324d;background:#0d111b;color:#e6ecf8;font-size:14px;margin-bottom:12px}
button{width:100%;padding:10px;border:none;border-radius:10px;background:#00d4ff;color:#09101b;font-weight:700;font-size:14px;cursor:pointer}
.err{color:#ff6b81;font-size:12.5px;margin-top:10px;min-height:18px}
</style></head><body>
<form class="box" id="f"><h1><span class="accent">📋</span> ClipVault</h1><p>Enter password to unlock remote access.</p>
<input id="pw" type="password" placeholder="Password" autofocus required><button type="submit">Unlock</button><div class="err" id="err"></div></form>
<script>
document.getElementById('f').onsubmit = async (e) => {
  e.preventDefault();
  const r = await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:document.getElementById('pw').value})});
  if (r.ok) location.href = '/'; else document.getElementById('err').textContent = 'Incorrect password';
};
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse((BASE_DIR / "templates" / "index.html").read_text(encoding="utf-8"))


@app.get("/login", response_class=HTMLResponse)
async def login_page():
    return HTMLResponse(LOGIN_HTML)


@app.post("/api/auth/login")
async def api_login(payload: LoginPayload, response: Response):
    s = get_settings_raw()
    cand = hashlib.sha256((payload.password or "").encode()).hexdigest()
    expected_hash = s.get("web_password_hash", "")
    if not expected_hash or not hmac.compare_digest(cand, expected_hash):
        raise HTTPException(status_code=401, detail="Invalid password")
    tok = _make_session_token(s.get("session_secret", ""), expected_hash)
    response.set_cookie(key=SESSION_COOKIE, value=tok, max_age=30 * 24 * 3600, httponly=True, samesite="lax")
    return {"ok": True}


@app.post("/api/auth/logout")
async def api_logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@app.get("/api/health")
async def health():
    with get_db() as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM clips").fetchone()[0]
    return {
        "ok": True,
        "service": "clipvault",
        "clips": cnt,
        "connected_clients": len(hub.active),
        "max_upload_mb": MAX_UPLOAD_MB,
    }


@app.get("/api/clips")
async def list_clips(q: str = "", kind: str = "", pinned_only: int = 0, limit: int = 120):
    sql = "SELECT * FROM clips WHERE 1=1"
    params: list[Any] = []
    if pinned_only:
        sql += " AND pinned = 1"
    if kind in ("text", "link", "image", "file"):
        sql += " AND kind = ?"
        params.append(kind)
    if q.strip():
        like = f"%{q.strip()}%"
        sql += " AND (content LIKE ? OR filename LIKE ? OR device LIKE ?)"
        params.extend([like, like, like])
    sql += " ORDER BY pinned DESC, id DESC LIMIT ?"
    params.append(max(1, min(300, limit)))
    with get_db() as conn:
        rows = conn.execute(sql, params).fetchall()
    return {"clips": [row_to_dict(r) for r in rows], "connected_clients": len(hub.active)}


@app.get("/api/clips/latest")
async def latest_clip():
    with get_db() as conn:
        row = conn.execute("SELECT * FROM clips ORDER BY id DESC LIMIT 1").fetchone()
    return {"clip": row_to_dict(row) if row else None}


def _calc_expiry(pinned: bool) -> str:
    if pinned:
        return ""
    days = int(get_settings_raw().get("retention_days", "7") or 7)
    if days <= 0:
        return ""
    return (now_utc() + timedelta(days=days)).isoformat()


@app.post("/api/clips")
async def create_text_clip(payload: ClipCreate):
    text = (payload.content or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Clip cannot be empty")
    kind = "link" if URL_RE.match(text) else "text"
    device = (payload.device or "Web").strip()[:48] or "Web"

    # Avoid exact back-to-back duplicate from auto-sync daemons
    with get_db() as conn:
        last = conn.execute("SELECT * FROM clips ORDER BY id DESC LIMIT 1").fetchone()
        if last and last["kind"] == kind and last["content"] == text:
            return {"ok": True, "deduped": True, "clip": row_to_dict(last)}

        ts = now_iso()
        exp = _calc_expiry(payload.pinned)
        cur = conn.execute(
            """
            INSERT INTO clips (kind, content, size_bytes, device, pinned, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (kind, text, len(text.encode("utf-8")), device, 1 if payload.pinned else 0, ts, exp),
        )
        cid = cur.lastrowid
        conn.commit()
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (cid,)).fetchone()

    clip = row_to_dict(row)
    await hub.broadcast({"type": "clip_added", "clip": clip})
    return {"ok": True, "clip": clip}


@app.post("/api/clips/upload")
async def upload_file_clip(
    file: UploadFile = File(...),
    caption: str = Form(""),
    device: str = Form("Web"),
    pinned: bool = Form(False),
):
    orig_name = os.path.basename(file.filename or "upload.bin")[:180]
    ext = Path(orig_name).suffix[:16]
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = FILES_DIR / stored_name

    total = 0
    try:
        with dest.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    out.close()
                    dest.unlink(missing_ok=True)
                    raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_MB} MB limit")
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {e}")

    mime = file.content_type or mimetypes.guess_type(orig_name)[0] or "application/octet-stream"
    kind = "image" if mime.startswith("image/") else "file"
    ts = now_iso()
    exp = _calc_expiry(pinned)

    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO clips (kind, content, filename, stored_name, mime_type, size_bytes, device, pinned, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kind,
                (caption or "").strip(),
                orig_name,
                stored_name,
                mime,
                total,
                (device or "Web").strip()[:48] or "Web",
                1 if pinned else 0,
                ts,
                exp,
            ),
        )
        cid = cur.lastrowid
        conn.commit()
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (cid,)).fetchone()

    clip = row_to_dict(row)
    await hub.broadcast({"type": "clip_added", "clip": clip})
    return {"ok": True, "clip": clip}


@app.get("/api/clips/{clip_id}/file")
async def serve_clip_file(clip_id: int, download: int = 0):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
    if not row or not row["stored_name"]:
        raise HTTPException(status_code=404, detail="File not found")
    p = FILES_DIR / os.path.basename(row["stored_name"])
    if not p.exists():
        raise HTTPException(status_code=404, detail="File missing on disk")
    headers = {}
    if download:
        safe_fn = row["filename"].replace('"', "")
        headers["Content-Disposition"] = f'attachment; filename="{safe_fn}"'
    return FileResponse(p, media_type=row["mime_type"] or "application/octet-stream", headers=headers)


@app.get("/api/clips/{clip_id}/qr.svg")
async def clip_qr_svg(clip_id: int, request: Request):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Clip not found")
    if row["stored_name"]:
        base = str(request.base_url).rstrip("/")
        target = f"{base}/api/clips/{clip_id}/file?download=1"
    else:
        target = row["content"][:1000]
    qr = segno.make(target, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=5, border=2, dark="#0d111b", light="#ffffff")
    return Response(content=buf.getvalue(), media_type="image/svg+xml")


@app.patch("/api/clips/{clip_id}")
async def update_clip(clip_id: int, payload: ClipUpdate):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Clip not found")
        pinned = payload.pinned if payload.pinned is not None else bool(row["pinned"])
        content = payload.content if payload.content is not None else row["content"]
        exp = _calc_expiry(pinned)
        conn.execute(
            "UPDATE clips SET pinned=?, content=?, expires_at=? WHERE id=?",
            (1 if pinned else 0, content, exp, clip_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM clips WHERE id = ?", (clip_id,)).fetchone()
    clip = row_to_dict(updated)
    await hub.broadcast({"type": "clip_updated", "clip": clip})
    return {"ok": True, "clip": clip}


@app.delete("/api/clips/{clip_id}")
async def delete_clip(clip_id: int):
    with get_db() as conn:
        row = conn.execute("SELECT stored_name FROM clips WHERE id = ?", (clip_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Clip not found")
        _delete_stored_file(row["stored_name"])
        conn.execute("DELETE FROM clips WHERE id = ?", (clip_id,))
        conn.commit()
    await hub.broadcast({"type": "clip_deleted", "id": clip_id})
    return {"ok": True}


@app.post("/api/clips/clear")
async def clear_unpinned():
    with get_db() as conn:
        rows = conn.execute("SELECT stored_name FROM clips WHERE pinned = 0").fetchall()
        for r in rows:
            _delete_stored_file(r["stored_name"])
        conn.execute("DELETE FROM clips WHERE pinned = 0")
        conn.commit()
    await hub.broadcast({"type": "refresh"})
    return {"ok": True, "removed": len(rows)}


@app.get("/api/settings")
async def get_settings():
    s = get_settings_raw()
    return {
        "retention_days": int(s.get("retention_days", "7") or 7),
        "max_upload_mb": MAX_UPLOAD_MB,
    }


@app.post("/api/settings")
async def update_settings(payload: SettingsUpdate):
    if payload.retention_days is not None:
        set_setting("retention_days", str(max(0, min(365, payload.retention_days))))
    if payload.web_password is not None and payload.web_password.strip():
        set_setting("web_password_hash", hashlib.sha256(payload.web_password.strip().encode()).hexdigest())
    return {"ok": True, "settings": await get_settings()}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    if _is_public_headers(ws.headers) and not _has_valid_session(ws.cookies):
        await ws.close(code=4401)
        return
    await hub.connect(ws)
    await hub.broadcast({"type": "clients", "count": len(hub.active)})
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(ws)
        await hub.broadcast({"type": "clients", "count": len(hub.active)})
