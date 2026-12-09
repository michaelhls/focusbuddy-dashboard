"""Potongan HTML kecil untuk dashboard (dirender lewat st.html).

Aturan main supaya animasi tidak terulang tiap detik:
- Satu potongan = satu st.html. Streamlit tidak menyentuh DOM kalau isinya sama dengan rerun sebelumnya,
  jadi animasi masuk hanya jalan saat isinya benar-benar berubah.
- Karena itu angka yang berubah tiap detik (jam, umur pesan) dipisah dari potongan yang beranimasi.
Semua teks lewat html.escape. Kelas CSS-nya ada di focusbuddy/theme.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape


def headline(text: str, sub: str) -> str:
    """Judul hero yang naik kata per kata (jeda maksimal 240 ms), lalu kalimat di bawahnya."""
    words = " ".join(
        f'<span class="w"><span style="--i:{min(i, 6)}">{escape(w)}</span></span>'
        for i, w in enumerate(text.split())
    )
    return f'<h2 class="fb-h">{words}</h2><p class="fb-sub">{escape(sub)}</p>'


def lead(text: str) -> str:
    return f'<p class="fb-lead">{escape(text)}</p>'


def pill(text: str, state: str, live: bool = False) -> str:
    cls = f"fb-pill {state}" + (" live" if live else "")
    return f'<span class="{cls}" role="status"><i aria-hidden="true"></i>{escape(text)}</span>'


def small_text(text: str) -> str:
    return f'<span class="fb-time">{escape(text)}</span>'


def chips(items: list[tuple[str, bool | None]]) -> str:
    """Chip info di hero. on=True memberi titik biru, on=False titik abu, None tanpa titik."""
    out = []
    for text, on in items:
        dot = "" if on is None else f'<i class="{"on" if on else ""}" aria-hidden="true"></i>'
        out.append(f'<span class="fb-chip">{dot}{escape(text)}</span>')
    return f'<div class="fb-chips">{"".join(out)}</div>'


def value(text: str, *, roll: bool = True, dot: str | None = None) -> str:
    """Angka besar kartu. roll=True: angka menggulung masuk setiap kali nilainya berubah."""
    d = f'<i style="background:{dot}" aria-hidden="true"></i>' if dot else ""
    return f'<div class="fb-val">{d}<span class="{"roll" if roll else ""}">{escape(text)}</span></div>'


def note(text: str) -> str:
    return f'<p class="fb-note">{escape(text)}</p>'


def bars(rows: list[tuple[str, str, float, float, str]]) -> str:
    """Batang keyakinan: (nama, warna, nilai sebelumnya 0-1, nilai sekarang 0-1, teks persen)."""
    cells = []
    for name, color, frm, to, txt in rows:
        cells.append(
            f'<span class="n">{escape(name)}</span>'
            f'<span class="t"><i style="--from:{frm:.3f};--to:{to:.3f};background:{color}"></i></span>'
            f'<span class="v">{escape(txt)}</span>'
        )
    return f'<div class="fb-bars">{"".join(cells)}</div>'


@dataclass
class Node:
    name: str
    sub: str
    state: str  # ok | info | warn | down | idle
    badge: str


def flow(cols: list[list[Node]], links: list[bool], label: str) -> str:
    """Diagram alur data. Kolom berisi satu atau dua simpul; garis menyala membawa denyut data."""
    parts = []
    for i, col in enumerate(cols):
        nodes = "".join(
            f'<div class="fb-node {n.state}"><b>{escape(n.name)}</b><small>{escape(n.sub)}</small>'
            f"<em>{escape(n.badge)}</em></div>"
            for n in col
        )
        parts.append(f'<div class="fb-col">{nodes}</div>')
        if i < len(links):
            on = " on" if links[i] else ""
            parts.append(f'<div class="fb-link{on}" style="--k:{i}" aria-hidden="true"><i></i></div>')
    return f'<div class="fb-flow" role="img" aria-label="{escape(label)}"><div class="fb-flow-in">{"".join(parts)}</div></div>'


def device_list(items: list[tuple[str, str]]) -> str:
    li = "".join(f"<li><b>{escape(name)}</b>: {escape(detail)}</li>" for name, detail in items)
    return f'<ul class="fb-devs">{li}</ul>'


def events(items: list[tuple[str, str, str]]) -> str:
    """Daftar kejadian, terbaru di atas. Baris pertama masuk dengan animasi saat ada kejadian baru."""
    li = "".join(
        f'<li class="{escape(level)}"><time>{escape(clock)}</time><span>{escape(text)}</span></li>'
        for clock, text, level in items
    )
    return f'<ol class="fb-events">{li}</ol>'


def empty(text: str) -> str:
    return f'<p class="fb-empty">{escape(text)}</p>'
