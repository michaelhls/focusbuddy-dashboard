/* Ringkasan satu sesi: riwayat-detail.html?id=<id> (GET /api/sessions/{id}) */
FB.onReady(async () => {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const id = new URLSearchParams(location.search).get("id") || "";

  function notFound(title, text) {
    $("#title").textContent = title;
    $("#when").textContent = "Mungkin sudah dihapus atau tautannya salah.";
    $("#content").innerHTML = `<div class="card empty">${FB.buddyHTML({ face: "worried", size: "sm" })}` +
      `<p>${FB.esc(text)}</p><a class="btn btn-primary" href="riwayat.html">Buka Riwayat</a></div>`;
  }

  let s;
  try {
    s = await FB.api.get(`/sessions/${encodeURIComponent(id)}`);
  } catch (err) {
    if (err.code === "session_not_finished") { location.href = "sesi.html"; return; }
    if (err.status === 404 || err.status === 422) notFound("Sesi tidak ditemukan", "Sesi ini tidak ada di riwayat. Pilih sesi lain dari daftar Riwayat.");
    else notFound("Sesi belum bisa dimuat", err.message);
    return;
  }

  const lv = FB.lv(s.level);
  const method = FB.METHOD[s.method];
  const date = new Date(s.date);
  document.title = `Sesi ${method} · FocusBuddy`;
  $("#title").innerHTML = `<span class="desktop-only">Riwayat Sesi · ${method}</span><span class="mobile-only">Ringkasan Sesi · ${method}</span>`;
  $("#when").textContent = `${FB.dayName(date)} · ${s.start} – ${s.end}`;

  const title = { LOW: "Fokus sangat terjaga!", MODERATE: "Kurang Fokus", HIGH: "Banyak gangguan HP" }[s.level] || "Data alat tidak masuk";
  const pomo = s.method === "pomodoro";
  const [f, b] = (s.preset || "25/5").split("/");
  const sub = pomo
    ? `Pomodoro ${f}/${b} menit selama ${s.minutes} menit, selesai dengan ${s.pickups}× HP diangkat.`
    : `Selama ${s.minutes} menit belajar bebas, HP ${s.pickups <= 8 ? "hanya " : ""}diangkat ${s.pickups} kali dengan streak fokus ${s.streak || "–"}.`;
  const chips = pomo
    ? [`Fokus ${s.minutes} mnt`, `${s.cycles}× putaran`, `${s.pickups}× HP diangkat`]
    : [`Durasi ${s.minutes} mnt`, "Fokus Bebas", `${s.pickups}× HP diangkat`];

  const chipsMobile = pomo
    ? [`Durasi ${s.preset} mnt`, `${s.cycles}× putaran`, `${s.pickups}× HP diangkat`]
    : [`Durasi ${s.minutes} mnt`, "Fokus Bebas", `${s.pickups}× HP diangkat`];
  const perMin = s.pickups / Math.max(1, s.minutes);
  const lightLabel = s.light == null ? "" : s.light > 900 ? "Terang sekali" : s.light > 500 ? "Terang" : "Redup";
  const tempLabel = s.temp.avg == null ? "" : s.temp.avg > 27 ? "Hangat" : s.temp.avg >= 24 ? "Nyaman" : "Sejuk";
  const pct = (v) => (v == null ? "–" : `${v}%`);

  // Label jam di bawah grafik pola: dari mulai sampai selesai, 6 titik
  const [h0, m0] = s.start.split(":").map(Number);
  const span = s.minutes;
  const ticks = Array.from({ length: 6 }, (_, i) => {
    const t = h0 * 60 + m0 + Math.round((span * i) / 5);
    return `${String(Math.floor(t / 60) % 24).padStart(2, "0")}:${String(t % 60).padStart(2, "0")}`;
  });

  $("#content").innerHTML =
    `<section class="hero row-sm wrap-sm">` +
    `<div class="hero-top mobile-only full"><span>${pomo ? `Metode Pomodoro · ${s.preset} mnt` : "Fokus Bebas · Tanpa Jeda"}</span><span class="badge-sm ${lv.cls}">${lv.name}</span></div>` +
    FB.buddyHTML({ face: lv.face, text: FB.clock(s.minutes * 60), badge: s.level === "LOW" ? "ok" : s.level ? "warn" : "", size: "sm" }) +
    `<div class="hero-body"><h2>${title}</h2><p>${FB.esc(sub)}</p><div class="chips desktop-only">${chips.map((c) => `<span class="chip">${FB.esc(c)}</span>`).join("")}</div></div>` +
    `<div class="hero-side desktop-only"><span class="badge-sm ${lv.cls}">Distraksi ${lv.name}</span></div>` +
    `<div class="chips mobile-only full">${chipsMobile.map((c) => `<span class="chip">${FB.esc(c)}</span>`).join("")}</div></section>` +

    `<div class="grid g-4 stats-wrap mt">` +
    [
      ["Skor fokus", pct(s.score), `Kategori ${lv.name}`, lv.cls],
      ["Frekuensi HP", `${s.pickups}×`, `${FB.num(perMin, perMin < 0.2 ? 2 : 1)}× per menit`, ""],
      ["Rata-rata suhu", `${FB.num(s.temp.avg)} °C`, `${FB.num(s.temp.min)} – ${FB.num(s.temp.max)} °C`, ""],
      ["Kelembapan", pct(s.humidity), `Cahaya ${s.light ?? "–"} lux`, ""],
    ].map(([k, v, sub2, c]) => `<div class="stat"><div class="k">${k}</div><div class="v">${v}</div><div class="s ${c}">${FB.esc(sub2)}</div></div>`).join("") +
    `</div>` +

    `<div class="detail-grid mt-lg"><div class="col stack">` +
    `<section class="card o-lap"><div class="title-ic" style="margin-bottom:10px"><span class="ic-box">${FB.icon("sparkles")}</span><h3 class="card-title lg">Laporan lingkungan</h3></div>` +
    `<p class="card-sub" style="font-size:.9rem">${FB.esc(s.report)}</p>` +
    `<div class="env-grid">` +
    [["Lokasi", s.location, ""], ["Cahaya", `${s.light ?? "–"} lux`, lightLabel], ["Suhu", `${FB.num(s.temp.avg)} °C`, tempLabel], ["Total Gerakan", `${s.motion ?? "–"}×`, "Gerak"]]
      .map(([k, v, e]) => `<div class="env"><small>${k}</small><b>${FB.esc(v)}</b>${e ? `<em>${e}</em>` : ""}</div>`).join("") +
    `</div></section>` +
    `<section class="card o-pola"><div class="card-head" style="flex-wrap:wrap"><div><h3 class="card-title">Pola distraksi sesi</h3>` +
    `<p class="card-sub" style="font-size:.8rem">Intensitas HP (${s.start} – ${s.end}).</p></div>${FB.legend("sm")}</div>` +
    (s.pattern.length
      ? FB.barChart(s.pattern.map((l, i) => ({ h: s.patternHeights[i], level: l })), { spreadLabels: ticks })
      : `<p class="card-sub">Belum ada pola karena alat tidak mengirim data selama sesi ini.</p>`) +
    `</section></div>` +
    `<div class="col"><section class="card o-kej"><h3 class="card-title">Kejadian penting</h3>` +
    `<p class="card-sub" style="font-size:.8rem">Ringkasan momen utama selama sesi ${s.start}.</p>${FB.events(s.events)}</section></div></div>`;
});
