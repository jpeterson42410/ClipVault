let state = {
  clips: [],
  filter: "all",
  q: "",
};

const $ = (id) => document.getElementById(id);

function defaultDeviceName() {
  const saved = localStorage.getItem("cv_device");
  if (saved) return saved;
  const ua = navigator.userAgent;
  if (/Android/i.test(ua)) return "Android";
  if (/iPhone|iPad/i.test(ua)) return "iPhone";
  if (/Mac/i.test(ua)) return "Mac";
  if (/Windows/i.test(ua)) return "Windows";
  if (/Linux/i.test(ua)) return "Linux";
  return "Web";
}

function getDevice() {
  return ($("deviceName").value || "").trim() || defaultDeviceName();
}

function showToast(msg) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => t.classList.add("hidden"), 2100);
}

function fmtSize(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1048576).toFixed(2)} MB`;
}

function fmtTime(iso) {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) +
      " · " + d.toLocaleDateString([], { month: "short", day: "numeric" });
  } catch { return ""; }
}

async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail || `HTTP ${r.status}`);
  return data;
}

async function loadClips() {
  const params = new URLSearchParams();
  if (state.q) params.set("q", state.q);
  if (state.filter === "pinned") params.set("pinned_only", "1");
  else if (state.filter !== "all") params.set("kind", state.filter);
  const data = await api(`/api/clips?${params.toString()}`);
  state.clips = data.clips || [];
  renderFeed();
}

function copyText(txt) {
  navigator.clipboard.writeText(txt).then(
    () => showToast("Copied to clipboard!"),
    () => showToast("Copy failed — select manually")
  );
}

async function copyImage(url) {
  try {
    const resp = await fetch(url);
    const blob = await resp.blob();
    if (window.ClipboardItem) {
      await navigator.clipboard.write([new ClipboardItem({ [blob.type]: blob })]);
      showToast("Image copied to clipboard!");
      return;
    }
  } catch {}
  showToast("Click Download to save image");
}

function openQr(clip) {
  $("qrTitle").textContent = clip.filename || "Scan on Phone";
  $("qrImg").src = clip.qr_url + "?t=" + Date.now();
  $("qrModal").classList.remove("hidden");
}

function renderFeed() {
  const feed = $("clipsFeed");
  feed.innerHTML = "";
  if (!state.clips.length) {
    feed.innerHTML = `<p class="hint" style="text-align:center;padding:36px">Vault is empty — paste text, drop a file, or hit Ctrl+V with a screenshot.</p>`;
    return;
  }

  state.clips.forEach((c) => {
    const card = document.createElement("article");
    card.className = "card" + (c.pinned ? " pinned" : "");

    const meta = document.createElement("div");
    meta.className = "card-meta";
    meta.innerHTML = `
      <div class="badge-row">
        <span class="kind-badge ${c.kind}">${c.kind}</span>
        <span>${c.device || "Web"}</span>
        ${c.size_bytes ? `<span>· ${fmtSize(c.size_bytes)}</span>` : ""}
      </div>
      <span>${fmtTime(c.created_at)}</span>
    `;
    card.appendChild(meta);

    if (c.kind === "link") {
      const a = document.createElement("a");
      a.className = "clip-link";
      a.href = c.content;
      a.target = "_blank";
      a.rel = "noopener";
      a.textContent = c.content;
      card.appendChild(a);
    } else if (c.kind === "text") {
      const pre = document.createElement("div");
      pre.className = "clip-text";
      pre.textContent = c.content;
      card.appendChild(pre);
    } else if (c.kind === "image") {
      const wrap = document.createElement("div");
      wrap.className = "clip-img-wrap";
      const img = document.createElement("img");
      img.className = "clip-img";
      img.src = c.file_url;
      img.alt = c.filename || "Image";
      img.loading = "lazy";
      wrap.appendChild(img);
      if (c.filename) {
        const fn = document.createElement("div");
        fn.className = "hint";
        fn.textContent = c.filename + (c.content ? ` — ${c.content}` : "");
        wrap.appendChild(fn);
      }
      card.appendChild(wrap);
    } else if (c.kind === "file") {
      const box = document.createElement("div");
      box.className = "file-box";
      box.innerHTML = `
        <div>
          <div class="file-name">📦 ${c.filename}</div>
          <div class="file-size">${fmtSize(c.size_bytes)} · ${c.mime_type || "file"}</div>
        </div>
      `;
      const dl = document.createElement("a");
      dl.className = "btn primary small";
      dl.href = c.download_url;
      dl.textContent = "⬇ Download";
      box.appendChild(dl);
      card.appendChild(box);
    }

    const actions = document.createElement("div");
    actions.className = "card-actions";

    if (c.kind === "text" || c.kind === "link") {
      const cp = document.createElement("button");
      cp.className = "btn primary small";
      cp.textContent = "📋 Copy";
      cp.onclick = () => copyText(c.content);
      actions.appendChild(cp);
    } else if (c.kind === "image") {
      const cp = document.createElement("button");
      cp.className = "btn primary small";
      cp.textContent = "📋 Copy Image";
      cp.onclick = () => copyImage(c.file_url);
      const dl = document.createElement("a");
      dl.className = "btn ghost small";
      dl.href = c.download_url;
      dl.textContent = "⬇ Save";
      actions.append(cp, dl);
    }

    const qrBtn = document.createElement("button");
    qrBtn.className = "btn ghost small";
    qrBtn.textContent = "📱 QR";
    qrBtn.title = "Show QR code for phone";
    qrBtn.onclick = () => openQr(c);

    const pinBtn = document.createElement("button");
    pinBtn.className = "btn ghost small";
    pinBtn.textContent = c.pinned ? "📌 Pinned" : "📍 Pin";
    pinBtn.onclick = async () => {
      await api(`/api/clips/${c.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pinned: !c.pinned }),
      });
      loadClips();
    };

    const delBtn = document.createElement("button");
    delBtn.className = "btn ghost danger small";
    delBtn.textContent = "🗑";
    delBtn.title = "Delete";
    delBtn.onclick = async () => {
      await api(`/api/clips/${c.id}`, { method: "DELETE" });
      loadClips();
    };

    actions.append(qrBtn, pinBtn, delBtn);
    card.appendChild(actions);
    feed.appendChild(card);
  });
}

async function sendTextClip() {
  const txt = $("clipInput").value.trim();
  if (!txt) return;
  await api("/api/clips", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content: txt, device: getDevice() }),
  });
  $("clipInput").value = "";
  showToast("Sent to ClipVault!");
  loadClips();
}

function uploadFiles(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;
  const wrap = $("uploadBarWrap");
  const bar = $("uploadBar");
  const lbl = $("uploadLabel");

  let idx = 0;
  function next() {
    if (idx >= files.length) {
      wrap.classList.add("hidden");
      bar.style.width = "0%";
      showToast(`Uploaded ${files.length} file(s)!`);
      loadClips();
      return;
    }
    const f = files[idx++];
    wrap.classList.remove("hidden");
    lbl.textContent = `Uploading ${f.name}...`;
    const fd = new FormData();
    fd.append("file", f);
    fd.append("device", getDevice());
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/clips/upload");
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        const pct = Math.round((e.loaded / e.total) * 100);
        bar.style.width = `${pct}%`;
        lbl.textContent = `Uploading ${f.name} (${pct}%)`;
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) next();
      else {
        wrap.classList.add("hidden");
        showToast(`Upload failed: HTTP ${xhr.status}`);
      }
    };
    xhr.onerror = () => {
      wrap.classList.add("hidden");
      showToast("Upload error");
    };
    xhr.send(fd);
  }
  next();
}

// Live WebSocket with auto-reconnect
function connectWs() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const ws = new WebSocket(`${proto}//${location.host}/ws`);
  const pill = $("livePill");
  ws.onopen = () => {
    pill.textContent = "● Live";
    pill.classList.remove("off");
  };
  ws.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (msg.type === "clients") {
        pill.textContent = `● Live (${msg.count})`;
      } else {
        loadClips();
      }
    } catch { loadClips(); }
  };
  ws.onclose = () => {
    pill.textContent = "○ Reconnecting";
    pill.classList.add("off");
    setTimeout(connectWs, 2500);
  };
}

// Events
$("deviceName").value = defaultDeviceName();
$("deviceName").onchange = () => localStorage.setItem("cv_device", getDevice());
$("sendBtn").onclick = sendTextClip;
$("clipInput").addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") sendTextClip();
});

$("pasteSendBtn").onclick = async () => {
  try {
    const txt = await navigator.clipboard.readText();
    if (txt) {
      $("clipInput").value = txt;
      $("clipInput").focus();
    }
  } catch {
    showToast("Press Ctrl+V directly in the box");
  }
};

$("filePicker").onchange = (e) => {
  uploadFiles(e.target.files);
  e.target.value = "";
};

// Global Ctrl+V screenshot / file paste!
window.addEventListener("paste", (e) => {
  const items = Array.from(e.clipboardData?.items || []);
  const files = items.filter((i) => i.kind === "file").map((i) => i.getAsFile()).filter(Boolean);
  if (files.length) {
    e.preventDefault();
    uploadFiles(files);
  }
});

// Global drag-and-drop
let dragDepth = 0;
window.addEventListener("dragenter", (e) => {
  e.preventDefault();
  dragDepth++;
  $("dragOverlay").classList.remove("hidden");
});
window.addEventListener("dragleave", () => {
  dragDepth = Math.max(0, dragDepth - 1);
  if (dragDepth === 0) $("dragOverlay").classList.add("hidden");
});
window.addEventListener("dragover", (e) => e.preventDefault());
window.addEventListener("drop", (e) => {
  e.preventDefault();
  dragDepth = 0;
  $("dragOverlay").classList.add("hidden");
  if (e.dataTransfer?.files?.length) uploadFiles(e.dataTransfer.files);
});

let sTimer;
$("searchInput").oninput = (e) => {
  clearTimeout(sTimer);
  sTimer = setTimeout(() => { state.q = e.target.value; loadClips(); }, 160);
};

document.querySelectorAll("#filterBar .chip").forEach((b) => {
  b.onclick = () => {
    document.querySelectorAll("#filterBar .chip").forEach((x) => x.classList.remove("active"));
    b.classList.add("active");
    state.filter = b.dataset.filter;
    loadClips();
  };
});

$("clearBtn").onclick = async () => {
  if (!confirm("Clear all unpinned clips and files?")) return;
  await api("/api/clips/clear", { method: "POST" });
  showToast("Cleared unpinned clips");
  loadClips();
};

$("closeQrBtn").onclick = () => $("qrModal").classList.add("hidden");
$("qrModal").onclick = (e) => { if (e.target === $("qrModal")) $("qrModal").classList.add("hidden"); };

$("settingsBtn").onclick = async () => {
  const s = await api("/api/settings");
  $("setRetention").value = s.retention_days ?? 7;
  $("setPassword").value = "";
  $("settingsMsg").textContent = "";
  $("settingsModal").classList.remove("hidden");
};
$("closeSettingsBtn").onclick = () => $("settingsModal").classList.add("hidden");
$("saveSettingsBtn").onclick = async () => {
  const body = { retention_days: parseInt($("setRetention").value, 10) || 0 };
  if ($("setPassword").value.trim()) body.web_password = $("setPassword").value.trim();
  await api("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  $("settingsMsg").textContent = "✓ Saved";
  $("setPassword").value = "";
  showToast("Settings saved");
};

loadClips();
connectWs();
