/* Akun: profil, perangkat, preferensi (disimpan lokal dulu), keluar. */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const user = FB.user();
  const dev = FB.data.device;
  const sessions = FB.sessions();
  const prefs = FB.prefs();

  $("#avatar").textContent = (user.name || "?").trim().charAt(0).toUpperCase();
  $("#name").textContent = user.name;
  $("#email").textContent = user.email;

  const totalMin = sessions.reduce((s, x) => s + x.minutes, 0);
  const avgScore = sessions.length ? Math.round(sessions.reduce((s, x) => s + x.score, 0) / sessions.length) : 0;
  $("#user-stats").innerHTML = [[sessions.length, "Total sesi"], [FB.dur(totalMin), "Total fokus"], [`${avgScore}%`, "Rata-rata skor"]]
    .map(([v, k]) => `<div class="mini"><div class="v">${v}</div><div class="k">${k}</div></div>`).join("");

  $("#device").innerHTML =
    `<div class="row"><div><b>${FB.esc(dev.name)}</b><small>${dev.online ? "Terhubung" : "Terputus"} · Firmware ${FB.esc(dev.firmware)}</small></div>` +
    `<span class="badge-sm ${dev.online ? "low" : "high"}" style="font-size:.8rem;padding:4px 12px">${dev.online ? "Online" : "Offline"}</span></div>` +
    `<div class="row"><div><b>Privasi kamera lokal</b><small>Gambar diproses di alat dan tidak disimpan</small></div>` +
    `<span style="color:var(--low-text)" title="Aman">${FB.icon("shield")}</span></div>`;

  const methodText = prefs.method === "pomodoro"
    ? `Pomodoro · ${prefs.preset} mnt · ${prefs.cycles}× putaran`
    : "Fokus Bebas · tanpa batas siklus";
  $("#method-text").textContent = methodText;

  [["#pref-buzzer", "buzzer", "Peringatan buzzer"], ["#pref-daily", "daily", "Ringkasan harian"]].forEach(([sel, key, label]) => {
    const el = $(sel);
    el.checked = prefs[key];
    el.addEventListener("change", () => {
      FB.store.set("prefs", Object.assign(FB.store.get("prefs", {}), { [key]: el.checked }));
      FB.toast(`${label} ${el.checked ? "dinyalakan" : "dimatikan"}.`);
    });
  });

  document.querySelectorAll(".logout").forEach((b) => {
    b.innerHTML = FB.icon("logout") + "Keluar dari Akun";
    b.addEventListener("click", FB.logout);
  });
})();
