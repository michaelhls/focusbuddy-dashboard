/* Masuk & Daftar.
 * BELUM ada backend: form hanya divalidasi di browser, lalu nama/email disimpan lokal supaya tampil di dashboard.
 * Nanti ganti blok "simpan lalu pindah" dengan panggilan API login/register.
 */
(function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const page = document.body.dataset.auth;

  $("#art-buddy").innerHTML = FB.buddyHTML({ face: "happy", text: page === "masuk" ? "HALO" : "BARU", size: "lg", badge: "ok" });
  $(".auth-feats").innerHTML = [
    ["video", "Kamera Lokal", "Deteksi HP & buku tanpa simpan foto."],
    ["thermo", "Sensor Ruang", "Pantau suhu, cahaya & kelembapan."],
    ["sparkles", "Rekomendasi Ruangan", "Rekomendasi ruangan agar belajar lebih nyaman."],
  ].map(([ic, b, s]) => `<div><span class="ic-box">${FB.icon(ic)}</span><b>${b}</b><small>${s}</small></div>`).join("");
  $("#google").insertAdjacentHTML("afterbegin", FB.google);

  document.querySelectorAll(".eye").forEach((btn) => {
    const input = btn.parentElement.querySelector("input");
    const draw = () => { btn.innerHTML = FB.icon(input.type === "password" ? "eye" : "eyeOff"); };
    draw();
    btn.addEventListener("click", () => {
      input.type = input.type === "password" ? "text" : "password";
      btn.setAttribute("aria-label", input.type === "password" ? "Tampilkan sandi" : "Sembunyikan sandi");
      draw();
    });
  });

  const val = (id) => ($("#" + id) ? $("#" + id).value.trim() : "");
  const rules = {
    name: () => val("name").length >= 2,
    email: () => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val("email")),
    password: () => $("#password").value.length >= 8,
    confirm: () => $("#confirm").value === $("#password").value && $("#confirm").value.length > 0,
  };
  const check = (f) => {
    const field = document.querySelector(`[data-f="${f}"]`);
    const ok = rules[f]();
    field.classList.toggle("bad", !ok);
    return ok;
  };
  document.querySelectorAll("[data-f] input").forEach((input) => {
    input.addEventListener("blur", () => { if (input.value) check(input.closest("[data-f]").dataset.f); });
    input.addEventListener("input", () => input.closest("[data-f]").classList.remove("bad"));
  });

  function enter(user) {
    FB.store.set("user", Object.assign({ role: "Pelajar" }, user));
    location.href = "beranda.html";
  }

  $("#form").addEventListener("submit", (ev) => {
    ev.preventDefault();
    const fields = [...document.querySelectorAll("[data-f]")].map((el) => el.dataset.f);
    const bad = fields.filter((f) => !check(f));
    if (bad.length) {
      document.querySelector(`[data-f="${bad[0]}"] input`).focus();
      return;
    }
    const email = val("email");
    const fromEmail = email.split("@")[0].replace(/[^a-zA-Z]+/g, " ").trim();
    const name = page === "daftar" ? val("name") : (fromEmail ? fromEmail.charAt(0).toUpperCase() + fromEmail.slice(1) : "Pelajar");
    enter({ name, email });
  });

  $("#google").addEventListener("click", () => {
    FB.toast("Login Google disambungkan nanti bersama backend. Sementara pakai akun contoh.");
    setTimeout(() => enter({ name: FB.data.user.name, email: FB.data.user.email }), 900);
  });

  const forgot = $("#forgot");
  if (forgot) forgot.addEventListener("click", (ev) => {
    ev.preventDefault();
    FB.toast("Reset sandi menyusul setelah backend siap.");
  });
})();
