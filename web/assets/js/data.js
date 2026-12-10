/* Data contoh untuk tampilan. BELUM ada backend.
 *
 * Semua angka di sini dummy. Nanti saat backend siap, ganti isi FB.data dengan hasil fetch API
 * (bentuk objeknya sengaja dibuat sama dengan yang dibutuhkan halaman, jadi halaman tidak perlu diubah).
 * dayOffset: 0 = hari ini, 1 = kemarin, dst. Supaya riwayat selalu terlihat baru saat demo.
 */
(function () {
  "use strict";

  const sessions = [
    {
      id: "s1", dayOffset: 0, start: "09:30", end: "10:00",
      method: "pomodoro", preset: "25/5", cycles: 4, minutes: 25, pickups: 23,
      level: "MODERATE", score: 74, location: "Kamar",
      temp: { avg: 27.4, min: 27.0, max: 28.1 }, humidity: 74, light: 540, motion: 23,
      report: "Fokus stabil di kamar saat cahaya lebih redup dan suhu ~24 °C. Distraksi HP meningkat saat suhu naik ke 28,1 °C.",
      pattern: ["LOW", "LOW", "MODERATE", "MODERATE", "HIGH", "HIGH", "MODERATE", "LOW", "LOW", "MODERATE", "LOW"],
      patternHeights: [26, 26, 52, 58, 82, 76, 50, 26, 26, 46, 26],
      events: [
        ["09:30", "Sesi dimulai · buku terdeteksi di meja", "LOW"],
        ["09:38", "HP pertama kali diangkat dari tempatnya", "MODERATE"],
        ["09:44", "Puncak distraksi · HP diangkat 5× berturut-turut", "HIGH"],
        ["09:49", "Kembali fokus penuh selama 6 menit", "LOW"],
        ["09:55", "Sesi selesai · ringkasan tersimpan", "INFO"],
      ],
    },
    {
      id: "s2", dayOffset: 0, start: "07:00", end: "07:40",
      method: "bebas", minutes: 40, pickups: 6,
      level: "LOW", score: 92, location: "Kamar", streak: "28:10",
      temp: { avg: 26.8, min: 26.5, max: 27.2 }, humidity: 66, light: 580, motion: 6,
      report: "Fokus stabil di kamar saat cahaya lebih redup dan suhu ~24 °C. Distraksi HP meningkat saat suhu naik ke 28,1 °C.",
      pattern: ["LOW", "LOW", "LOW", "MODERATE", "LOW", "LOW", "LOW", "LOW", "MODERATE", "LOW", "LOW"],
      patternHeights: [24, 24, 28, 50, 24, 24, 24, 24, 46, 24, 24],
      events: [
        ["07:00", "Sesi Fokus Bebas dimulai · buku terdeteksi", "LOW"],
        ["07:12", "HP sempat terlihat sebentar lalu diletakkan", "MODERATE"],
        ["07:40", "Sesi diakhiri pengguna · streak terbaik 28:10", "LOW"],
      ],
    },
    {
      id: "s3", dayOffset: 1, start: "19:30", end: "20:00",
      method: "pomodoro", preset: "25/5", cycles: 4, minutes: 25, pickups: 15,
      level: "MODERATE", score: 78, location: "Kamar",
      temp: { avg: 26.9, min: 26.4, max: 27.6 }, humidity: 70, light: 500, motion: 12,
      report: "Ruang cukup nyaman. HP lebih sering diangkat di 10 menit terakhir, coba simpan HP di dok sebelum putaran akhir.",
      pattern: ["LOW", "LOW", "LOW", "MODERATE", "LOW", "MODERATE", "MODERATE", "LOW", "MODERATE", "MODERATE", "LOW"],
      patternHeights: [24, 26, 24, 48, 28, 54, 50, 26, 44, 52, 26],
      events: [
        ["19:30", "Sesi dimulai · buku terdeteksi di meja", "LOW"],
        ["19:41", "HP diangkat dari tempatnya", "MODERATE"],
        ["19:52", "HP diangkat 3× dalam 5 menit", "MODERATE"],
        ["19:55", "Sesi selesai · ringkasan tersimpan", "INFO"],
      ],
    },
    {
      id: "s4", dayOffset: 1, start: "16:00", end: "16:15",
      method: "pomodoro", preset: "15/3", cycles: 2, minutes: 15, pickups: 31,
      level: "HIGH", score: 48, location: "Ruang tamu",
      temp: { avg: 29.1, min: 28.4, max: 29.8 }, humidity: 79, light: 2210, motion: 34,
      report: "Ruang terlalu terang dan panas (29 °C). HP hampir selalu terlihat di meja. Coba pindah ke kamar dan nyalakan kipas.",
      pattern: ["MODERATE", "HIGH", "HIGH", "MODERATE", "HIGH", "HIGH", "HIGH", "MODERATE", "HIGH", "HIGH", "MODERATE"],
      patternHeights: [50, 80, 86, 54, 78, 90, 84, 56, 80, 76, 52],
      events: [
        ["16:00", "Sesi dimulai · HP terlihat di meja", "MODERATE"],
        ["16:03", "Puncak distraksi · HP diangkat 6× berturut-turut", "HIGH"],
        ["16:09", "HP kembali ke tempatnya sebentar", "MODERATE"],
        ["16:15", "Sesi selesai · ringkasan tersimpan", "INFO"],
      ],
    },
    {
      id: "s5", dayOffset: 2, start: "20:15", end: "20:55",
      method: "bebas", minutes: 40, pickups: 8,
      level: "LOW", score: 88, location: "Kamar", streak: "21:40",
      temp: { avg: 24.2, min: 23.8, max: 24.9 }, humidity: 62, light: 460, motion: 9,
      report: "Kondisi terbaikmu: kamar agak redup dan suhu sekitar 24 °C. Pertahankan pengaturan ini.",
      pattern: ["LOW", "LOW", "LOW", "LOW", "MODERATE", "LOW", "LOW", "LOW", "LOW", "MODERATE", "LOW"],
      patternHeights: [24, 26, 24, 24, 46, 24, 26, 24, 24, 44, 24],
      events: [
        ["20:15", "Sesi Fokus Bebas dimulai · buku terdeteksi", "LOW"],
        ["20:36", "HP sempat terlihat sebentar", "MODERATE"],
        ["20:55", "Sesi diakhiri pengguna · streak terbaik 21:40", "LOW"],
      ],
    },
  ];

  window.FB = window.FB || {};
  window.FB.data = {
    user: { name: "Princess", email: "princess@gmail.com", role: "Pelajar" },
    device: { name: "FocusBuddy Desk v2", firmware: "1.4.2", online: true },

    // Ringkasan Beranda per rentang waktu
    summary: {
      today: { sessions: 2, focusMin: 65, avgMin: 32, streak: 5, delta: "+1 dari kemarin", title: "Awal hari yang bagus!",
        text: "Hari ini kamu sudah menyelesaikan 2 sesi belajar dengan rata-rata distraksi rendah." },
      week: { sessions: 12, focusMin: 405, avgMin: 34, streak: 5, delta: "+3 dari minggu lalu", title: "Kebiasaan fokusmu makin baik!",
        text: "Dalam 7 hari terakhir, kamu menyelesaikan 12 sesi belajar dengan rata-rata distraksi rendah." },
      all: { sessions: 31, focusMin: 1090, avgMin: 35, streak: 5, delta: "Sejak 3 minggu lalu", title: "Kamu sudah jauh melangkah!",
        text: "Sejak awal memakai FocusBuddy, kamu menyelesaikan 31 sesi belajar dengan rata-rata distraksi rendah." },
    },
    trend7: [
      { d: "Sen", min: 62, level: "LOW" }, { d: "Sel", min: 48, level: "MODERATE" },
      { d: "Rab", min: 76, level: "LOW" }, { d: "Kam", min: 40, level: "HIGH" },
      { d: "Jum", min: 70, level: "LOW" }, { d: "Sab", min: 56, level: "MODERATE" },
      { d: "Min", min: 80, level: "LOW" },
    ],
    env: { temp: 27.2, humidity: 68, light: 520, lightLabel: "Cukup", status: "Nyaman" },
    insight: {
      text: "{name} lebih fokus belajar saat pencahayaan kamar agak redup dan suhu ruang sekitar 24 °C.",
      tags: ["Cahaya redup · 92%", "Suhu ~24 °C"],
    },
    flow: [
      { name: "File rekaman", sub: "Data contoh, 324 baris" },
      { name: "Model", sub: "Belum ada, warna dari label rekaman" },
      { name: "Dashboard", sub: "Terhubung", dot: true },
    ],
    // Target ruang hasil analisis LLM (dipakai Rekomendasi ruang)
    target: { tempMax: 25, tempIdeal: 24, humMin: 45, humMax: 65, lightMax: 900 },
    // Titik awal sensor untuk simulasi sesi berjalan
    sensorsStart: { light: 2404, temperature: 27.4, humidity: 77, motion: 0 },
    sessions,
  };
})();
