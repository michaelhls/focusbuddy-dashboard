"""Konstanta bersama: kelas, warna, fitur, dan topik MQTT.

Semua modul (dashboard, inference service, perekam dataset) membaca dari sini,
supaya nama kolom dan topik tidak beda-beda antar anggota tim.
"""

from __future__ import annotations

# --- Window -----------------------------------------------------------------
WINDOW_S = 10  # panjang satu window (detik). Ubah di sini saja kalau tim pakai 5 s.

# --- Kelas prediksi -----------------------------------------------------------
CLASSES = ["LOW", "MODERATE", "HIGH"]
LEVEL = {"LOW": 1, "MODERATE": 2, "HIGH": 3}

# Teks untuk pengguna. Menggambarkan kejadian yang tercatat, bukan kondisi mental.
CLASS_NAME = {"LOW": "Rendah", "MODERATE": "Sedang", "HIGH": "Tinggi"}
CLASS_HINT = {
    "LOW": "HP jarang muncul di meja.",
    "MODERATE": "HP sesekali diambil atau terlihat.",
    "HIGH": "HP sering dipegang atau dipakai.",
}
# Warna tingkat di dashboard web ada di web/assets/css/app.css (--low, --mod, --high).
# Hijau = rendah, kuning = sedang, merah = tinggi. Sama dengan warna LED di alat.

# Ekspresi wajah OLED per kelas
CLASS_FACE = {"LOW": "happy", "MODERATE": "glance", "HIGH": "worried"}

# --- Fitur per window (urutan = urutan kolom model) ---------------------------
FEATURES = [
    "phone_frames_ratio",  # proporsi frame kamera berlabel phone_visible
    "phone_score_mean",    # rata-rata confidence phone_visible
    "phone_score_max",     # confidence phone_visible tertinggi
    "book_frames_ratio",   # proporsi frame berlabel book_only
    "dock_ratio",          # proporsi waktu HP ada di dok (sensor IR)
    "dock_pickups",        # berapa kali HP diangkat dari dok (IR 1 -> 0)
    "motion_count",        # jumlah gerakan PIR (rising edge)
    "light_mean",          # rata-rata LDR (raw ADC)
    "light_std",           # variasi LDR
    "temperature",         # DHT, °C
    "humidity",            # DHT, %RH
]
META_COLUMNS = ["session_id", "window_start_s"]
LABEL_COLUMN = "label"

# --- MQTT ---------------------------------------------------------------------
DEFAULT_BROKER = "localhost"
DEFAULT_PORT = 1883
TOPIC_PREFIX = "focusbuddy"
TOPIC_SENSOR = f"{TOPIC_PREFIX}/sensor"          # ESP32 DevKit -> semua (±1 Hz)
TOPIC_VISION = f"{TOPIC_PREFIX}/vision"          # ESP32-CAM -> semua (1-3 Hz)
TOPIC_PREDICTION = f"{TOPIC_PREFIX}/prediction"  # inference service -> dashboard (per window)
TOPIC_COMMAND = f"{TOPIC_PREFIX}/command"        # inference service -> ESP32 DevKit (per window)

BUZZ_COOLDOWN_S = 60  # buzzer maksimal sekali per menit saat prediksi HIGH
