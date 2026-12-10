"""Tema FocusBuddy versi Taste Skill: token warna, kartu, dan semua gerak.

Arah desain (lihat DESIGN.md):
- Jenis halaman "tech" (alat keras + AI). Warna milik tim (biru muda-putih) lewat `start.mjs brand`,
  huruf hasil deal: Sora untuk judul, Figtree untuk teks. Radius "round" karena penggunanya pelajar.
- Kartu nyaris tak terlihat: satu langkah dari latar, garis tipis 1px, tanpa bayangan kabur.
- Hero memakai "lit ground" langit: gradasi radial satu warna, terang dulu, diberi rona mood.

Gerak mengikuti tiga lapis Taste Skill + tambahan untuk halaman tech:
1. Hero masuk sekali: judul naik kata per kata dari balik masker, kalimat di bawahnya menyusul,
   Buddy mengendap dari skala 0,98. Judul hanya berganti saat mood berganti, jadi animasi ini
   sekaligus menandai "ada yang berubah".
2. Lapis hover dan tekan pada tombol (naik 1px, turun 1px dan mengecil 0,985 saat ditekan).
3. Tanda hidup di dalam visual: titik status bercincin 2,4 detik, denyut data di diagram alur
   tiap 3,2 detik, angka KPI menggulung saat nilainya berubah, batang keyakinan tumbuh 0,6 detik.
Semua berhenti saat "Jeda" aktif dan diam total untuk pengguna yang memilih kurangi gerakan.
Tidak ada yang bergerak karena scroll, tidak ada putaran (rotate), tidak ada pantulan berlebih.

CSS hanya menargetkan container ber-key buatan kita (.st-key-*) dan elemen HTML kita sendiri (.fb-*),
ditambah tombol bawaan Streamlit lewat data-testid untuk lapis hover.
"""

from __future__ import annotations

TOKENS = {
    "light": {
        "page": "#F3F8FF", "card": "#FFFFFF", "ink": "#0F2747", "ink2": "rgba(15, 39, 71, 0.80)",
        "muted": "#5E7189", "line": "rgba(15, 39, 71, 0.10)", "line2": "rgba(15, 39, 71, 0.18)",
        "accent": "#1F6FE0", "accent_text": "#1A5FC4", "soft": "#E3EFFD",
        "hero": ("#FFFFFF", "#E8F3FF", "#D6EAFF", "#C4E0FF"), "glow_alpha": 0.20,
        "chip": "rgba(255, 255, 255, 0.72)", "node": "#F6FAFF",
        "highlight": "none",
        "status": {"ok": "#06705F", "info": "#1A5FC4", "warn": "#8A5A00", "down": "#A82A2C", "idle": "#5E7189"},
        "status_bg": {"ok": "#E1F4F0", "info": "#E3EFFD", "warn": "#FBF0D6", "down": "#FBE4E4", "idle": "#EAEFF5"},
        "ring": "#1F6FE0", "track": "#FFFFFF", "spark": "#1F6FE0", "sensor": "#1F6FE0",
    },
    "dark": {
        "page": "#0A1630", "card": "#10223F", "ink": "#EAF3FF", "ink2": "rgba(234, 243, 255, 0.82)",
        "muted": "#9DB0CB", "line": "rgba(234, 243, 255, 0.10)", "line2": "rgba(234, 243, 255, 0.20)",
        "accent": "#6FB6FF", "accent_text": "#8FC3FF", "soft": "#17305A",
        "hero": ("#2C5DAA", "#1F4787", "#173768", "#112A52"), "glow_alpha": 0.42,
        "chip": "rgba(255, 255, 255, 0.10)", "node": "#132A4D",
        "highlight": "inset 0 1px 0 rgba(255, 255, 255, 0.05)",
        "status": {"ok": "#5FDDBD", "info": "#8FC3FF", "warn": "#F2C55C", "down": "#FF8A93", "idle": "#9DB0CB"},
        "status_bg": {"ok": "rgba(20, 163, 138, 0.18)", "info": "rgba(111, 182, 255, 0.16)",
                      "warn": "rgba(201, 148, 16, 0.18)", "down": "rgba(217, 67, 79, 0.18)",
                      "idle": "rgba(234, 243, 255, 0.08)"},
        "ring": "#6FB6FF", "track": "#1B3561", "spark": "#6FB6FF", "sensor": "#6FB6FF",
    },
}

# Rona hero per mood (RGB; alfa dari token mode). Hijau toska, kuning, merah = warna LED di alat.
GLOW = {
    "LOW": "10, 143, 122", "MODERATE": "201, 148, 16", "HIGH": "217, 67, 79",
    "done": "31, 111, 224", "start": "31, 111, 224", "idle": "111, 182, 255", "paused": "111, 182, 255",
}

# Gerak Buddy per mood, ditumpuk di atas gerak melayang. Hanya translate dan scale.
MOOD_MOTION = {
    "LOW": "fb-breathe var(--fb-cycle) ease-in-out infinite",
    "start": "fb-breathe var(--fb-cycle) ease-in-out infinite",
    "MODERATE": "fb-glance var(--fb-cycle) var(--fb-ease) infinite",
    "HIGH": "fb-nudge 1.6s var(--fb-ease) infinite",
    "done": "fb-hop 1.6s var(--fb-ease) infinite",
    "idle": "none",
    "paused": "none",
}


def static_css(mode: str) -> str:
    """CSS yang tetap selama mode tema sama: token, kartu, tipografi, keyframes."""
    t = TOKENS[mode]
    a, b, c, d = t["hero"]
    st = t["status"]
    sb = t["status_bg"]
    return f"""<style>
    /* Syntax ditulis dengan escape CSS (3c dan 3e) karena sanitizer st.html membuang elemen
       style yang memuat tanda kurung sudut mentah. */
    @property --fb-glow {{ syntax: '\\3c color\\3e'; inherits: false; initial-value: rgba(0, 0, 0, 0); }}
    :root {{
        --fb-page: {t['page']}; --fb-card: {t['card']}; --fb-ink: {t['ink']}; --fb-ink2: {t['ink2']};
        --fb-muted: {t['muted']}; --fb-line: {t['line']}; --fb-line2: {t['line2']};
        --fb-accent: {t['accent']}; --fb-accent-text: {t['accent_text']}; --fb-soft: {t['soft']};
        --fb-chip: {t['chip']}; --fb-node: {t['node']};
        --fb-ease: cubic-bezier(.2, .8, .2, 1); --fb-enter: cubic-bezier(.22, 1, .36, 1);
        --fb-cycle: 3.2s;
    }}

    /* Kartu: satu langkah dari latar, garis 1px, tanpa bayangan kabur */
    [class*="st-key-card-"] {{
        background: var(--fb-card);
        border: 1px solid var(--fb-line) !important;
        border-radius: 24px !important;
        box-shadow: {t['highlight']};
        padding: 22px 24px !important;
    }}
    @media (max-width: 640px) {{
        [class*="st-key-card-"] {{ padding: 18px 18px !important; border-radius: 20px !important; }}
        .st-key-mascot {{ max-width: 230px; margin: 0 auto; }}
    }}
    .st-key-dash {{ font-variant-numeric: tabular-nums; }}

    /* Baris kolom ikut menumpuk saat ruangnya sempit (mis. laptop 1024 px dengan sidebar terbuka),
       supaya panel tidak terjepit. Streamlit sendiri baru menumpuk kolom di bawah 640 px. */
    .st-key-row-model, .st-key-row-proba, .st-key-card-hero {{ container-type: inline-size; }}
    @container (max-width: 780px) {{
        .st-key-row-model [data-testid="stHorizontalBlock"], .st-key-row-proba [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
        .st-key-row-model [data-testid="stColumn"], .st-key-row-proba [data-testid="stColumn"] {{
            flex: 1 1 100% !important; width: 100% !important; min-width: 100% !important; }}
    }}
    @container (max-width: 820px) {{
        .st-key-card-hero [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
        .st-key-card-hero [data-testid="stColumn"] {{ flex: 1 1 100% !important; width: 100% !important; min-width: 100% !important; }}
        .st-key-mascot {{ max-width: 230px; margin: 0 auto; }}
    }}

    /* Hero: lit ground langit, rona mood berpindah halus lewat --fb-glow */
    .st-key-card-hero {{
        border-color: transparent !important;
        background:
            radial-gradient(circle at 17% 52%, var(--fb-glow) 0, rgba(0, 0, 0, 0) 40%),
            radial-gradient(ellipse 75% 130% at 17% 50%, {a} 0%, {b} 30%, {c} 62%, {d} 100%);
        transition: --fb-glow .8s var(--fb-ease);
    }}

    /* Tipografi */
    .fb-h {{ font-family: Sora, sans-serif; font-weight: 400; font-size: clamp(1.75rem, 2.5vw, 2.45rem);
             letter-spacing: -0.035em; line-height: 1.1; margin: 0 0 .5rem; color: var(--fb-ink); }}
    .fb-h .w {{ display: inline-block; overflow: hidden; vertical-align: top; padding-bottom: .08em; margin-bottom: -.08em; }}
    .fb-h .w > span {{ display: inline-block; }}
    .fb-sub {{ font-size: 1.06rem; line-height: 1.5; color: var(--fb-ink2); margin: 0; max-width: 46ch; }}
    .fb-lead {{ font-size: .98rem; line-height: 1.5; color: var(--fb-ink2); margin: -.35rem 0 .6rem; max-width: 62ch; }}
    .fb-brand {{ display: flex; align-items: center; gap: 12px; }}
    .fb-brand b {{ font-family: Sora, sans-serif; font-weight: 500; font-size: 1.25rem; letter-spacing: -0.02em; display: block; line-height: 1.2; }}
    .fb-brand span {{ color: var(--fb-ink2); font-size: .95rem; }}

    /* Angka KPI dan sensor */
    [class*="st-key-card-kpi-"], [class*="st-key-card-sensor-"] {{ container-type: inline-size; }}
    .fb-val {{ font-family: Sora, sans-serif; font-weight: 500; font-size: clamp(1.45rem, 14cqi, 2rem); letter-spacing: -0.03em;
               line-height: 1.15; margin: .1rem 0 .15rem; display: flex; align-items: center; gap: 10px; overflow: hidden; }}
    .fb-val > span {{ display: inline-block; }}
    .fb-val i {{ width: 12px; height: 12px; border-radius: 50%; flex: none; }}
    .fb-note {{ color: var(--fb-ink2); font-size: .95rem; line-height: 1.4; margin: 0; min-height: 1.4em; }}

    /* Pil status dan chip */
    .fb-pill {{ display: inline-flex; align-items: center; gap: 8px; height: 32px; padding: 0 12px 0 11px;
                border-radius: 999px; font-weight: 500; font-size: .92rem; white-space: nowrap; }}
    .fb-pill i {{ position: relative; width: 8px; height: 8px; border-radius: 50%; background: currentColor; flex: none; }}
    .fb-pill i::after {{ content: ""; position: absolute; inset: 0; border-radius: 50%; background: currentColor; opacity: 0; }}
    .fb-pill.ok {{ color: {st['ok']}; background: {sb['ok']}; }}
    .fb-pill.info {{ color: {st['info']}; background: {sb['info']}; }}
    .fb-pill.warn {{ color: {st['warn']}; background: {sb['warn']}; }}
    .fb-pill.down {{ color: {st['down']}; background: {sb['down']}; }}
    .fb-pill.idle {{ color: {st['idle']}; background: {sb['idle']}; }}
    .fb-time {{ color: var(--fb-ink2); font-size: .92rem; white-space: nowrap; }}
    .fb-chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 1rem; }}
    .fb-chip {{ display: inline-flex; align-items: center; gap: 8px; height: 32px; padding: 0 12px;
                border-radius: 999px; background: var(--fb-chip); color: var(--fb-ink); font-size: .92rem; white-space: nowrap; }}
    .fb-chip i {{ width: 8px; height: 8px; border-radius: 50%; background: var(--fb-muted); }}
    .fb-chip i.on {{ background: var(--fb-accent); }}

    /* Batang keyakinan per tingkat */
    .fb-bars {{ display: grid; grid-template-columns: auto 1fr 3.2em; gap: 10px 12px; align-items: center; margin-top: .4rem; }}
    .fb-bars .n {{ font-size: .95rem; color: var(--fb-ink); }}
    .fb-bars .v {{ font-size: .95rem; text-align: right; color: var(--fb-ink); }}
    .fb-bars .t {{ height: 10px; border-radius: 999px; background: var(--fb-soft); overflow: hidden; }}
    .fb-bars .t i {{ display: block; height: 100%; transform-origin: left center; transform: scaleX(var(--to)); }}

    /* Diagram alur data */
    .fb-flow {{ container-type: inline-size; }}
    .fb-flow-in {{ display: flex; align-items: stretch; }}
    .fb-col {{ flex: 1 1 0; display: flex; flex-direction: column; justify-content: center; gap: 10px; min-width: 0; }}
    .fb-col > .fb-node:only-child {{ flex: 0 0 auto; }}
    .fb-node {{ flex: 1; border: 1px solid var(--fb-line); border-radius: 16px; background: var(--fb-node);
                padding: 12px 14px; min-width: 0; }}
    .fb-node b {{ display: block; font-weight: 500; font-size: 1rem; line-height: 1.3; }}
    .fb-node small {{ display: block; color: var(--fb-ink2); font-size: .88rem; line-height: 1.35; }}
    .fb-node em {{ display: inline-flex; align-items: center; gap: 6px; font-style: normal; font-size: .85rem;
                   font-weight: 500; margin-top: 8px; }}
    .fb-node em::before {{ content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor; }}
    .fb-node.ok em {{ color: {st['ok']}; }} .fb-node.info em {{ color: {st['info']}; }}
    .fb-node.warn em {{ color: {st['warn']}; }} .fb-node.down em {{ color: {st['down']}; }}
    .fb-node.idle em {{ color: {st['idle']}; }}
    .fb-node.down, .fb-node.idle {{ border-style: dashed; }}
    .fb-link {{ flex: 0 0 48px; position: relative; }}
    .fb-link::before {{ content: ""; position: absolute; left: 0; right: 0; top: calc(50% - 1px); height: 2px;
                        border-radius: 2px; background: var(--fb-line2); }}
    .fb-link.on::before {{ background: color-mix(in srgb, var(--fb-accent) 40%, transparent); }}
    .fb-link i {{ position: absolute; left: 0; top: calc(50% - 4px); width: 100%; height: 8px; opacity: 0; }}
    .fb-link i::before {{ content: ""; position: absolute; left: -4px; top: 0; width: 8px; height: 8px; border-radius: 50%;
                          background: var(--fb-accent); box-shadow: 0 0 0 4px color-mix(in srgb, var(--fb-accent) 22%, transparent); }}
    @container (max-width: 560px) {{
        .fb-flow-in {{ flex-direction: column; }}
        .fb-col {{ flex-direction: row; }}
        .fb-col > .fb-node:only-child {{ flex: 1 1 0; }}
        .fb-link {{ flex: 0 0 30px; }}
        .fb-link::before {{ left: calc(50% - 1px); right: auto; top: 0; bottom: 0; width: 2px; height: auto; }}
        .fb-link i {{ left: calc(50% - 4px); top: 0; width: 8px; height: 100%; }}
        .fb-link i::before {{ left: 0; top: -4px; }}
    }}
    .fb-devs {{ list-style: none; padding: 0 !important; margin: .9rem 0 0 !important; display: flex; flex-wrap: wrap; gap: 6px 20px;
                color: var(--fb-ink2); font-size: .9rem; }}
    .fb-devs b {{ font-weight: 500; color: var(--fb-ink); }}

    /* Kejadian sesi */
    .fb-events {{ list-style: none; margin: 0 !important; padding: 0 !important; }}
    .fb-events li, .fb-devs li {{ margin: 0 !important; padding-left: 0; }}
    .fb-events li {{ display: grid; grid-template-columns: 12px 3.4em 1fr; gap: 10px; align-items: baseline;
                     padding: 9px 0; border-bottom: 1px solid var(--fb-line); font-size: .97rem; }}
    .fb-events li:last-child {{ border-bottom: 0; }}
    .fb-events li::before {{ content: ""; width: 9px; height: 9px; border-radius: 50%; background: var(--fb-muted);
                             transform: translateY(-1px); }}
    .fb-events li.ok::before {{ background: {st['ok']}; }} .fb-events li.warn::before {{ background: {st['down']}; }}
    .fb-events li.info::before {{ background: {st['info']}; }}
    .fb-events time {{ color: var(--fb-ink2); }}
    .fb-empty {{ color: var(--fb-ink2); margin: .2rem 0 0; }}

    /* Lapis hover dan tekan (Taste Skill: naik 1px, tekan turun 1px dan mengecil 0,985) */
    [data-testid^="stBaseButton"] {{ transition: transform 120ms var(--fb-ease), background-color 150ms var(--fb-ease); }}
    @media (hover: hover) and (pointer: fine) {{
        [data-testid^="stBaseButton"]:hover {{ transform: translateY(-1px); transition-duration: 150ms; }}
    }}
    [data-testid^="stBaseButton"]:active {{ transform: translateY(1px) scale(.985); transition-duration: 90ms; }}
    @media (max-width: 640px) {{ [data-testid^="stBaseButton"] {{ min-height: 44px; }} }}

    @media (prefers-reduced-motion: no-preference) {{
        .fb-h .w > span {{ animation: fb-rise 700ms var(--fb-enter) both; animation-delay: calc(var(--i) * 40ms); }}
        .fb-sub {{ animation: fb-up 520ms var(--fb-enter) 360ms both; }}
        .st-key-mascot {{ animation: fb-settle 900ms var(--fb-enter) both, fb-bob var(--fb-cycle) ease-in-out 900ms infinite; }}
        .st-key-mascot-mood {{ transform-origin: 50% 85%; }}
        .fb-val > span.roll {{ animation: fb-roll 700ms var(--fb-enter) both; }}
        .fb-bars .t i {{ animation: fb-level .6s var(--fb-ease) both; }}
        .fb-pill.live i::after {{ animation: fb-ring 2.4s linear infinite; }}
        .fb-link.on i {{ animation: fb-flow var(--fb-cycle) linear infinite; animation-delay: calc(var(--k) * 0.8s); }}
        @container (max-width: 560px) {{ .fb-link.on i {{ animation-name: fb-flow-y; }} }}
        .fb-events li:first-child {{ animation: fb-up 520ms var(--fb-enter) both; }}
    }}
    @keyframes fb-rise {{ from {{ transform: translateY(105%); }} to {{ transform: none; }} }}
    @keyframes fb-up {{ from {{ opacity: 0; transform: translateY(12px); }} to {{ opacity: 1; transform: none; }} }}
    @keyframes fb-settle {{ from {{ transform: scale(.98); opacity: .6; }} to {{ transform: none; opacity: 1; }} }}
    @keyframes fb-roll {{ from {{ transform: translateY(45%); opacity: 0; }} to {{ transform: none; opacity: 1; }} }}
    @keyframes fb-level {{ from {{ transform: scaleX(var(--from)); }} to {{ transform: scaleX(var(--to)); }} }}
    @keyframes fb-ring {{ from {{ transform: scale(1); opacity: .55; }} to {{ transform: scale(3); opacity: 0; }} }}
    @keyframes fb-flow {{
        0% {{ transform: translateX(0); opacity: 0; }} 12% {{ opacity: 1; }}
        70% {{ transform: translateX(100%); opacity: 1; }} 80%, 100% {{ transform: translateX(100%); opacity: 0; }}
    }}
    @keyframes fb-flow-y {{
        0% {{ transform: translateY(0); opacity: 0; }} 12% {{ opacity: 1; }}
        70% {{ transform: translateY(100%); opacity: 1; }} 80%, 100% {{ transform: translateY(100%); opacity: 0; }}
    }}
    @keyframes fb-bob {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-8px); }} }}
    @keyframes fb-breathe {{ 0%, 100% {{ transform: scale(1); }} 50% {{ transform: scale(1.025); }} }}
    @keyframes fb-glance {{ 0%, 62%, 100% {{ transform: translateX(0); }} 20%, 46% {{ transform: translateX(-7px); }} }}
    @keyframes fb-nudge {{
        0%, 32%, 100% {{ transform: translateX(0); }} 6% {{ transform: translateX(-4px); }}
        13% {{ transform: translateX(4px); }} 20% {{ transform: translateX(-3px); }} 26% {{ transform: translateX(2px); }}
    }}
    @keyframes fb-hop {{ 0%, 44%, 100% {{ transform: translateY(0); }} 20% {{ transform: translateY(-12px); }} }}
    </style>"""


def dynamic_css(mode: str, mood: str, level_color: str | None, paused: bool) -> str:
    """CSS kecil yang berubah saat mood, tingkat, atau jeda berubah."""
    t = TOKENS[mode]
    glow = f"rgba({GLOW[mood]}, {t['glow_alpha']})"
    parts = [f"inset 4px 0 0 {level_color}" if level_color else "", "" if t["highlight"] == "none" else t["highlight"]]
    accent = ", ".join(p for p in parts if p) or "none"
    freeze = (
        ".st-key-dash *, .st-key-dash *::before, .st-key-dash *::after "
        "{ animation-play-state: paused !important; }"
        if paused else ""
    )
    return f"""<style>
    .st-key-card-hero {{ --fb-glow: {glow}; }}
    .st-key-card-kpi-level {{ box-shadow: {accent}; }}
    @media (prefers-reduced-motion: no-preference) {{
        .st-key-mascot-mood {{ animation: {MOOD_MOTION[mood]}; }}
    }}
    {freeze}
    </style>"""
