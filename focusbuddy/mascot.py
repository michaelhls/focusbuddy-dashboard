"""Buddy, maskot FocusBuddy: modul OLED SSD1306 yang jadi karakter.

Detail yang diambil dari modul aslinya:
- PCB biru dengan 4 lubang baut  -> badan
- 4 pin header (VCC GND SCL SDA)  -> "rambut"
- layar 128x64                     -> wajah + countdown (piksel 1:1, sama dengan OLED di alat)

Animasi melayang/bergoyang diatur lewat CSS di container pembungkusnya (lihat app.py),
jadi tidak ikut restart walaupun gambar ini diperbarui tiap detik.
"""

from __future__ import annotations

from .pixel import OLED_H, OLED_W, _merged_rects, compose_screen

PCB = "#2F5FD8"
PCB_DARK = "#2349B0"
GOLD = "#F2C14E"
SCREEN_X, SCREEN_Y = 46, 58  # posisi layar 128x64 di dalam viewBox


def _sparkle(x: float, y: float, r: float, color: str) -> str:
    return (
        f'<path d="M{x} {y - r} Q{x} {y} {x + r} {y} Q{x} {y} {x} {y + r} '
        f'Q{x} {y} {x - r} {y} Q{x} {y} {x} {y - r}Z" fill="{color}"/>'
    )


def _extras(mood: str) -> str:
    if mood == "LOW":
        return _sparkle(18, 44, 9, "#FFC93C") + _sparkle(204, 30, 7, "#FFC93C") + _sparkle(212, 66, 4, "#7BE0C3")
    if mood == "MODERATE":
        # gelembung kecil berisi HP: Buddy melihat HP muncul sesekali
        return (
            '<circle cx="200" cy="34" r="16" fill="#FFFFFF" stroke="#C98F00" stroke-width="2.5"/>'
            '<rect x="194" y="24" width="12" height="20" rx="2.5" fill="#C98F00"/>'
            '<rect x="196" y="27" width="8" height="12" rx="1" fill="#FFF3CC"/>'
        )
    if mood == "HIGH":
        return (
            # tetes keringat + gelembung HP merah
            '<path d="M24 62 Q16 76 24 80 Q32 76 24 62Z" fill="#7CC8FF"/>'
            '<circle cx="200" cy="34" r="16" fill="#FFFFFF" stroke="#D2393B" stroke-width="2.5"/>'
            '<rect x="194" y="24" width="12" height="20" rx="2.5" fill="#D2393B"/>'
            '<rect x="196" y="27" width="8" height="12" rx="1" fill="#FFE3EA"/>'
        )
    if mood == "done":
        bits = [(16, 40, "#FF7AA2", 20), (34, 18, "#FFC93C", -15), (190, 20, "#7BE0C3", 30),
                (208, 52, "#7A5CF0", -25), (22, 76, "#2B8BE6", 10), (200, 86, "#FF9F43", 40)]
        return "".join(
            f'<rect x="{x}" y="{y}" width="8" height="5" rx="1.5" fill="{c}" transform="rotate({a} {x + 4} {y + 2})"/>'
            for x, y, c, a in bits
        )
    return ""


def render_mascot_svg(
    face: str,
    clock: str,
    *,
    mood: str,
    blink: bool = False,
    pixel: str = "#DCEBFF",
    glow: bool = False,
) -> str:
    rects = "".join(
        f'<rect x="{x + SCREEN_X}" y="{y + SCREEN_Y}" width="{w}" height="{h}"/>'
        for x, y, w, h in _merged_rects(compose_screen(face, clock, blink=blink))
    )
    glow_def = (
        '<filter id="g" x="-10%" y="-10%" width="120%" height="120%">'
        '<feGaussianBlur stdDeviation="0.9" result="b"/>'
        '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        if glow else ""
    )
    pins = "".join(
        f'<rect x="{x}" y="12" width="6" height="22" rx="3" fill="{GOLD}"/>' for x in (86, 100, 114, 128)
    )
    holes = "".join(
        f'<circle cx="{cx}" cy="{cy}" r="5.5" fill="#E9F0FF" stroke="{GOLD}" stroke-width="2.5"/>'
        for cx, cy in ((44, 47), (176, 47), (44, 139), (176, 139))
    )
    # pensil kuning dipegang tangan kanan (digambar di depan badan)
    pencil = (
        '<g transform="rotate(22 210 78)">'
        '<rect x="204" y="44" width="12" height="9" rx="2.5" fill="#FF8FB1"/>'
        '<rect x="204" y="51" width="12" height="36" rx="2" fill="#FFC93C" stroke="#E0A800" stroke-width="1.5"/>'
        '<path d="M204 87 L216 87 L210 99 Z" fill="#F6D7A7"/>'
        '<path d="M207.5 93 L212.5 93 L210 99 Z" fill="#2B2B3A"/>'
        "</g>"
        f'<circle cx="206" cy="88" r="7" fill="{PCB_DARK}"/>'
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4 0 236 200" width="472" height="400">'
        f"<defs>{glow_def}</defs>"
        '<ellipse cx="110" cy="190" rx="54" ry="7" fill="#000" opacity="0.12"/>'
        # kaki & tangan
        f'<rect x="68" y="148" width="24" height="30" rx="10" fill="{PCB_DARK}"/>'
        f'<rect x="128" y="148" width="24" height="30" rx="10" fill="{PCB_DARK}"/>'
        f'<path d="M32 104 Q14 112 14 130" stroke="{PCB_DARK}" stroke-width="10" fill="none" stroke-linecap="round"/>'
        f'<path d="M188 104 Q204 100 206 88" stroke="{PCB_DARK}" stroke-width="10" fill="none" stroke-linecap="round"/>'
        # pin header + badan PCB
        + '<rect x="80" y="28" width="60" height="10" rx="3" fill="#1B1F33"/>'
        + pins
        + f'<rect x="28" y="34" width="164" height="122" rx="20" fill="{PCB}" stroke="{PCB_DARK}" stroke-width="3"/>'
        + holes
        + pencil
        # pipi
        + '<ellipse cx="66" cy="142" rx="9" ry="5" fill="#FF8FB1" opacity="0.9"/>'
        + '<ellipse cx="154" cy="142" rx="9" ry="5" fill="#FF8FB1" opacity="0.9"/>'
        # layar
        + f'<rect x="{SCREEN_X - 5}" y="{SCREEN_Y - 5}" width="{OLED_W + 10}" height="{OLED_H + 10}" rx="5" fill="#07080D"/>'
        + f'<g fill="{pixel}"{" filter=\"url(#g)\"" if glow else ""} shape-rendering="crispEdges">{rects}</g>'
        + _extras(mood)
        + "</svg>"
    )

