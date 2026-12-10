"""FocusBuddy AI: dashboard sesi belajar untuk pelajar (Streamlit).

Jalankan:  streamlit run app.py
Mode simulasi memutar ulang file rekaman CSV; mode alat membaca broker MQTT lokal.
Mode terang dan gelap: menu ⋮ di kanan atas, pilih Light atau Dark.
"""

from __future__ import annotations

import base64
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from focusbuddy import ui
from focusbuddy.config import (
    CLASS_COLOR,
    CLASS_FACE,
    CLASS_NAME,
    CLASSES,
    DEFAULT_BROKER,
    DEFAULT_PORT,
    FEATURES,
    LABEL_COLUMN,
    LEVEL,
    META_COLUMNS,
    TOPIC_PREDICTION,
    TOPIC_SENSOR,
    TOPIC_VISION,
    WINDOW_S,
)
from focusbuddy.mascot import render_mascot_svg
from focusbuddy.model import DEFAULT_MODEL_PATH, LoadedModel, load_model
from focusbuddy.pixel import format_clock
from focusbuddy.sources import Device, MqttSource, SimulationSource, Snapshot
from focusbuddy.theme import TOKENS, dynamic_css, static_css

APP_DIR = Path(__file__).resolve().parent
DEMO_CSV = APP_DIR / "data" / "demo_synthetic_dev_only.csv"
REQUIRED_COLUMNS = [*META_COLUMNS, LABEL_COLUMN, *FEATURES]
RANGES = {"5 mnt": 300, "15 mnt": 900, "Sesi": None}
RANGE_NAME = {"5 mnt": "5 menit", "15 mnt": "15 menit", "Sesi": "sesi"}
FONT_TEXT, FONT_HEAD = "Figtree", "Sora"

st.set_page_config(page_title="FocusBuddy", page_icon=":material/menu_book:", layout="wide")


@st.cache_data(show_spinner=False)
def buddy_logo_uri() -> str:
    # viewBox dipotong rapat supaya tulisan FocusBuddy bisa menempel di bawah logo
    svg = render_mascot_svg("happy", "", mood="none").replace('viewBox="-4 0 236 200"', 'viewBox="4 8 228 186"', 1)
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


# ---------------------------------------------------------------------------
# Data dan sumber
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def read_csv(raw: bytes) -> pd.DataFrame:
    from io import BytesIO

    return pd.read_csv(BytesIO(raw))


@st.cache_resource(show_spinner=False)
def cached_model(path: str, mtime: float) -> LoadedModel | None:
    return load_model(path)


@st.cache_resource(show_spinner=False)
def mqtt_source(host: str, port: int) -> MqttSource:
    return MqttSource(host, port)


def current_model() -> LoadedModel | None:
    if not DEFAULT_MODEL_PATH.exists():
        return None
    return cached_model(str(DEFAULT_MODEL_PATH), DEFAULT_MODEL_PATH.stat().st_mtime)


with st.sidebar:
    # Logo: Buddy di atas, tulisan FocusBuddy tepat di bawahnya (satu blok supaya rapat).
    # Margin negatif menaikkan logo ke area kosong di samping tombol tutup sidebar («).
    with st.container(key="brand"):
        st.html(
            "<style>.st-key-brand { margin-top: -3.25rem; pointer-events: none; }</style>"
            '<div style="display:flex;flex-direction:column;align-items:center;gap:2px">'
            f'<img src="{buddy_logo_uri()}" alt="" style="width:124px;height:auto;display:block">'
            '<div style="font-family:Sora, sans-serif;font-weight:500;font-size:1.75rem;line-height:1.1;'
            'letter-spacing:-0.03em;color:inherit">Focus<span style="color:#3B82F6">Buddy</span></div></div>'
        )
    st.subheader("Sumber data", anchor=False)
    mode = st.segmented_control(
        "Sumber data",
        ["Simulasi", "Alat"],
        default="Simulasi",
        required=True,
        key="mode",
        label_visibility="collapsed",
        help="Simulasi memutar file rekaman CSV. Alat membaca data langsung dari ESP32 lewat MQTT.",
    )

    if mode == "Simulasi":
        upload = st.file_uploader(
            "File rekaman (CSV)",
            type="csv",
            help="Satu baris berisi data 10 detik. Kosongkan kalau mau pakai data contoh.",
        )
        raw = upload.getvalue() if upload else DEMO_CSV.read_bytes()
        df = read_csv(raw)
        missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            st.error(
                f"CSV-nya belum punya kolom ini: {', '.join(missing)}. "
                "Cocokkan dengan format di README, lalu unggah lagi.",
                icon=":material/error:",
            )
            st.stop()

        df = df.assign(session_id=df["session_id"].astype(str))
        sessions = sorted(df["session_id"].unique())
        session = st.selectbox(
            "Sesi yang diputar",
            [None, *sessions],
            format_func=lambda s: "Semua sesi, berselang-seling" if s is None else f"Sesi {s}",
        )
        speed = st.segmented_control(
            "Kecepatan putar", [1, 5, 20, 60], default=20, required=True, format_func=lambda v: f"{v}×"
        )
        model = current_model()
        sim_key = (hash(raw), session, speed, id(model))
        if st.session_state.get("sim_key") != sim_key:
            st.session_state.sim = SimulationSource(
                df,
                session=session,
                speed=speed,
                model=model,
                synthetic=upload is None,
                source_name=upload.name if upload else "data contoh",
            )
            st.session_state.sim_key = sim_key
        if st.button("Putar ulang rekaman", icon=":material/replay:", width="stretch"):
            st.session_state.sim.restart()
        source = st.session_state.sim
    else:
        host = st.text_input("Alamat broker MQTT", value=DEFAULT_BROKER)
        port = int(st.number_input("Port", value=DEFAULT_PORT, min_value=1, max_value=65535, step=1))
        source = mqtt_source(host, port)
        st.caption(
            f"Dashboard mendengarkan `{TOPIC_SENSOR}`, `{TOPIC_VISION}`, dan `{TOPIC_PREDICTION}`. "
            "Format pesannya ada di README."
        )

    st.divider()
    st.caption(":material/contrast: Mau mode gelap? Klik ⋮ di kanan atas, lalu pilih Dark.")


# ---------------------------------------------------------------------------
# Utilitas
# ---------------------------------------------------------------------------
SENSORS = [
    # kolom, judul, ikon, format nilai, format tooltip, tipe grafik, penjelasan
    ("light", "Cahaya", ":material/light_mode:", lambda v: decimal(v, 0), "%.0f", "line",
     "Bacaan LDR (nilai mentah 0 sampai 4095). Makin besar, makin terang mejanya."),
    ("temperature", "Suhu", ":material/thermostat:", lambda v: f"{decimal(v)} °C", "%.1f °C", "line",
     "Suhu ruangan dari sensor DHT."),
    ("humidity", "Kelembapan", ":material/humidity_percentage:", lambda v: f"{decimal(v, 0)}%", "%.0f%%", "line",
     "Kelembapan udara dari sensor DHT."),
    ("motion", "Gerakan", ":material/directions_run:", lambda v: decimal(v, 0), "%.0f", "bar",
     "Berapa kali sensor PIR menangkap gerakan dalam 10 detik."),
]


def theme_mode() -> str:
    return "dark" if st.context.theme.type == "dark" else "light"


def pct(value) -> str:
    return "–" if value is None or pd.isna(value) else f"{value:.0%}"


def decimal(value, digits: int = 1) -> str:
    return "–" if value is None or pd.isna(value) else f"{value:.{digits}f}".replace(".", ",")


def longest_low_run(labels: pd.Series) -> int:
    best = run = 0
    for label in labels:
        run = run + 1 if label == "LOW" else 0
        best = max(best, run)
    return best


def in_range(df: pd.DataFrame, elapsed: float | None, seconds: int | None) -> pd.DataFrame:
    if seconds is None or elapsed is None or df.empty:
        return df
    return df[df["t_s"] >= elapsed - seconds]


def panel_title(title: str, lead: str | None = None, help: str | None = None) -> None:
    st.markdown(f"#### {title}", help=help)
    if lead:
        st.html(ui.lead(lead))


def remaining_s(snap: Snapshot) -> float | None:
    if snap.duration_s is None or snap.elapsed_s is None:
        return None
    return max(0.0, snap.duration_s - snap.elapsed_s)


def mood_of(snap: Snapshot) -> str:
    if snap.timer_state == "idle":
        return "idle"
    if snap.timer_state == "completed":
        return "done"
    if snap.timer_state == "paused":
        return "paused"
    if snap.windows.empty:
        return "start"
    return snap.windows["label"].iat[-1]


def face_of(mood: str) -> str:
    return {"idle": "idle", "done": "done", "paused": "idle", "start": "happy"}.get(mood) or CLASS_FACE[mood]


# Judul hero per mood. Isinya tetap selama mood sama (tanpa angka yang berubah tiap detik),
# jadi animasi naik kata per kata hanya jalan saat mood berganti. Nadanya menyebut kejadian,
# tidak menilai orangnya.
HERO_COPY = {
    "idle": ("Siap mulai belajar?", "Tekan tombol di alat untuk memulai sesi fokus."),
    "start": ("Sesi dimulai. Taruh HP di tempatnya, ya.", f"Tebakan pertama Buddy muncul setelah {WINDOW_S} detik."),
    "paused": ("Sesi dijeda", "Lanjutkan lewat tombol di alat kalau sudah siap."),
    "done": ("Sesi beres, kerja bagus!", "Istirahat sebentar, minum air, lalu regangkan badan."),
    "LOW": ("HP aman di tempatnya", "Buddy jarang melihat HP di meja. Lanjutkan saja."),
    "MODERATE": ("HP mulai dilirik, nih", "Beberapa kali HP diambil atau kelihatan kamera."),
    "HIGH": ("Yuk, taruh HP dulu", "Kamera dan sensor sering menangkap HP sedang dipegang."),
}


def echarts_base(option: dict) -> dict:
    """Font dan durasi animasi pembaruan yang sama untuk semua grafik."""
    return {
        "textStyle": {"fontFamily": FONT_TEXT},
        "animationDurationUpdate": 600,
        "animationEasingUpdate": "cubicOut",
        **option,
    }


# ---------------------------------------------------------------------------
# Grafik
# ---------------------------------------------------------------------------
def sparkline(key: str, values: list, kind: str, color: str | list, alt: str) -> None:
    if not values:
        return
    data = [
        {"value": v, "itemStyle": {"color": color[i], "borderRadius": [4, 4, 1, 1]}} if isinstance(color, list) else v
        for i, v in enumerate(values)
    ]
    series = {"type": "line" if kind == "area" else kind, "data": data, "silent": True}
    if kind == "bar":
        series |= {"barCategoryGap": "25%", "barMaxWidth": 10}
    else:
        series |= {"showSymbol": False, "smooth": True, "lineStyle": {"width": 2, "color": color},
                   "itemStyle": {"color": color}}
        if kind == "area":
            series |= {"areaStyle": {"opacity": 0.16, "color": color}}
    st.echarts_chart(
        echarts_base({
            "grid": {"left": 0, "right": 0, "top": 6, "bottom": 0},
            "xAxis": {"type": "category", "show": False, "boundaryGap": kind == "bar"},
            "yAxis": {"type": "value", "show": False, "scale": kind != "bar"},
            "tooltip": {"show": False},
            "series": [series],
        }),
        height=48,
        key=f"spark_{key}",
        alt=alt,
    )


def progress_ring(snap: Snapshot, mode: str) -> None:
    t = TOKENS[mode]
    left = remaining_s(snap)
    frac = 0.0
    if snap.duration_s and snap.elapsed_s is not None:
        frac = min(1.0, snap.elapsed_s / snap.duration_s)
    st.echarts_chart(
        echarts_base({
            "series": [
                {
                    "type": "gauge", "startAngle": 90, "endAngle": -270, "min": 0, "max": 100, "radius": "90%",
                    "pointer": {"show": False},
                    "progress": {"show": True, "roundCap": True, "width": 14, "itemStyle": {"color": t["ring"]}},
                    "axisLine": {"roundCap": True, "lineStyle": {"width": 14, "color": [[1, t["track"]]]}},
                    "splitLine": {"show": False}, "axisTick": {"show": False}, "axisLabel": {"show": False},
                    "title": {"offsetCenter": [0, "30%"], "fontSize": 14, "fontFamily": FONT_TEXT, "color": t["ink"]},
                    "detail": {"offsetCenter": [0, "-6%"], "fontSize": 32, "fontWeight": 500, "fontFamily": FONT_HEAD,
                               "color": t["ink"], "formatter": "{value}%"},
                    "data": [{"value": round(frac * 100), "name": "progres sesi"}],
                }
            ]
        }),
        height=200,
        key="ring",
        alt=f"Sesi berjalan {round(frac * 100)} persen, sisa {format_clock(left)}",
    )


def gauge_chart(last: pd.Series, colors: dict, mode: str) -> None:
    score = sum(float(last[f"p_{c}"]) * LEVEL[c] for c in CLASSES)
    st.echarts_chart(
        echarts_base({
            "series": [
                {
                    "type": "gauge", "min": 1, "max": 3, "splitNumber": 2,
                    "startAngle": 200, "endAngle": -20, "radius": "95%", "center": ["50%", "62%"],
                    "axisLine": {"roundCap": True, "lineStyle": {"width": 16, "color": [
                        [1 / 3, colors["LOW"]], [2 / 3, colors["MODERATE"]], [1, colors["HIGH"]]]}},
                    "pointer": {"width": 6, "length": "56%", "itemStyle": {"color": colors[last["label"]]}},
                    "anchor": {"show": True, "size": 14, "itemStyle": {"color": colors[last["label"]]}},
                    "axisTick": {"show": False}, "splitLine": {"show": False}, "axisLabel": {"show": False},
                    "title": {"offsetCenter": [0, "34%"], "fontSize": 17, "fontFamily": FONT_HEAD,
                              "color": TOKENS[mode]["ink"]},
                    "detail": {"show": False},
                    "data": [{"value": round(score, 2), "name": CLASS_NAME[last["label"]]}],
                }
            ]
        }),
        height=180,
        key="gauge",
        alt=f"Skor distraksi {decimal(score, 2)} dari skala 1 sampai 3, tebakan {CLASS_NAME[last['label']].lower()}",
    )


def sensor_chart(hist: pd.DataFrame, col: str, fmt: str, kind: str, color: str, title: str) -> None:
    data = pd.DataFrame({"Menit": (hist["t_s"] / 60).round(2), title: hist[col]})
    series = {"type": kind, "name": title, "encode": {"x": "Menit", "y": title}, "itemStyle": {"color": color}}
    if kind == "line":
        series |= {"showSymbol": False, "smooth": True, "lineStyle": {"width": 2}, "areaStyle": {"opacity": 0.14}}
    else:
        series |= {"barMaxWidth": 6, "itemStyle": {"color": color, "borderRadius": [3, 3, 0, 0]}}
    st.echarts_chart(
        echarts_base({
            "grid": {"left": 2, "right": 10, "top": 10, "bottom": 2, "containLabel": True},
            "tooltip": {"trigger": "axis", "valueFormatter": fmt},
            "dataset": {"source": data},
            "xAxis": {"type": "value", "scale": True, "minInterval": 1,
                      "axisLabel": {"formatter": "{value} mnt"}, "splitLine": {"show": False}},
            "yAxis": {"type": "value", "scale": kind == "line", "splitNumber": 2,
                      **({} if kind == "line" else {"minInterval": 1})},
            "series": [series],
        }),
        height=130,
        key=f"sensor_{col}",
        alt=f"{title} selama sesi",
    )


# ---------------------------------------------------------------------------
# Bagian halaman
# ---------------------------------------------------------------------------
def status_pill(snap: Snapshot, paused: bool) -> str:
    if paused:
        return ui.pill("Tampilan dijeda", "idle")
    if snap.mode == "live":
        if snap.status == "ok":
            return ui.pill("Alat terhubung", "ok", live=True)
        return ui.pill("Menunggu alat", "down" if snap.status == "error" else "warn")
    done = snap.timer_state == "completed"
    return ui.pill("Rekaman selesai" if done else "Memutar rekaman", "info", live=not done)


def render_topbar(snap: Snapshot, paused: bool) -> int | None:
    with st.container(key="topbar", horizontal=True, horizontal_alignment="distribute",
                      vertical_alignment="center", gap="small"):
        st.html(
            f'<div class="fb-brand"><img src="{buddy_logo_uri()}" alt="" width="52" height="44">'
            "<div><b>FocusBuddy</b><span>Pantau HP di meja selama sesi belajar</span></div></div>",
            width="content",
        )
        with st.container(horizontal=True, vertical_alignment="center", width="content", gap="small"):
            st.html(status_pill(snap, paused), width="content")
            if snap.updated_at:
                st.html(ui.small_text(f"Diperbarui {time.strftime('%H.%M.%S', time.localtime(snap.updated_at))}"),
                        width="content")
            st.toggle("Jeda", key="paused",
                      help="Bekukan angka dan animasi supaya gampang dibaca. Data tetap direkam.")
            with st.popover("Tema", icon=":material/contrast:"):
                st.markdown(
                    "Ganti tampilan lewat menu **⋮** di kanan atas. Pilih **Light** untuk terang, "
                    "**Dark** untuk gelap, atau **System** supaya ikut setelan HP atau laptopmu."
                )
            choice = st.segmented_control(
                "Rentang grafik", list(RANGES), default="5 mnt", required=True, key="range",
                label_visibility="collapsed",
                help="Rentang grafik sensor dan keyakinan. Perjalanan sesi selalu tampil penuh.",
            )
    if snap.status == "error":
        st.error(snap.status_text, icon=":material/error:")
    elif snap.status == "waiting":
        st.info(snap.status_text, icon=":material/sensors:")
    for note in snap.notes:
        st.caption(f":material/info: {note}")
    return choice


def render_hero(snap: Snapshot, mood: str, mode: str) -> None:
    headline, sub = HERO_COPY[mood]
    clock = format_clock(remaining_s(snap))
    elapsed = int(snap.elapsed_s or 0)
    blink = mood in ("LOW", "MODERATE", "HIGH", "start") and elapsed % 6 == 0
    best = longest_low_run(snap.windows["label"]) * WINDOW_S if len(snap.windows) else 0
    with st.container(border=True, key="card-hero"):
        c1, c2, c3 = st.columns([3, 5, 3], vertical_alignment="center", gap="medium")
        with c1:
            with st.container(key="mascot"):
                with st.container(key="mascot-mood"):
                    # Data URI (bukan file media st.image) supaya jam di layar Buddy langsung sinkron tiap detik.
                    svg = render_mascot_svg(face_of(mood), clock, mood=mood, blink=blink, glow=mode == "dark")
                    uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
                    st.html(
                        f'<img src="{uri}" style="width:100%;height:auto;display:block" '
                        f'alt="Buddy, maskot FocusBuddy. Layarnya menampilkan sisa waktu {clock}.">'
                    )
        with c2:
            st.html(ui.headline(headline, sub))
            items: list[tuple[str, bool | None]] = [(f"Berjalan {format_clock(snap.elapsed_s)}", None)]
            if snap.duration_s:
                items.append((f"Sisa {clock}", None))
            items.append((f"Streak fokus {format_clock(best)}", None))
            if snap.phone_visible_now is not None:
                items.append(("HP terlihat" if snap.phone_visible_now else "HP tidak terlihat", snap.phone_visible_now))
            if snap.dock_now is not None:
                items.append(("HP di tempatnya" if snap.dock_now else "HP diangkat", not snap.dock_now))
            st.html(ui.chips(items))
        with c3:
            progress_ring(snap, mode)


def quad_grid(min_width: int) -> list:
    """Empat sel yang selalu membentuk baris penuh: 4 sejajar, 2 x 2, atau 1 kolom. Tidak ada sel yatim."""
    with st.grid(2, min_column_width=2 * min_width + 8, gap="small"):
        halves = [st.grid(2, min_column_width=min_width, gap="small", height="stretch") for _ in range(2)]
    return [halves[0], halves[0], halves[1], halves[1]]


def stat_card(key: str, label: str, help: str, value: str, note: str, *, roll: bool = True,
              dot: str | None = None) -> None:
    """Kartu angka: label, angka besar, satu baris konteks. Grafik kecil ditambah oleh pemanggil."""
    st.markdown(label, help=help)
    st.html(ui.value(value, roll=roll, dot=dot))
    st.html(ui.note(note))


def render_kpis(snap: Snapshot, mode: str) -> None:
    t = TOKENS[mode]
    colors = CLASS_COLOR[mode]
    wins = snap.windows
    w = wins.tail(30)
    last = wins.iloc[-1] if len(wins) else None
    has_model = last is not None and not pd.isna(last["confidence"])
    pickups = int(wins["dock_pickups"].fillna(0).sum()) if len(wins) else 0
    elapsed = snap.elapsed_s or 0

    cells = quad_grid(165)
    with cells[0]:
        with st.container(border=True, key="card-kpi-level", height="stretch", gap=None):
            low_share = (wins["label"] == "LOW").mean() if len(wins) else None
            stat_card(
                "level", ":material/speed: Distraksi", "Tingkat distraksi menurut tebakan Buddy untuk 10 detik terakhir.",
                CLASS_NAME[last["label"]] if last is not None else "–",
                f"Sesi ini: {pct(low_share)} rendah" if low_share is not None
                else f"Muncul setelah {WINDOW_S} detik pertama",
                dot=colors[last["label"]] if last is not None else None,
            )
            labels = w["label"].tolist()
            sparkline("level", [LEVEL[x] for x in labels], "bar", [colors[x] for x in labels],
                      "Tingkat distraksi 30 kali 10 detik terakhir")

    with cells[1]:
        with st.container(border=True, key="card-kpi-conf", height="stretch", gap=None):
            stat_card(
                "conf", ":material/psychology: Keyakinan", "Seberapa yakin Buddy dengan tebakannya.",
                pct(last["confidence"]) if has_model else "–",
                f"Rata-rata sesi {pct(wins['confidence'].mean())}" if has_model
                else "Muncul setelah model dilatih lewat tools/train_example.py",
            )
            if has_model:
                sparkline("conf", (w["confidence"] * 100).round(1).dropna().tolist(), "line", t["spark"],
                          "Keyakinan Buddy 30 kali 10 detik terakhir")

    with cells[2]:
        with st.container(border=True, key="card-kpi-phone", height="stretch", gap=None):
            stat_card(
                "phone", ":material/visibility: HP terlihat",
                "Bagian dari 10 detik terakhir saat kamera melihat HP.",
                pct(last["phone_frames_ratio"]) if last is not None else "–",
                f"Rata-rata sesi {pct(wins['phone_frames_ratio'].mean())}" if last is not None
                else "Dihitung tiap 10 detik dari ESP32-CAM",
            )
            sparkline("phone", (w["phone_frames_ratio"].fillna(0) * 100).round(1).tolist(), "area", t["spark"],
                      "Persentase HP terlihat 30 kali 10 detik terakhir")

    with cells[3]:
        with st.container(border=True, key="card-kpi-pickup", height="stretch", gap=None):
            rate = pickups / (elapsed / 600) if elapsed >= 300 else None
            stat_card(
                "pickup", ":material/back_hand: HP diangkat", "Berapa kali HP diambil dari tempatnya (sensor IR).",
                f"{pickups} kali",
                f"Rata-rata {decimal(rate)} kali per 10 menit" if rate is not None else "Sejak sesi dimulai",
            )
            cum = wins["dock_pickups"].fillna(0).cumsum().tail(30).tolist() if len(wins) else []
            sparkline("pickup", cum, "line", t["spark"], "Jumlah HP diangkat sepanjang sesi")


def panel_model(snap: Snapshot, colors: dict, mode: str) -> None:
    with st.container(border=True, height="stretch", key="card-model"):
        panel_title("Tebakan Buddy", "Jarum ke kanan berarti HP makin sering muncul.",
                    help="Skor 1 sampai 3 dari keyakinan model untuk tiap tingkat.")
        if snap.windows.empty:
            st.html(ui.empty(f"Tebakan pertama muncul setelah {WINDOW_S} detik."))
            return
        last = snap.windows.iloc[-1]
        gauge_chart(last, colors, mode)
        if pd.isna(last["confidence"]):
            return
        prev = snap.windows.iloc[-2] if len(snap.windows) > 1 else None
        rows = []
        for c in CLASSES:
            now = float(last[f"p_{c}"])
            before = float(prev[f"p_{c}"]) if prev is not None and not pd.isna(prev[f"p_{c}"]) else 0.0
            rows.append((CLASS_NAME[c], colors[c], before, now, pct(now)))
        st.html(ui.bars(rows))


def panel_timeline(snap: Snapshot, colors: dict) -> None:
    windows = snap.windows
    with st.container(border=True, height="stretch", key="card-timeline"):
        panel_title(
            "Perjalanan sesi",
            f"Satu batang mewakili {WINDOW_S} detik. Makin tinggi batangnya, makin sering HP muncul di meja.",
            help="Grafik ini mencatat HP di meja, tidak menilai seberapa fokus kamu.",
        )
        if windows.empty:
            st.html(ui.empty("Batang pertama muncul setelah tebakan pertama."))
            return
        df = pd.DataFrame({"Waktu": [format_clock(t) for t in windows["t_s"]]})
        for cls in CLASSES:
            df[cls] = [LEVEL[cls] if lab == cls else None for lab in windows["label"]]
        df["Tingkat"] = [CLASS_NAME[lab] for lab in windows["label"]]
        df["Keyakinan"] = [pct(v) for v in windows["confidence"]]
        df["HP terlihat"] = [pct(v) for v in windows["phone_frames_ratio"]]
        tooltip = ["Waktu", "Tingkat", "Keyakinan", "HP terlihat"]
        if windows["true_label"].notna().any():
            df["Label rekaman"] = [CLASS_NAME.get(v, "–") for v in windows["true_label"]]
            tooltip.append("Label rekaman")
        n = len(df)
        zoom = [{"type": "inside"}]
        if n > 90:
            zoom.append({"type": "slider", "height": 14, "bottom": 2, "startValue": n - 90})
        counts = windows["label"].value_counts()
        st.echarts_chart(
            echarts_base({
                "legend": {"left": 0, "top": 0, "itemWidth": 12, "itemHeight": 12, "icon": "roundRect"},
                "tooltip": {"trigger": "item"},
                "grid": {"left": 4, "right": 4, "top": 34, "bottom": 28 if n > 90 else 4, "containLabel": True},
                "dataset": {"source": df},
                "xAxis": {"type": "category", "axisTick": {"show": False}},
                "yAxis": {"type": "value", "min": 0, "max": 3, "interval": 1, "axisLabel": {"show": False},
                          "splitLine": {"lineStyle": {"type": "dashed"}}},
                "dataZoom": zoom,
                "series": [
                    {
                        "type": "bar", "name": CLASS_NAME[cls], "stack": "level",
                        "barCategoryGap": "18%", "barMaxWidth": 26,
                        "itemStyle": {"color": colors[cls], "borderRadius": [4, 4, 1, 1]},
                        "encode": {"x": "Waktu", "y": cls, "tooltip": tooltip},
                    }
                    for cls in CLASSES
                ],
            }),
            height=290,
            key="timeline_chart",
            alt=f"Tingkat distraksi tiap {WINDOW_S} detik. Jumlahnya: "
            + ", ".join(f"{CLASS_NAME[c].lower()} {int(counts.get(c, 0))}" for c in CLASSES),
        )


def _dev(devices: list[Device], key: str) -> Device | None:
    return next((d for d in devices if d.key == key), None)


def panel_flow(snap: Snapshot) -> None:
    """Diagram alur data: titik yang bergerak di garis menandakan data sedang mengalir."""
    devs = snap.devices
    with st.container(border=True, key="card-flow"):
        panel_title("Alur data", "Jalur data dari alat sampai ke layar. Titik yang bergerak berarti data sedang mengalir.")
        if snap.mode == "live":
            cam, sen, brk, mdl = (_dev(devs, k) for k in ("camera", "sensor", "broker", "model"))
            ok = {k: d is not None and d.state == "ok" for k, d in
                  (("cam", cam), ("sen", sen), ("brk", brk), ("mdl", mdl))}
            cols = [
                [ui.Node("Kamera", "ESP32-CAM", cam.state, cam.badge),
                 ui.Node("Sensor", "ESP32 DevKit: LDR, DHT, PIR, IR", sen.state, sen.badge)],
                [ui.Node("Broker MQTT", brk.detail, brk.state, brk.badge)],
                [ui.Node("Model", "Layanan model di laptop", mdl.state, mdl.badge)],
                [ui.Node("OLED dan LED", "Layar dan lampu di alat",
                         "ok" if ok["mdl"] else "idle", "Ikut tebakan" if ok["mdl"] else "Menunggu model"),
                 ui.Node("Dashboard", "Layar yang sedang kamu lihat", "ok", "Terhubung")],
            ]
            links = [(ok["cam"] or ok["sen"]) and ok["brk"], ok["brk"] and ok["mdl"], ok["mdl"]]
            label = "Alur data: kamera dan sensor ke broker MQTT, lalu ke model, lalu ke OLED, LED, dan dashboard"
            details = [(d.name, d.detail) for d in (cam, sen, mdl) if d is not None]
        else:
            fil, mdl, rep = (_dev(devs, k) for k in ("file", "model", "replay"))
            playing = snap.timer_state != "completed"
            cols = [
                [ui.Node("File rekaman", fil.detail, "ok", f"Diputar {rep.badge}" if playing else "Selesai diputar")],
                [ui.Node("Model", mdl.detail if mdl.state == "ok" else "Warna diambil dari label rekaman",
                         mdl.state, mdl.badge)],
                [ui.Node("Dashboard", "Layar yang sedang kamu lihat", "ok", "Terhubung")],
            ]
            links = [playing, playing]
            label = "Alur data simulasi: file rekaman ke model, lalu ke dashboard"
            details = [(rep.name, rep.detail)] + ([] if mdl.state == "ok" else [(mdl.name, mdl.detail)])
        st.html(ui.flow(cols, links, label))
        st.html(ui.device_list(details))


def render_sensors(snap: Snapshot, rng_key: str, mode: str) -> None:
    hist = in_range(snap.sensor_hist, snap.elapsed_s, RANGES[rng_key])
    now = snap.sensor_now or {}
    for cell, (col, title, icon, fmt_value, fmt_tip, kind, help_text) in zip(quad_grid(165), SENSORS):
        with cell:
            with st.container(border=True, key=f"card-sensor-{col}", height="stretch", gap=None):
                avg = hist[col].mean() if not hist.empty else None
                stat_card(
                    col, f"{icon} {title}", help_text, fmt_value(now.get(col)),
                    f"Rata-rata {RANGE_NAME[rng_key]}: {fmt_value(avg)}" if avg is not None
                    else "Data sensor belum masuk.",
                    roll=False,
                )
                if not hist.empty:
                    sensor_chart(hist, col, fmt_tip, kind, TOKENS[mode]["sensor"], title)


def panel_probability(snap: Snapshot, rng: int | None, colors: dict) -> None:
    windows = in_range(snap.windows, snap.elapsed_s, rng)
    with st.container(border=True, height="stretch", key="card-proba"):
        panel_title("Keyakinan Buddy per 10 detik", "Makin lebar warnanya, makin yakin Buddy dengan tingkat itu.")
        if windows.empty:
            st.html(ui.empty("Grafik muncul setelah tebakan pertama."))
            return
        df = pd.DataFrame({"Waktu": [format_clock(t) for t in windows["t_s"]]})
        for cls in CLASSES:
            df[CLASS_NAME[cls]] = windows[f"p_{cls}"].astype(float).round(3).to_numpy()
        st.echarts_chart(
            echarts_base({
                "legend": {"left": 0, "top": 0, "itemWidth": 12, "itemHeight": 12, "icon": "roundRect"},
                "tooltip": {"trigger": "axis", "valueFormatter": "percent"},
                "grid": {"left": 4, "right": 8, "top": 34, "bottom": 4, "containLabel": True},
                "dataset": {"source": df},
                "xAxis": {"type": "category", "boundaryGap": False, "axisTick": {"show": False}},
                "yAxis": {"type": "value", "max": 1, "axisLabel": {"formatter": "percent"}, "splitNumber": 2},
                "dataZoom": [{"type": "inside"}],
                "series": [
                    {
                        "type": "line", "name": CLASS_NAME[cls], "stack": "p", "stackStrategy": "all",
                        "smooth": True, "showSymbol": False, "lineStyle": {"width": 0},
                        "areaStyle": {"opacity": 0.85}, "itemStyle": {"color": colors[cls]},
                        "encode": {"x": "Waktu", "y": CLASS_NAME[cls]},
                    }
                    for cls in CLASSES
                ],
            }),
            height=250,
            key="proba_area",
            alt="Keyakinan Buddy untuk tiap tingkat distraksi, per 10 detik selama sesi",
        )


def panel_events(snap: Snapshot) -> None:
    with st.container(border=True, height="stretch", key="card-events"):
        panel_title("Kejadian sesi", "Paling baru di atas.")
        if not snap.events:
            st.html(ui.empty("Belum ada kejadian. Mulai sesi lewat tombol di alat, nanti catatannya muncul di sini."))
            return
        items = [(format_clock(t), text, level) for t, text, level in reversed(snap.events[-60:])]
        with st.container(height=262, border=False):
            st.html(ui.events(items))


@st.fragment(run_every=1)
def dashboard(src) -> None:
    paused = st.session_state.get("paused", False)
    if paused and "frozen" in st.session_state:
        snap = st.session_state.frozen
    else:
        snap = src.snapshot()
        st.session_state.frozen = snap
    mode = theme_mode()
    colors = CLASS_COLOR[mode]
    mood = mood_of(snap)
    level = snap.windows["label"].iat[-1] if len(snap.windows) else None
    st.html(static_css(mode))
    st.html(dynamic_css(mode, mood, colors[level] if level else None, paused))

    with st.container(key="dash", gap="small"):
        rng_key = render_topbar(snap, paused)
        render_hero(snap, mood, mode)
        render_kpis(snap, mode)

        with st.container(key="row-model"):
            c1, c2 = st.columns([4, 8], gap="small")
            with c1:
                panel_model(snap, colors, mode)
            with c2:
                panel_timeline(snap, colors)

        panel_flow(snap)
        render_sensors(snap, rng_key, mode)

        with st.container(key="row-proba"):
            c3, c4 = st.columns([7, 5], gap="small")
            with c3:
                panel_probability(snap, RANGES[rng_key], colors)
            with c4:
                panel_events(snap)


dashboard(source)
