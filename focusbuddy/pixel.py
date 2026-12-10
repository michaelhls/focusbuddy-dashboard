"""Wajah buddy & angka pixel untuk layar OLED 128x64.

Satu sumber gambar untuk dua tempat:
- dashboard  -> web/assets/js/buddy.js (salinan wajah yang sama, ubah keduanya bersamaan)
- firmware   -> tools/export_oled_bitmaps.py  (array C untuk Adafruit drawBitmap / U8g2)

Wajah digambar di grid logis 32x11, lalu diperbesar 4x menjadi 128x44 piksel.
Baris 44-63 dipakai untuk countdown.
"""

from __future__ import annotations

OLED_W, OLED_H = 128, 64
FACE_COLS, FACE_ROWS, FACE_SCALE = 32, 11, 4  # 32*4 = 128, 11*4 = 44
FACE_H = FACE_ROWS * FACE_SCALE

Point = tuple[int, int]  # (row, col) di grid logis 32x11


def _mirror(points: list[Point]) -> list[Point]:
    return points + [(r, FACE_COLS - 1 - c) for r, c in points]


# Setiap wajah = kumpulan titik logis yang menyala.
FACES: dict[str, list[Point]] = {
    # LOW: mata ^ ^ dan senyum kecil
    "happy": _mirror(
        [(2, 8), (2, 9), (2, 10), (3, 7), (3, 11), (4, 7), (4, 11),
         (7, 13), (8, 14), (8, 15)]
    ),
    # MODERATE: kelopak setengah turun, pupil melirik ke kanan (ke arah HP), mulut datar
    "glance": [
        (2, 6), (2, 7), (2, 8), (2, 9), (2, 10), (3, 9), (3, 10), (4, 9), (4, 10),
        (2, 21), (2, 22), (2, 23), (2, 24), (2, 25), (3, 24), (3, 25), (4, 24), (4, 25),
        (8, 14), (8, 15), (8, 16), (8, 17), (8, 18),
    ],
    # HIGH: alis naik ke tengah, mata penuh, mulut bergelombang
    "worried": _mirror(
        [(1, 6), (1, 7), (0, 8), (0, 9), (0, 10),
         (3, 7), (3, 8), (3, 9), (4, 7), (4, 8), (4, 9),
         (7, 13), (7, 14), (8, 12), (8, 15)]
    ),
    # Sesi selesai: mata ^ ^, mulut terbuka, kilau kecil
    "done": _mirror(
        [(2, 8), (2, 9), (2, 10), (3, 7), (3, 11), (4, 7), (4, 11),
         (6, 12), (6, 13), (6, 14), (6, 15), (7, 12), (8, 13), (9, 14), (9, 15)]
    ) + [(0, 29), (1, 28), (1, 29), (1, 30), (2, 29)],
    # Belum ada sesi: mata terpejam + "z"
    "idle": _mirror([(6, 6), (6, 7), (6, 8), (6, 9), (6, 10), (9, 15)])
    + [(0, 26), (0, 27), (0, 28), (0, 29), (0, 30), (1, 29), (2, 28), (3, 27),
       (4, 26), (4, 27), (4, 28), (4, 29), (4, 30)],
}

# Angka 5x7 (gaya font klasik SSD1306). '#' = nyala.
DIGITS: dict[str, list[str]] = {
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
}
DIGIT_SCALE = 2
DIGIT_GAP = 2  # piksel antar karakter


def blank_frame() -> list[list[bool]]:
    return [[False] * OLED_W for _ in range(OLED_H)]


def draw_face(frame: list[list[bool]], face: str) -> None:
    for r, c in FACES[face]:
        for dy in range(FACE_SCALE):
            for dx in range(FACE_SCALE):
                frame[r * FACE_SCALE + dy][c * FACE_SCALE + dx] = True


def _text_width(text: str) -> int:
    widths = [len(DIGITS[ch][0]) * DIGIT_SCALE for ch in text]
    return sum(widths) + DIGIT_GAP * (len(text) - 1)


def draw_text(frame: list[list[bool]], text: str, y: int) -> None:
    x = (OLED_W - _text_width(text)) // 2
    for ch in text:
        glyph = DIGITS[ch]
        for gy, row in enumerate(glyph):
            for gx, px in enumerate(row):
                if px == "#":
                    for dy in range(DIGIT_SCALE):
                        for dx in range(DIGIT_SCALE):
                            frame[y + gy * DIGIT_SCALE + dy][x + gx * DIGIT_SCALE + dx] = True
        x += len(glyph[0]) * DIGIT_SCALE + DIGIT_GAP


def format_clock(seconds: float | None) -> str:
    if seconds is None:
        return "--:--"
    seconds = max(0, int(round(seconds)))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def blink_points(face: str) -> list[Point]:
    """Wajah yang sama tapi mata terpejam (baris 0-5 diganti garis), untuk animasi kedip."""
    keep = [(r, c) for r, c in FACES[face] if r >= 6]
    lids = [(3, c) for c in range(6, 11)] + [(3, c) for c in range(21, 26)]
    return keep + lids


def compose_screen(face: str, clock: str, *, blink: bool = False) -> list[list[bool]]:
    frame = blank_frame()
    points = blink_points(face) if blink and face in ("happy", "glance", "worried") else FACES[face]
    for r, c in points:
        for dy in range(FACE_SCALE):
            for dx in range(FACE_SCALE):
                frame[r * FACE_SCALE + dy][c * FACE_SCALE + dx] = True
    draw_text(frame, clock, y=FACE_H + 4)
    return frame


def _merged_rects(frame: list[list[bool]]) -> list[tuple[int, int, int, int]]:
    """Gabungkan piksel menyala jadi persegi panjang (x, y, w, h) agar SVG ringan."""
    rects: list[tuple[int, int, int, int]] = []
    open_runs: dict[tuple[int, int], int] = {}  # (x0, x1) -> y awal
    for y in range(OLED_H + 1):
        runs: set[tuple[int, int]] = set()
        if y < OLED_H:
            row, x = frame[y], 0
            while x < OLED_W:
                if row[x]:
                    x0 = x
                    while x < OLED_W and row[x]:
                        x += 1
                    runs.add((x0, x))
                else:
                    x += 1
        for run in list(open_runs):
            if run not in runs:
                y0 = open_runs.pop(run)
                rects.append((run[0], y0, run[1] - run[0], y - y0))
        for run in runs:
            open_runs.setdefault(run, y)
    return rects


def render_screen_svg(
    face: str,
    clock: str,
    *,
    pixel: str = "#DCEBFF",
    bezel: str = "#1B2240",
    glow: bool = False,
) -> str:
    """SVG kembaran layar OLED: piksel menyala di atas hitam pekat, dalam bingkai modul.

    glow=True menambah pendar tipis di sekitar piksel (efek "minimal glow" untuk mode gelap).
    """
    pad = 7
    w, h = OLED_W + pad * 2, OLED_H + pad * 2
    rects = "".join(
        f'<rect x="{x + pad}" y="{y + pad}" width="{rw}" height="{rh}"/>'
        for x, y, rw, rh in _merged_rects(compose_screen(face, clock))
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w * 3}" height="{h * 3}" shape-rendering="crispEdges">'
        + (
            '<defs><filter id="glow" x="-10%" y="-10%" width="120%" height="120%">'
            '<feGaussianBlur stdDeviation="0.9" result="b"/>'
            '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>'
            "</filter></defs>"
            if glow else ""
        )
        + f'<rect width="{w}" height="{h}" rx="6" fill="{bezel}"/>'
        f'<rect x="{pad - 1}" y="{pad - 1}" width="{OLED_W + 2}" height="{OLED_H + 2}" rx="1.5" fill="#000"/>'
        f'<g fill="{pixel}"{" filter=\"url(#glow)\"" if glow else ""}>{rects}</g></svg>'
    )


def face_bitmap_bytes(face: str) -> bytes:
    """Bitmap 128x44, per baris 16 byte, MSB = piksel paling kiri (format Adafruit drawBitmap)."""
    frame = blank_frame()
    draw_face(frame, face)
    out = bytearray()
    for y in range(FACE_H):
        for xb in range(0, OLED_W, 8):
            byte = 0
            for bit in range(8):
                if frame[y][xb + bit]:
                    byte |= 0x80 >> bit
            out.append(byte)
    return bytes(out)


def ascii_preview(face: str) -> str:
    grid = [["." for _ in range(FACE_COLS)] for _ in range(FACE_ROWS)]
    for r, c in FACES[face]:
        grid[r][c] = "#"
    return "\n".join("".join(row) for row in grid)
