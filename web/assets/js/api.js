/* Sambungan ke backend (folder backend/, FastAPI). Semua data halaman diambil lewat sini.
 *
 * Alamat API:
 * - web dibuka dari backend (Docker atau uvicorn, http://localhost:8000/): alamat yang sama;
 * - web dibuka dari folder repo lewat server lain (mis. Laragon .../web/): port 8000 di host yang sama;
 * - bisa ditimpa lewat localStorage "fb-api", mis. "http://192.168.1.5:8000".
 * Token masuk disimpan di localStorage "fb-token". Dimuat sebelum app.js; FB.store baru dipakai saat fungsi dipanggil.
 */
(function () {
  "use strict";
  const FB = (window.FB = window.FB || {});

  function base() {
    const saved = FB.store.get("api");
    if (saved) return String(saved).replace(/\/+$/, "");
    if (location.protocol === "file:") return "http://localhost:8000";
    if (/\/web\//.test(location.pathname)) return `${location.protocol}//${location.hostname}:8000`;
    return "";
  }

  class ApiError extends Error {
    constructor(status, code, message, errors) {
      super(message);
      this.status = status;
      this.code = code;
      this.errors = errors || [];
    }
  }

  function offlineMessage() {
    const where = base() || location.origin;
    return `Server FocusBuddy di ${where} belum menyala. Jalankan "docker compose up -d" di folder proyek, lalu muat ulang halaman ini.`;
  }

  async function request(method, path, body) {
    const token = FB.store.get("token");
    const headers = { Accept: "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    let res;
    try {
      res = await fetch(`${base()}/api${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    } catch (e) {
      throw new ApiError(0, "offline", offlineMessage());
    }
    if (res.status === 204) return null;
    let data = null;
    try { data = await res.json(); } catch (e) { /* bukan JSON */ }
    if (!res.ok) {
      const message = (data && data.detail) || `Server sedang bermasalah (kode ${res.status}). Tunggu sebentar, lalu coba lagi.`;
      // Token habis atau dicabut: kembali ke halaman masuk, lalu ke halaman ini lagi setelah masuk.
      if (res.status === 401 && token && !path.startsWith("/auth/")) FB.api.toLogin();
      throw new ApiError(res.status, (data && data.code) || `http_${res.status}`, message, data && data.errors);
    }
    return data;
  }

  FB.api = {
    ApiError,
    base,
    get: (path) => request("GET", path),
    post: (path, body) => request("POST", path, body),
    patch: (path, body) => request("PATCH", path, body),
    del: (path) => request("DELETE", path),

    loggedIn: () => !!FB.store.get("token"),
    signIn(res) {
      FB.store.set("token", res.accessToken);
      ["user", "active", "history", "prefs"].forEach((k) => FB.store.del(k)); // sisa versi tanpa backend
    },
    signOut: () => FB.store.del("token"),
    toLogin() {
      FB.store.del("token");
      const here = location.pathname.split("/").pop() + location.search;
      location.href = `masuk.html?next=${encodeURIComponent(here)}`;
    },

    /** Aliran data langsung (WebSocket /api/live/ws). Menyambung ulang sendiri kalau putus.
     *  onMessage({type, data, at}); onStatus(true) saat tersambung, onStatus(false) saat putus. */
    live(onMessage, onStatus) {
      let ws = null;
      let stopped = false;
      let wait = 1000;
      let timer = null;
      const url = () => (base() || location.origin).replace(/^http/, "ws") + "/api/live/ws";
      function connect() {
        ws = new WebSocket(url());
        ws.onopen = () => ws.send(JSON.stringify({ type: "auth", token: FB.store.get("token") }));
        ws.onmessage = (e) => {
          let msg;
          try { msg = JSON.parse(e.data); } catch (err) { return; }
          if (msg.type === "snapshot") {
            wait = 1000;
            if (onStatus) onStatus(true);
          }
          onMessage(msg);
        };
        ws.onclose = (e) => {
          if (stopped) return;
          if (e.code === 1008) { FB.api.toLogin(); return; } // token ditolak
          if (onStatus) onStatus(false);
          timer = setTimeout(connect, wait);
          wait = Math.min(wait * 2, 10000);
        };
      }
      connect();
      return {
        close() {
          stopped = true;
          clearTimeout(timer);
          if (ws) ws.close();
        },
      };
    },
  };
})();
