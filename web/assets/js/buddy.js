/* Buddy, maskot FocusBuddy: modul OLED SSD1306 yang jadi karakter.
 *
 * Port langsung dari focusbuddy/mascot.py + focusbuddy/pixel.py, jadi wajahnya sama persis
 * dengan OLED di alat. Bedanya: layar di sini juga bisa menulis huruf (HALO, SIAP, 12 SESI),
 * bukan cuma angka countdown.
 *
 * Pakai:  FB.buddy({ face: "happy", text: "25:00", mood: "none" })  -> string <svg>
 */
(function () {
  "use strict";

  const OLED_W = 128, OLED_H = 64;
  const FACE_COLS = 32, FACE_SCALE = 4, FACE_H = 44;
  const PCB = "#2F5FD8", PCB_DARK = "#2349B0", GOLD = "#F2C14E";
  const SCREEN_X = 46, SCREEN_Y = 58;

  const mirror = (pts) => pts.concat(pts.map(([r, c]) => [r, FACE_COLS - 1 - c]));

  // Setiap wajah = kumpulan titik logis (baris, kolom) di grid 32x11. Sama dengan FACES di pixel.py.
  const FACES = {
    happy: mirror([[2, 8], [2, 9], [2, 10], [3, 7], [3, 11], [4, 7], [4, 11], [7, 13], [8, 14], [8, 15]]),
    glance: [
      [2, 6], [2, 7], [2, 8], [2, 9], [2, 10], [3, 9], [3, 10], [4, 9], [4, 10],
      [2, 21], [2, 22], [2, 23], [2, 24], [2, 25], [3, 24], [3, 25], [4, 24], [4, 25],
      [8, 14], [8, 15], [8, 16], [8, 17], [8, 18],
    ],
    worried: mirror([[1, 6], [1, 7], [0, 8], [0, 9], [0, 10], [3, 7], [3, 8], [3, 9], [4, 7], [4, 8], [4, 9],
      [7, 13], [7, 14], [8, 12], [8, 15]]),
    done: mirror([[2, 8], [2, 9], [2, 10], [3, 7], [3, 11], [4, 7], [4, 11],
      [6, 12], [6, 13], [6, 14], [6, 15], [7, 12], [8, 13], [9, 14], [9, 15]])
      .concat([[0, 29], [1, 28], [1, 29], [1, 30], [2, 29]]),
    idle: mirror([[6, 6], [6, 7], [6, 8], [6, 9], [6, 10], [9, 15]])
      .concat([[0, 26], [0, 27], [0, 28], [0, 29], [0, 30], [1, 29], [2, 28], [3, 27],
        [4, 26], [4, 27], [4, 28], [4, 29], [4, 30]]),
  };

  // Huruf 5x7 gaya font klasik SSD1306. Angka sama dengan DIGITS di pixel.py.
  const GLYPHS = {
    "0": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": ["..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."],
    ":": [".", ".", "#", ".", "#", ".", "."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
    A: [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    B: ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    E: ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    H: ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    I: ["###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
    L: ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    O: [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    P: ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    R: ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    S: [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    U: ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
  };
  const DIGIT_SCALE = 2, DIGIT_GAP = 2;

  function compose(face, text) {
    const frame = Array.from({ length: OLED_H }, () => new Array(OLED_W).fill(false));
    for (const [r, c] of FACES[face] || FACES.happy) {
      for (let dy = 0; dy < FACE_SCALE; dy++)
        for (let dx = 0; dx < FACE_SCALE; dx++) frame[r * FACE_SCALE + dy][c * FACE_SCALE + dx] = true;
    }
    const chars = String(text || "").toUpperCase().split("").filter((ch) => GLYPHS[ch]);
    if (chars.length) {
      const width = chars.reduce((s, ch) => s + GLYPHS[ch][0].length * DIGIT_SCALE, 0) + DIGIT_GAP * (chars.length - 1);
      let x = Math.max(0, Math.floor((OLED_W - width) / 2));
      const y = FACE_H + 4;
      for (const ch of chars) {
        const g = GLYPHS[ch];
        g.forEach((row, gy) => {
          [...row].forEach((px, gx) => {
            if (px !== "#") return;
            for (let dy = 0; dy < DIGIT_SCALE; dy++)
              for (let dx = 0; dx < DIGIT_SCALE; dx++) {
                const xx = x + gx * DIGIT_SCALE + dx;
                if (xx < OLED_W) frame[y + gy * DIGIT_SCALE + dy][xx] = true;
              }
          });
        });
        x += g[0].length * DIGIT_SCALE + DIGIT_GAP;
      }
    }
    return frame;
  }

  // Gabungkan piksel menyala per baris jadi persegi panjang supaya SVG ringan.
  function rects(frame) {
    let out = "";
    frame.forEach((row, y) => {
      let x = 0;
      while (x < OLED_W) {
        if (!row[x]) { x++; continue; }
        const x0 = x;
        while (x < OLED_W && row[x]) x++;
        out += `<rect x="${x0 + SCREEN_X}" y="${y + SCREEN_Y}" width="${x - x0}" height="1"/>`;
      }
    });
    return out;
  }

  function sparkle(x, y, r, color) {
    return `<path d="M${x} ${y - r} Q${x} ${y} ${x + r} ${y} Q${x} ${y} ${x} ${y + r} Q${x} ${y} ${x - r} ${y} Q${x} ${y} ${x} ${y - r}Z" fill="${color}"/>`;
  }

  function extras(mood) {
    if (mood === "LOW") return sparkle(18, 44, 9, "#FFC93C") + sparkle(204, 30, 7, "#FFC93C") + sparkle(212, 66, 4, "#7BE0C3");
    if (mood === "HIGH") return '<path d="M24 62 Q16 76 24 80 Q32 76 24 62Z" fill="#7CC8FF"/>';
    return "";
  }

  function buddy({ face = "happy", text = "", mood = "none", pixel = "#DCEBFF" } = {}) {
    const pins = [86, 100, 114, 128].map((x) => `<rect x="${x}" y="12" width="6" height="22" rx="3" fill="${GOLD}"/>`).join("");
    const holes = [[44, 47], [176, 47], [44, 139], [176, 139]]
      .map(([cx, cy]) => `<circle cx="${cx}" cy="${cy}" r="5.5" fill="#E9F0FF" stroke="${GOLD}" stroke-width="2.5"/>`).join("");
    const pencil =
      '<g transform="rotate(22 210 78)">' +
      '<rect x="204" y="44" width="12" height="9" rx="2.5" fill="#FF8FB1"/>' +
      '<rect x="204" y="51" width="12" height="36" rx="2" fill="#FFC93C" stroke="#E0A800" stroke-width="1.5"/>' +
      '<path d="M204 87 L216 87 L210 99 Z" fill="#F6D7A7"/>' +
      '<path d="M207.5 93 L212.5 93 L210 99 Z" fill="#2B2B3A"/>' +
      "</g>" +
      `<circle cx="206" cy="88" r="7" fill="${PCB_DARK}"/>`;
    return (
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="4 8 228 186" role="img" aria-label="Buddy">' +
      '<ellipse cx="110" cy="188" rx="54" ry="6" fill="#2F5FD8" opacity="0.16"/>' +
      `<rect x="68" y="148" width="24" height="30" rx="10" fill="${PCB_DARK}"/>` +
      `<rect x="128" y="148" width="24" height="30" rx="10" fill="${PCB_DARK}"/>` +
      `<path d="M32 104 Q14 112 14 130" stroke="${PCB_DARK}" stroke-width="10" fill="none" stroke-linecap="round"/>` +
      `<path d="M188 104 Q204 100 206 88" stroke="${PCB_DARK}" stroke-width="10" fill="none" stroke-linecap="round"/>` +
      '<rect x="80" y="28" width="60" height="10" rx="3" fill="#1B1F33"/>' + pins +
      `<rect x="28" y="34" width="164" height="122" rx="20" fill="${PCB}" stroke="${PCB_DARK}" stroke-width="3"/>` +
      holes + pencil +
      '<ellipse cx="66" cy="142" rx="9" ry="5" fill="#FF8FB1" opacity="0.9"/>' +
      '<ellipse cx="154" cy="142" rx="9" ry="5" fill="#FF8FB1" opacity="0.9"/>' +
      `<rect x="${SCREEN_X - 5}" y="${SCREEN_Y - 5}" width="${OLED_W + 10}" height="${OLED_H + 10}" rx="5" fill="#07080D"/>` +
      `<g fill="${pixel}" shape-rendering="crispEdges">${rects(compose(face, text))}</g>` +
      extras(mood) +
      "</svg>"
    );
  }

  window.FB = window.FB || {};
  window.FB.buddy = buddy;
})();
