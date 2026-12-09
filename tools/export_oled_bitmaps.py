"""Ekspor wajah buddy ke header C untuk ESP32 (Adafruit SSD1306 / GFX).

    python tools/export_oled_bitmaps.py            # -> firmware/faces_oled.h

Di sketch Arduino:
    #include "faces_oled.h"
    display.clearDisplay();
    display.drawBitmap(0, 0, FACE_HAPPY, FACE_W, FACE_H, SSD1306_WHITE);
    display.setTextSize(2);                 // countdown di bawah wajah
    display.setCursor(34, 48);
    display.print("24:59");
    display.display();
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from focusbuddy.pixel import FACE_H, FACES, OLED_W, ascii_preview, face_bitmap_bytes  # noqa: E402

OUT = ROOT / "firmware" / "faces_oled.h"


def main() -> None:
    lines = [
        "// Dibuat otomatis oleh tools/export_oled_bitmaps.py. Jangan edit manual:",
        "// ubah gambar di focusbuddy/pixel.py lalu jalankan ulang script ini.",
        "// Format: 1 bit per piksel, per baris 16 byte, MSB = piksel kiri (Adafruit drawBitmap).",
        "#pragma once",
        "#include <Arduino.h>",
        "",
        f"#define FACE_W {OLED_W}",
        f"#define FACE_H {FACE_H}",
        "",
    ]
    for name in FACES:
        data = face_bitmap_bytes(name)
        lines.append(f"// {name}")
        lines += [f"//   {row}" for row in ascii_preview(name).splitlines()]
        lines.append(f"const uint8_t FACE_{name.upper()}[] PROGMEM = {{")
        for i in range(0, len(data), 16):
            lines.append("  " + ", ".join(f"0x{b:02X}" for b in data[i:i + 16]) + ",")
        lines.append("};")
        lines.append("")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(FACES)} wajah -> {OUT}")


if __name__ == "__main__":
    main()
