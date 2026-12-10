/* Sesi berjalan.
 *
 * Belum ada backend/MQTT, jadi semua kejadian & sensor DISIMULASIKAN di browser:
 * - kejadian HP (terlihat, diangkat, kembali) dibuat dari angka acak ber-seed waktu mulai sesi,
 *   jadi hasilnya sama walaupun halaman di-refresh;
 * - sensor = gelombang halus di sekitar FB.data.sensorsStart.
 * Nanti tinggal ganti fungsi phoneEvents() dan sensorAt() dengan data dari focusbuddy/prediction & focusbuddy/sensor.
 *
 * Tiga tampilan:
 *   pomodoro  sesi dari Mulai Sesi dengan metode Pomodoro (ada siklus + rekomendasi ruang)
 *   bebas     sesi dari Mulai Sesi dengan Fokus Bebas (rekomendasi ruang, tanpa siklus)
 *   contoh    belum ada sesi: contoh sesi yang dimulai dari alat (kejadian di kolom kiri)
 */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const { data } = FB;

  let act = FB.active();
  const demo = !act;
  if (demo) act = { method: "contoh", startedAt: Date.now() - 263000, pausedAt: null, pausedTotal: 0, durationMin: 54 };
  const mode = act.method;
  const [focusMin, breakMin] = (act.preset || "25/5").split("/").map(Number);

  // ---------------------------------------------------------------- Simulasi
  function rng(seed) {
    return () => {
      seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
      let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // Jadwal kejadian HP selama 4 jam ke depan: [detik, jenis]
  const schedule = (() => {
    const r = rng(act.startedAt % 2147483647);
    const out = [];
    let t = 25 + r() * 35;
    while (t < 4 * 3600) {
      out.push([t, "seen"]);
      if (r() < 0.75) {
        const lift = t + 5 + r() * 15;
        out.push([lift, "lift"]);
        t = lift + 10 + r() * 30;
        out.push([t, "back"]);
      } else {
        t += 8 + r() * 12;
        out.push([t, "gone"]);
      }
      t += 35 + r() * 110;
    }
    return out;
  })();
  const EVENT_TEXT = { seen: "HP mulai terlihat", lift: "HP diangkat dari tempatnya", back: "HP kembali ke tempatnya", gone: "HP tidak terlihat lagi" };

  const phase = act.startedAt % 1000;
  function sensorAt(i) {
    const s = data.sensorsStart;
    return {
      light: s.light + 80 * Math.sin(i / 2.3 + phase) + 30 * Math.sin(i / 0.9),
      temperature: s.temperature + 0.45 * Math.sin(i / 3.1 + phase) - 0.15 * Math.cos(i / 1.3),
      humidity: s.humidity + 3 * Math.sin(i / 4 + phase) + 1.2 * Math.sin(i / 1.7),
      motion: Math.max(0, Math.round(2 + 2.2 * Math.sin(i * 1.7 + phase) + 1.4 * Math.cos(i * 0.6))),
    };
  }

  function elapsed() {
    const now = act.pausedAt || Date.now();
    return Math.max(0, (now - act.startedAt - act.pausedTotal) / 1000);
  }

  function snapshot(e) {
    const past = schedule.filter(([t]) => t <= e);
    const lifts = past.filter(([, k]) => k === "lift");
    const recent = past.filter(([t, k]) => t > e - 300 && (k === "lift" || k === "seen"));
    const score = recent.reduce((s, [, k]) => s + (k === "lift" ? 1 : 0.5), 0);
    const level = score < 1 ? "LOW" : score < 3 ? "MODERATE" : "HIGH";
    const last = past[past.length - 1];
    const phoneVisible = !!last && (last[1] === "seen" || last[1] === "lift");
    const lastLift = lifts[lifts.length - 1];
    return { past, lifts: lifts.length, level, phoneVisible, streak: e - (lastLift ? lastLift[0] : 0), recentLifts: recent.filter(([, k]) => k === "lift").length };
  }

  function pomodoro(e) {
    const len = (focusMin + breakMin) * 60;
    const idx = Math.floor(e / len);
    const within = e % len;
    const inFocus = within < focusMin * 60;
    return {
      idx, done: idx >= act.cycles, inFocus,
      left: inFocus ? focusMin * 60 - within : len - within,
    };
  }

  // ---------------------------------------------------------------- Tampilan statis per mode
  const subtitle = {
    pomodoro: "", // diisi tiap detik (putaran berubah)
    bebas: "Fokus bebas",
    contoh: "Contoh tampilan · yang sedang terjadi di meja belajar",
  };
  $("#subtitle").textContent = subtitle[mode];
  if (mode === "contoh") $("#events-left").hidden = false;
  else { $("#events-bottom").hidden = false; $("#rec-card").hidden = false; }
  if (mode === "pomodoro") { $("#cycle-d").hidden = false; $("#cycle-m").hidden = false; }
  $("#legend-d").innerHTML = FB.legend("sm");
  $("#legend-m").innerHTML = FB.legend("sm");
  $("#recheck").innerHTML = FB.icon("refresh") + $("#recheck").textContent;

  // ---------------------------------------------------------------- Render
  const cache = {};
  const setHTML = (sel, html) => {
    if (cache[sel] === html) return false;
    cache[sel] = html;
    document.querySelectorAll(sel).forEach((el) => { el.innerHTML = html; });
    return true;
  };

  function sensorSeries(e) {
    const i = Math.floor(e / 20);
    return Array.from({ length: 12 }, (_, k) => sensorAt(i - 11 + k));
  }

  const SENSOR_DEF = [
    ["light", "Cahaya", (v) => FB.num(v, 0), [2600, 2500, 2400, 2300], "line", 0],
    ["temperature", "Suhu", (v) => `${FB.num(v)} °C`, [29, 28, 27], "line", 1],
    ["humidity", "Kelembapan", (v) => `${FB.num(v, 0)}%`, [80, 75, 70, 65], "line", 0],
    ["motion", "Gerakan", (v) => FB.num(v, 0), [6, 3, 0], "bar", 0],
  ];

  function recommendations(cur) {
    const t = data.target;
    const out = [];
    if (cur.temperature > t.tempMax)
      out.push(["thermo", `Suhu ${FB.num(cur.temperature)} °C · Target analisis ~${t.tempIdeal} °C`, "Turunkan suhu AC atau nyalakan kipas agar ruang lebih sejuk."]);
    if (cur.humidity > t.humMax || cur.humidity < t.humMin)
      out.push(["drop", `Kelembapan ${FB.num(cur.humidity, 0)}% · Target ${t.humMin}–${t.humMax}%`, cur.humidity > t.humMax ? "Buka ventilasi atau jendela supaya kamar tidak pengap." : "Udara terlalu kering. Taruh segelas air atau matikan AC sebentar."]);
    if (cur.light > t.lightMax)
      out.push(["sun", `Cahaya ${FB.num(cur.light, 0)} · Target analisis redup`, "Redupkan lampu utama agar sesuai pola fokus terbaikmu."]);
    return out;
  }

  function renderRecs(e) {
    const cur = sensorAt(Math.floor(e / 20));
    const recs = recommendations(cur);
    $("#rec-badge").textContent = recs.length ? `${recs.length} perlu atur` : "Sudah sesuai";
    $("#rec-badge").className = "badge-sm " + (recs.length ? "mod" : "low");
    $("#rec-lead").textContent = recs.length ? "Kondisi saat ini belum sesuai:" : "Kondisi saat ini sudah sesuai.";
    $("#recs").innerHTML = recs.length
      ? recs.map(([ic, b, s]) => `<div class="rec">${FB.icon(ic)}<div><b>${FB.esc(b)}</b><span>${FB.esc(s)}</span></div></div>`).join("")
      : `<div class="rec ok">${FB.icon("check")}<div><b>Ruang belajar nyaman</b><span>Pertahankan suhu, cahaya, dan kelembapan seperti sekarang.</span></div></div>`;
  }

  function render() {
    const e = elapsed();
    const snap = snapshot(e);
    const lv = FB.LEVEL[snap.level];
    const paused = !!act.pausedAt;

    // Hero
    let title = paused ? "Sesi sedang dijeda" : "Sesi sedang berjalan";
    let sub, screen, face = lv.face;
    if (mode === "pomodoro") {
      const p = pomodoro(e);
      if (p.done) {
        title = "Semua putaran selesai!";
        sub = `${act.cycles} putaran tuntas · tekan Akhiri Sesi untuk menyimpan ringkasan`;
        screen = "00:00"; face = "done";
        $("#subtitle").textContent = `Teknik Pomodoro · ${act.cycles} dari ${act.cycles} putaran selesai`;
      } else {
        sub = `Putaran ${p.idx + 1}/${act.cycles} · ${p.inFocus ? `Fokus ${focusMin}` : `Istirahat ${breakMin}`} mnt · sisa ${FB.clock(p.left)}`;
        screen = FB.clock(p.left);
        if (!p.inFocus && !paused) title = "Waktunya istirahat";
        $("#subtitle").textContent = `Teknik Pomodoro · Putaran ${p.idx + 1} dari ${act.cycles} di meja belajar`;
      }
      const n = act.cycles;
      const cyc =
        `<div class="h"><span>${"Siklus Pomodoro"}</span><span>${Math.min(p.idx + 1, n)}/${n}</span></div>` +
        `<div class="bars" style="--n:${n}">${Array.from({ length: n }, (_, i) => `<i class="${i < p.idx ? "done" : i === p.idx ? "now" : ""}"></i>`).join("")}</div>` +
        `<div class="lbl" style="--n:${n}">${Array.from({ length: n }, (_, i) => `<span class="${i === p.idx ? "now" : ""}">P${i + 1}${i < p.idx ? " ✓" : ""}</span>`).join("")}</div>`;
      setHTML("#cycle-d", cyc);
      setHTML("#cycle-m", cyc.replace("Siklus Pomodoro", "Progres Siklus Pomodoro").replace(/>(\d+)\/(\d+)</, ">$1 dari $2 putaran<"));
    } else if (mode === "bebas") {
      sub = `Sudah berjalan ${FB.clock(e)} · tanpa batas waktu`;
      screen = FB.clock(e);
    } else {
      const left = act.durationMin * 60 - e;
      sub = `Sudah berjalan ${FB.clock(e)} · sisa waktu ${FB.clock(left)} · Kamar belajar`;
      screen = FB.clock(left);
    }
    if (paused) face = "idle";
    $("#hero-title").textContent = title;
    $("#hero-sub").textContent = sub;
    setHTML("#hero-buddy", FB.buddyHTML({ face, text: screen, badge: snap.level === "LOW" && !paused ? "ok" : "warn", size: "sm", float: !paused }));
    $("#pause").innerHTML = paused ? "Lanjutkan" : '<span class="desktop-only">Istirahat</span><span class="mobile-only">Pause</span>';

    // Angka ringkas
    const minis = (cls) => [
      [FB.clock(e), "Berjalan", "info"],
      [FB.clock(snap.streak), cls === "m" ? "Fokus saat ini" : "Fokus", "low"],
      [`${snap.lifts}×`, cls === "m" ? "HP terangkat" : "HP angkat", "mod"],
    ].map(([v, k, c]) => `<div class="mini"${cls === "m" ? ' style="background:var(--inner);min-width:0"' : ""}><div class="v ${c}">${v}</div><div class="k">${k}</div></div>`).join("");
    setHTML("#minis-d", minis("d"));
    setHTML("#minis-m", minis("m"));

    // Tingkat distraksi
    const pill = $("#level-pill");
    pill.className = `pill desktop-only ${lv.cls}`;
    pill.innerHTML = `<i></i>Distraksi ${lv.name}`;
    $("#level-bar").className = `level-bar ${lv.cls}`;
    $("#level-bar").textContent = lv.name;
    $("#level-text").textContent = {
      LOW: "HP jarang muncul di meja dalam 5 menit terakhir. Pertahankan! Gambar dari kamera diproses di alat dan tidak disimpan.",
      MODERATE: "HP sudah beberapa kali muncul di meja dalam 5 menit terakhir. Gambar dari kamera diproses di alat dan tidak disimpan.",
      HIGH: "HP sering diangkat dalam 5 menit terakhir. Coba taruh HP di dok atau di luar jangkauan. Gambar tidak disimpan.",
    }[snap.level];

    // Kamera
    const r = rng(Math.floor(e / 3) + 7);
    const book = Math.round(90 + r() * 6), phone = Math.round(80 + r() * 12);
    $("#cam-book").textContent = `buku ${book}%`;
    $("#cam-phone").textContent = `HP ${phone}%`;
    $("#cam-phone-box").classList.toggle("off", !snap.phoneVisible);
    $("#cam-text-m").textContent = snap.phoneVisible
      ? `HP terlihat di meja (yakin ${phone}%) dan buku (yakin ${book}%). Gambar diproses di alat dan tidak disimpan.`
      : `Hanya buku yang terlihat (yakin ${book}%). Gambar diproses di alat dan tidak disimpan.`;

    // Sensor (berubah tiap 20 detik)
    const series = sensorSeries(e);
    const m = Math.floor(e / 60);
    const x = [`${Math.max(0, m - 4)} mnt`, `${m} mnt`];
    setHTML("#sensors", SENSOR_DEF.map(([key, name, fmt, ticks, type, d]) => {
      const vals = series.map((s) => s[key]);
      const avg = vals.reduce((a, b) => a + b, 0) / vals.length;
      return `<section class="card sensor"><div class="k">${name}</div><div class="v">${fmt(vals[vals.length - 1])}</div>` +
        `<div class="s">Rata-rata 5 menit: ${fmt(avg)}</div>${FB.spark(vals, { type, ticks, x, digits: d })}</section>`;
    }).join(""));

    // Gangguan per menit, 5 menit terakhir
    const first = Math.max(0, m - 4);
    const buckets = [];
    for (let k = first; k <= m; k++) {
      const n = snap.past.filter(([t, kind]) => t >= k * 60 && t < (k + 1) * 60 && (kind === "seen" || kind === "lift")).length;
      buckets.push({ h: 18 + Math.min(n, 4) * 18, level: n === 0 ? "LOW" : n === 1 ? "MODERATE" : "HIGH", label: FB.clock(k * 60) });
    }
    setHTML("#gangguan", FB.barChart(buckets));

    // Kejadian
    const evs = snap.past.slice().reverse().slice(0, 8).map(([t, k]) => [FB.clock(t), EVENT_TEXT[k], "INFO"]);
    evs.push(["00:00", mode === "contoh" ? "Sesi dimulai dari tombol di alat" : `Sesi ${FB.METHOD[mode]} dimulai`, "INFO"]);
    const before = cache[".events-box"];
    setHTML(".events-box", FB.events(evs.slice(0, 8), before !== undefined));

    if (cache.recAt !== Math.floor(e / 20)) { cache.recAt = Math.floor(e / 20); if (mode !== "contoh") renderRecs(e); }
  }

  // ---------------------------------------------------------------- Aksi
  $("#pause").addEventListener("click", () => {
    if (act.pausedAt) { act.pausedTotal += Date.now() - act.pausedAt; act.pausedAt = null; FB.toast("Sesi dilanjutkan. Semangat!"); }
    else { act.pausedAt = Date.now(); FB.toast("Sesi dijeda. Waktu berhenti dihitung."); }
    if (!demo) FB.store.set("active", act);
    render();
  });

  $("#recheck").addEventListener("click", () => {
    renderRecs(elapsed());
    FB.toast("Kondisi ruang sudah dicek ulang.");
  });

  $("#end").addEventListener("click", () => {
    if (demo) {
      FB.toast("Ini contoh tampilan. Mulai sesimu sendiri dulu, ya.");
      setTimeout(() => { location.href = "mulai-sesi.html"; }, 900);
      return;
    }
    if (!confirm("Akhiri sesi sekarang? Ringkasannya akan disimpan di Riwayat.")) return;
    const summary = summarize(elapsed());
    FB.store.set("history", [summary].concat(FB.store.get("history", [])));
    FB.store.del("active");
    location.href = `riwayat-detail.html?id=${encodeURIComponent(summary.id)}`;
  });

  // Ringkasan sesi untuk Riwayat (bentuk sama dengan FB.data.sessions)
  function summarize(e) {
    const snap = snapshot(e);
    const minutes = Math.max(1, Math.round(e / 60));
    const perMin = snap.lifts / minutes;
    const level = perMin < 0.25 ? "LOW" : perMin < 0.6 ? "MODERATE" : "HIGH";
    const score = Math.max(35, Math.min(98, Math.round(100 - perMin * 45 - (snap.past.length - snap.lifts) * 0.3)));
    const samples = Array.from({ length: Math.max(1, Math.min(200, Math.floor(e / 20) + 1)) }, (_, i) => sensorAt(i));
    const avg = (k) => samples.reduce((s, x) => s + x[k], 0) / samples.length;
    const temps = samples.map((s) => s.temperature);
    const wall = (t) => {
      const d = new Date(act.startedAt + act.pausedTotal + t * 1000);
      return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
    };

    const nBuckets = Math.min(11, Math.max(3, minutes));
    const size = e / nBuckets;
    const pattern = [], heights = [];
    for (let b = 0; b < nBuckets; b++) {
      const n = snap.past.filter(([t, k]) => t >= b * size && t < (b + 1) * size && (k === "lift" || k === "seen")).length;
      const rate = n / Math.max(size / 60, 1);
      pattern.push(rate < 0.4 ? "LOW" : rate < 1 ? "MODERATE" : "HIGH");
      heights.push(Math.min(90, 24 + rate * 40));
    }

    let best = 0, prev = 0;
    snap.past.filter(([, k]) => k === "lift").forEach(([t]) => { best = Math.max(best, t - prev); prev = t; });
    best = Math.max(best, e - prev);

    const firstLift = snap.past.find(([, k]) => k === "lift");
    const events = [[wall(0), `Sesi ${FB.METHOD[mode]} dimulai · buku terdeteksi di meja`, "LOW"]];
    if (firstLift) events.push([wall(firstLift[0]), "HP pertama kali diangkat dari tempatnya", "MODERATE"]);
    if (snap.lifts >= 3) events.push([wall(e * 0.6), `Total HP diangkat ${snap.lifts}× selama sesi`, "HIGH"]);
    events.push([wall(e), `Sesi diakhiri pengguna · streak terbaik ${FB.clock(best)}`, "INFO"]);

    const cur = sensorAt(Math.floor(e / 20));
    const recs = recommendations(cur);
    const end = new Date(act.startedAt + act.pausedTotal + e * 1000);
    return {
      id: "u" + Date.now(),
      date: new Date(act.startedAt).toISOString(),
      start: wall(0), end: `${String(end.getHours()).padStart(2, "0")}:${String(end.getMinutes()).padStart(2, "0")}`,
      method: mode, preset: act.preset, cycles: mode === "pomodoro" ? Math.min(act.cycles, pomodoro(e).idx + 1) : undefined,
      minutes, pickups: snap.lifts, level, score, location: "Kamar", streak: FB.clock(best),
      temp: { avg: avg("temperature"), min: Math.min(...temps), max: Math.max(...temps) },
      humidity: Math.round(avg("humidity")), light: Math.round(avg("light")), motion: samples.reduce((s, x) => s + x.motion, 0),
      report: recs.length
        ? `Selama sesi, ${recs.map((r) => { const t = r[1].split(" · ")[0]; return t.charAt(0).toLowerCase() + t.slice(1); }).join(", ")} belum sesuai target. ${recs[0][2]}`
        : "Kondisi ruang sudah sesuai pola fokus terbaikmu. Pertahankan.",
      pattern, patternHeights: heights, events,
    };
  }

  render();
  setInterval(render, 1000);
})();
