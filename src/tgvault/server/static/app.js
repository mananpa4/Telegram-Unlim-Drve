// TgVault AIO - minimal SPA client for the REST API.
const $ = (id) => document.getElementById(id);
let TOKEN = localStorage.getItem("tgv_token") || null;
let STORAGES = [];
let CUR_STORAGE = null;
let REGISTER_MODE = false;

function toast(msg, ms = 2600) {
  const t = $("toast"); t.textContent = msg; t.classList.remove("hidden");
  setTimeout(() => t.classList.add("hidden"), ms);
}
function fmtSize(n) {
  if (!n) return "0 B";
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return n.toFixed(i ? 1 : 0) + " " + u[i];
}
async function api(path, opts = {}) {
  opts.headers = opts.headers || {};
  if (TOKEN) opts.headers["Authorization"] = "Bearer " + TOKEN;
  const r = await fetch(path, opts);
  if (!r.ok) {
    let detail = r.statusText;
    try { detail = (await r.json()).detail || detail; } catch (e) {}
    throw new Error(detail);
  }
  const ct = r.headers.get("content-type") || "";
  return ct.includes("json") ? r.json() : r;
}

// ---------- views ----------
function show(view) {
  for (const v of ["authView", "tgView", "driveView"]) $(v).classList.add("hidden");
  $(view).classList.remove("hidden");
  const authed = view !== "authView";
  $("logoutBtn").classList.toggle("hidden", !authed);
  $("userBadge").classList.toggle("hidden", !authed);
  const drive = view === "driveView";
  $("storageSelect").classList.toggle("hidden", !drive);
  $("newStorageBtn").classList.toggle("hidden", !drive);
}

// ---------- auth ----------
$("toggleAuth").onclick = (e) => {
  e.preventDefault();
  REGISTER_MODE = !REGISTER_MODE;
  $("authTitle").textContent = REGISTER_MODE ? "Create account" : "Sign in";
  $("authSubmit").textContent = REGISTER_MODE ? "Create" : "Sign in";
};
$("authSubmit").onclick = async () => {
  $("authMsg").textContent = "";
  const username = $("authUser").value.trim(), password = $("authPass").value;
  if (!username || !password) return;
  try {
    const ep = REGISTER_MODE ? "/api/auth/register" : "/api/auth/login";
    const res = await api(ep, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    TOKEN = res.access_token; localStorage.setItem("tgv_token", TOKEN);
    await boot();
  } catch (e) { $("authMsg").textContent = e.message; }
};
$("logoutBtn").onclick = () => { localStorage.removeItem("tgv_token"); TOKEN = null; show("authView"); };

// ---------- telegram link ----------
let LOGIN_TOKEN = null;
$("tgSendCode").onclick = async () => {
  $("tgMsg").textContent = "";
  try {
    const res = await api("/api/auth/telegram/start", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        api_id: parseInt($("tgApiId").value), api_hash: $("tgApiHash").value.trim(),
        phone: $("tgPhone").value.trim(),
      }),
    });
    LOGIN_TOKEN = res.login_token;
    $("tgStep1").classList.add("hidden"); $("tgStep2").classList.remove("hidden");
    toast("Code sent on Telegram");
  } catch (e) { $("tgMsg").textContent = e.message; }
};
$("tgVerify").onclick = async () => {
  $("tgMsg").textContent = "";
  try {
    await api("/api/auth/telegram/verify", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        login_token: LOGIN_TOKEN, code: $("tgCode").value.trim(),
        password: $("tgPwd").value || null,
      }),
    });
    toast("Telegram linked!"); await boot();
  } catch (e) { $("tgMsg").textContent = e.message; }
};

// ---------- storages ----------
$("newStorageBtn").onclick = async () => {
  const name = prompt("Storage name (a new private channel will be created):", "TgVault");
  if (!name) return;
  try {
    await api("/api/storages", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, channel_id: null, is_default: STORAGES.length === 0 }),
    });
    await loadStorages(); toast("Storage created");
  } catch (e) { toast(e.message); }
};
$("storageSelect").onchange = () => {
  CUR_STORAGE = parseInt($("storageSelect").value); loadFiles();
};
async function loadStorages() {
  STORAGES = await api("/api/storages");
  const sel = $("storageSelect"); sel.innerHTML = "";
  for (const s of STORAGES) {
    const o = document.createElement("option");
    o.value = s.id; o.textContent = s.name; sel.appendChild(o);
  }
  if (STORAGES.length) {
    CUR_STORAGE = STORAGES[0].id; sel.value = CUR_STORAGE; await loadFiles();
  } else {
    $("fileRows").innerHTML = ""; $("emptyMsg").classList.remove("hidden");
    toast("Create a storage to begin");
  }
}

// ---------- files ----------
$("revalidateBtn").onclick = async () => {
  if (!CUR_STORAGE) return;
  toast("Revalidating…");
  const r = await api(`/api/storages/${CUR_STORAGE}/revalidate`, { method: "POST" });
  toast(`Index: +${r.added} -${r.removed} (${r.total})`); loadFiles();
};
$("searchBox").oninput = debounce(() => loadFiles($("searchBox").value.trim()), 300);
function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }

async function loadFiles(q = "") {
  if (!CUR_STORAGE) return;
  const qs = q ? `?q=${encodeURIComponent(q)}` : "";
  const files = await api(`/api/storages/${CUR_STORAGE}/files${qs}`);
  const tb = $("fileRows"); tb.innerHTML = "";
  $("emptyMsg").classList.toggle("hidden", files.length > 0);
  for (const f of files) {
    const tr = document.createElement("tr");
    const isMedia = (f.mime_type || "").startsWith("video") || (f.mime_type || "").startsWith("audio")
      || /\.(mp4|mkv|webm|mov|mp3|m4a|flac|ogg)$/i.test(f.name);
    tr.innerHTML = `<td>${escapeHtml(f.name)}</td><td>${fmtSize(f.size)}</td>
      <td>${f.mime_type || "—"}</td>
      <td class="row-actions">
        ${isMedia ? `<button data-act="play">▶</button>` : ""}
        <button data-act="dl" class="ghost">⬇</button>
        <button data-act="share" class="ghost">🔗</button>
        <button data-act="del" class="ghost">🗑</button>
      </td>`;
    tr.querySelector('[data-act="dl"]').onclick = () => downloadFile(f);
    tr.querySelector('[data-act="del"]').onclick = () => delFile(f);
    tr.querySelector('[data-act="share"]').onclick = () => shareFile(f);
    if (isMedia) tr.querySelector('[data-act="play"]').onclick = () => playFile(f);
    tb.appendChild(tr);
  }
}
function escapeHtml(s){return s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}

$("fileInput").onchange = async (e) => {
  const pw = $("encPw").value;
  for (const file of e.target.files) await uploadOne(file, pw);
  e.target.value = ""; loadFiles();
};
function uploadOne(file, pw) {
  return new Promise((resolve) => {
    const fd = new FormData(); fd.append("file", file);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/storages/${CUR_STORAGE}/files`);
    xhr.setRequestHeader("Authorization", "Bearer " + TOKEN);
    if (pw) xhr.setRequestHeader("X-Encryption-Password", pw);
    const bar = document.createElement("div"); bar.className = "prog";
    const inner = document.createElement("div"); bar.appendChild(inner);
    const label = document.createElement("div"); label.className = "muted";
    label.textContent = "Uploading " + file.name;
    $("uploadProgress").append(label, bar);
    xhr.upload.onprogress = (ev) => { if (ev.lengthComputable) inner.style.width = (ev.loaded / ev.total * 100) + "%"; };
    xhr.onload = () => {
      label.remove(); bar.remove();
      if (xhr.status >= 200 && xhr.status < 300) toast(file.name + " uploaded");
      else toast("Upload failed: " + file.name);
      resolve();
    };
    xhr.onerror = () => { label.remove(); bar.remove(); toast("Upload error"); resolve(); };
    xhr.send(fd);
  });
}
async function downloadFile(f) {
  const pw = $("encPw").value;
  const r = await fetch(`/api/storages/${CUR_STORAGE}/files/${f.id}/download`, {
    headers: { Authorization: "Bearer " + TOKEN, ...(pw ? { "X-Encryption-Password": pw } : {}) },
  });
  if (!r.ok) return toast("Download failed");
  const blob = await r.blob(); const url = URL.createObjectURL(blob);
  const a = document.createElement("a"); a.href = url; a.download = f.name; a.click();
  URL.revokeObjectURL(url);
}
async function delFile(f) {
  if (!confirm("Delete " + f.name + "?")) return;
  await api(`/api/storages/${CUR_STORAGE}/files/${f.id}`, { method: "DELETE" });
  toast("Deleted"); loadFiles();
}
async function shareFile(f) {
  const mins = prompt("Expires in minutes (blank = never):", "60");
  const body = { file_id: f.id };
  if (mins) body.expires_in_minutes = parseInt(mins);
  const s = await api("/api/shares", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  await navigator.clipboard.writeText(s.url).catch(() => {});
  toast("Share link copied: " + s.url, 5000);
}
// Streaming player: the <video> src needs the auth token. We fetch the stream
// with a header by routing through a Blob is not seekable, so we pass the token
// via a short-lived query is avoided; instead we use the public share trick for
// media is overkill — here we set src to the stream endpoint and rely on the
// browser; to carry auth we use a service-less approach: object URL for small,
// otherwise open player with token in a one-time header via fetch+MediaSource.
function playFile(f) {
  const pw = $("encPw").value;
  const modal = $("playerModal"); const video = $("player");
  modal.classList.remove("hidden");
  // Use MediaSource-free approach: stream via fetch into a blob for playback.
  // For large media, the stream endpoint supports Range, but <video> can't send
  // auth headers, so we download progressively into a blob URL.
  toast("Buffering…");
  const headers = { Authorization: "Bearer " + TOKEN };
  if (pw) headers["X-Encryption-Password"] = pw;
  fetch(`/api/storages/${CUR_STORAGE}/files/${f.id}/stream`, { headers })
    .then((r) => r.blob())
    .then((b) => { video.src = URL.createObjectURL(b); video.play(); })
    .catch(() => toast("Playback failed"));
}
$("closePlayer").onclick = () => {
  $("playerModal").classList.add("hidden");
  $("player").pause(); $("player").src = "";
};

// ---------- boot ----------
async function boot() {
  if (!TOKEN) return show("authView");
  let me;
  try { me = await api("/api/auth/me"); }
  catch (e) { localStorage.removeItem("tgv_token"); TOKEN = null; return show("authView"); }
  $("userBadge").textContent = me.username;
  if (!me.telegram_linked) return show("tgView");
  show("driveView");
  await loadStorages();
}
boot();
