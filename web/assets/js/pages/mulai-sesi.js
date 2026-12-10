/* Mulai Sesi: pilih metode (Pomodoro + durasi + target siklus, atau Fokus Bebas), lalu mulai.
 * Belum ada backend: sesi aktif disimpan di localStorage ("fb-active") dan dibaca halaman Sesi.
 */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const prefs = FB.prefs();
  const state = { method: prefs.method, preset: prefs.preset, cycles: prefs.cycles };
  const active = FB.active();

  $("#hero").innerHTML =
    FB.buddyHTML({ face: "happy", text: `${FB.data.summary.week.sessions} SESI`, badge: "ok" }) +
    `<div class="hero-body"><h2>Siap mulai belajar?</h2>` +
    `<p class="desktop-only">Kamera lokal memantau meja tanpa menyimpan foto, sementara sensor mencatat suhu, cahaya, dan kelembapan.</p>` +
    `<p class="mobile-only">Letakkan buku di meja dan jauhkan HP dari jangkauan.</p>` +
    `<div class="chips mobile-only"><span class="chip low">Kamera siap</span><span class="chip">Sensor aktif</span></div></div>` +
    `<div class="hero-side desktop-only"><span class="chip low">Kamera siap</span><span class="chip">Sensor aktif</span></div>`;

  const e = FB.data.env;
  $("#env-text").textContent = `${FB.num(e.temp)} °C · Kelembapan ${e.humidity}% · Cahaya ${e.lightLabel.toLowerCase()}`;
  $("#env-badge").textContent = e.status;

  const buzzer = $("#buzzer");
  buzzer.checked = prefs.buzzer;

  function render() {
    document.querySelectorAll(".method").forEach((m) => {
      const on = m.dataset.method === state.method;
      m.classList.toggle("on", on);
      m.setAttribute("aria-checked", on);
      m.querySelector(".pick").textContent = on ? "Dipilih" : "Pilih";
    });
    document.querySelectorAll(".preset").forEach((p) => p.classList.toggle("on", state.method === "pomodoro" && p.dataset.p === state.preset));
    document.querySelectorAll("#cycles button").forEach((b) => b.classList.toggle("on", +b.dataset.c === state.cycles));
  }

  document.querySelectorAll(".method").forEach((m) => {
    const pick = () => { state.method = m.dataset.method; render(); };
    m.addEventListener("click", pick);
    m.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pick(); } });
  });
  $("#presets").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-p]");
    if (b) { state.preset = b.dataset.p; state.method = "pomodoro"; ev.stopPropagation(); render(); }
  });
  $("#cycles").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-c]");
    if (b) { state.cycles = +b.dataset.c; state.method = "pomodoro"; ev.stopPropagation(); render(); }
  });
  render();

  const start = $("#start");
  if (active) {
    start.innerHTML = `${FB.icon("video")}Lanjutkan sesi yang sedang berjalan`;
    start.addEventListener("click", () => { location.href = "sesi.html"; });
    FB.toast("Masih ada sesi berjalan. Akhiri dulu sebelum mulai sesi baru.");
    return;
  }
  start.innerHTML = `${FB.icon("playFill")}Mulai Sesi`;
  start.addEventListener("click", () => {
    // Pilihan terakhir jadi metode bawaan (tampil di Akun)
    FB.store.set("prefs", Object.assign(FB.store.get("prefs", {}), {
      method: state.method, preset: state.preset, cycles: state.cycles, buzzer: buzzer.checked,
    }));
    FB.store.set("active", {
      method: state.method,
      preset: state.preset,
      cycles: state.cycles,
      buzzer: buzzer.checked,
      startedAt: Date.now(),
      pausedAt: null,
      pausedTotal: 0,
    });
    location.href = "sesi.html";
  });
})();
