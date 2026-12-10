/* Riwayat: ringkasan total, saring per metode, daftar sesi dikelompokkan per hari. */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const all = FB.sessions();

  $("#count").innerHTML = `${all.length} sesi<span class="desktop-only"> tercatat</span>`;

  const totalMin = all.reduce((s, x) => s + x.minutes, 0);
  const pickups = all.reduce((s, x) => s + x.pickups, 0);
  const longest = Math.max(0, ...all.map((x) => x.minutes));
  const best = all.slice().sort((a, b) => b.score - a.score)[0];
  $("#totals").innerHTML = [
    [FB.dur(totalMin), "Total fokus", ""],
    [`${pickups}×`, "HP diangkat", ""],
    [`${longest} mnt`, '<span class="desktop-only">Sesi terlama</span><span class="mobile-only">Terlama</span>', "low"],
    [best ? `~${Math.round(best.temp.avg)} °C` : "–", "Kondisi terbaik (LLM)", "info"],
  ].map(([v, k, c], i) => `<div class="mini${i === 3 ? " desktop-only" : ""}" style="padding:14px"><div class="v ${c}" style="font-size:1.45rem">${v}</div><div class="k" style="font-size:.95rem">${k}</div></div>`).join("");

  function render(filter) {
    const list = all.filter((s) => filter === "all" || s.method === filter);
    if (!list.length) {
      $("#list").innerHTML = `<div class="card empty mt">${FB.buddyHTML({ face: "idle", size: "sm" })}<b>Belum ada sesi ${FB.esc(FB.METHOD[filter] || "")}</b>` +
        `<p>Mulai sesi baru, nanti ringkasannya muncul di sini.</p><a class="btn btn-primary" href="mulai-sesi.html">Mulai Sesi</a></div>`;
      return;
    }
    const groups = new Map();
    list.forEach((s) => {
      const key = new Date(s.date).toDateString();
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(s);
    });
    let html = "";
    groups.forEach((items, key) => {
      html += `<div class="day-head"><b>${FB.esc(FB.dayLabel(new Date(key)))}</b><span>${items.length} sesi</span></div>`;
      html += items.map((s) => {
        const lv = FB.LEVEL[s.level];
        return `<a class="hist" href="riwayat-detail.html?id=${encodeURIComponent(s.id)}">` +
          `<span class="ic-box round ${s.method === "pomodoro" ? (s.level === "HIGH" ? "high" : "") : "low"}">${FB.icon(s.method === "pomodoro" ? "timer" : "clock")}</span>` +
          `<span class="info"><span class="t">${s.start}<span class="badge-sm gray">${FB.METHOD[s.method]}</span></span>` +
          `<small>${s.minutes} mnt · ${s.pickups}× HP diangkat</small></span>` +
          `<span class="badge-sm ${lv.cls}">${lv.name}</span>${FB.icon("right", "chev")}</a>`;
      }).join("");
    });
    $("#list").innerHTML = html;
  }

  $("#filter").addEventListener("click", (ev) => {
    const b = ev.target.closest("[data-f]");
    if (!b) return;
    document.querySelectorAll("#filter button").forEach((x) => x.classList.toggle("on", x === b));
    render(b.dataset.f);
  });
  render("all");
})();
