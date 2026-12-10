# FocusBuddy AI

Asisten meja belajar untuk pelajar, dengan maskot **Buddy**, untuk Final Project Stage 3 SIC Batch 8.

- **Dashboard Streamlit** (`app.py`): dashboard lama yang saat ini ter-deploy. Sudah membaca data simulasi CSV dan MQTT asli.
- **Dashboard web** (`web/`): HTML + CSS + JS biasa, tanpa build. Tampilan sesuai desain Figma tim, desktop dan HP, mode terang/gelap.
- **Jalur IoT** (Python): ESP32 kirim data lewat MQTT, inference service menebak tingkat distraksi lalu memerintah OLED, LED, dan buzzer.

> **Backend sudah ada di `backend/`, tapi halaman web belum disambungkan.** Halaman web masih memakai data contoh (`web/assets/js/data.js`) dan menyimpan login, preferensi, dan riwayat sementara di `localStorage` browser. Sesi berjalan disimulasikan di `web/assets/js/pages/sesi.js`. Cara menyambungkannya ada di `backend/README.md`.

```
app.py                        dashboard Streamlit yang ter-deploy (streamlit run app.py)
.streamlit/config.toml        tema Streamlit: warna, font lokal (static/fonts/)
focusbuddy/theme.py, ui.py    CSS dan potongan HTML untuk dashboard Streamlit
focusbuddy/mascot.py          maskot Buddy untuk dashboard Streamlit
web/                          dashboard web baru (buka web/index.html)
  index.html                  landing
  masuk.html, daftar.html     masuk & daftar (validasi di browser saja)
  beranda.html                ringkasan belajar, wawasan lingkungan, tren 7 hari
  mulai-sesi.html             pilih Pomodoro (25/5, 50/10, 15/3) atau Fokus Bebas
  sesi.html                   sesi berjalan: kamera, distraksi, sensor, rekomendasi ruang, kejadian
  riwayat.html                daftar sesi per hari
  riwayat-detail.html?id=..   ringkasan satu sesi
  akun.html                   profil, perangkat, preferensi
  assets/css/app.css          token warna (terang & gelap) dan semua komponen
  assets/js/app.js            tema, sidebar + bottom nav, ikon, helper grafik
  assets/js/buddy.js          maskot Buddy (wajah piksel sama dengan OLED di alat)
  assets/js/data.js           data contoh, ganti dengan API saat backend siap
  assets/js/pages/*.js        logika per halaman
focusbuddy/config.py          kelas, daftar fitur, topik MQTT (satu sumber untuk semua)
focusbuddy/sources.py         MqttSource & SimulationSource (bisa dipakai ulang untuk backend)
focusbuddy/features.py        hitung fitur per window (dipakai rekam dataset DAN inference)
focusbuddy/model.py           muat model scikit-learn
focusbuddy/pixel.py           wajah buddy + angka pixel untuk OLED
services/inference_service.py MQTT -> fitur -> model -> prediksi + perintah aktuator
tools/record_dataset.py       rekam dataset berlabel dari MQTT
tools/train_example.py        contoh training + format file model
tools/mqtt_fake_publisher.py  pura-pura jadi ESP32, untuk tes mode Alat
tools/export_oled_bitmaps.py  ekspor wajah ke firmware/faces_oled.h
tools/make_demo_csv.py        buat CSV contoh sintetis (hanya untuk coba)
backend/                      API FastAPI + SQLite untuk web/ dan data alat (lihat backend/README.md)
```

## Menjalankan dashboard web

Lewat Laragon: buka `http://localhost/focusbuddy-dashboard/web/`. Bisa juga klik dua kali `web/index.html`.
Tidak perlu internet: font dan semua skrip disimpan lokal.

Untuk menyambungkan ke alat nanti, browser tidak bisa membaca MQTT di port 1883 langsung. Pilihannya:
1. nyalakan listener WebSocket di Mosquitto lalu subscribe dari `web/` pakai `mqtt.js`, atau
2. pakai `backend/` (FastAPI): backend ini subscribe MQTT lalu meneruskan data ke web lewat API dan WebSocket, sekaligus menyimpan akun dan riwayat sesi. Lihat `backend/README.md`.

## Menjalankan dashboard Streamlit & jalur IoT (Windows)

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

> **Jangan hapus `app.py` dulu.** Server deploy masih menjalankan `streamlit run app.py`. Pindah ke `web/` harus menunggu server diubah (mis. nginx yang menyajikan folder `web/`).

Butuh Python 3.10+.

## Data rekaman

`data/demo_synthetic_dev_only.csv` dipakai `tools/train_example.py` untuk model contoh.

> **Data contoh ini buatan (sintetis).** Hanya untuk mencoba alur. Jangan dipakai untuk training, laporan, atau video. Guideline SIC mewajibkan dataset asli dari sensor.

Format CSV dataset (satu baris = satu window 10 detik):

| Kolom | Isi |
|---|---|
| `session_id` | ID sesi rekam, mis. `S07` |
| `window_start_s` | detik ke-berapa window dimulai dalam sesi |
| `phone_frames_ratio` | proporsi frame kamera berlabel `phone_visible` (0–1) |
| `phone_score_mean`, `phone_score_max` | confidence `phone_visible` (rata-rata, tertinggi) |
| `book_frames_ratio` | proporsi frame berlabel `book_only` |
| `dock_ratio` | proporsi waktu HP ada di dok (sensor IR) |
| `dock_pickups` | berapa kali HP diangkat dari dok |
| `motion_count` | jumlah gerakan PIR |
| `light_mean`, `light_std` | LDR (ADC mentah) |
| `temperature`, `humidity` | DHT |
| `label` | `LOW`, `MODERATE`, atau `HIGH` |

## Mode Alat (MQTT)

### 1. Broker
Pasang Mosquitto (mosquitto.org/download). **Mosquitto 2.x defaultnya hanya menerima koneksi dari laptop itu sendiri**, jadi ESP32 tidak bisa masuk. Buat file `mosquitto.conf`:

```
listener 1883 0.0.0.0
allow_anonymous true
```

lalu jalankan `mosquitto -c mosquitto.conf -v`. Izinkan port 1883 di Windows Firewall. ESP32 dan laptop harus di WiFi yang sama (hotspot HP juga bisa, dan tidak perlu internet).

Alternatif tanpa installer: `pip install amqtt` lalu jalankan `amqtt`.

### 2. Inference service
```bat
python services\inference_service.py
```
Service ini jalan terpisah dari dashboard. Jadi OLED/LED/buzzer tetap bereaksi walaupun dashboard ditutup.

### 3. Dashboard
Jalankan `backend/` dengan `FB_MQTT_ENABLED=true` (lihat `backend/README.md`). Data alat lalu terlihat di `GET /api/live` dan WebSocket `/api/live/ws`. Halaman `web/` belum memakainya.

### Tes sebelum alat siap
```bat
python tools\train_example.py               :: model contoh dari data sintetis
python tools\mqtt_fake_publisher.py         :: terminal terpisah
python services\inference_service.py        :: terminal terpisah
```
Fake publisher mengirim format pesan yang sama persis dengan firmware nanti, jadi seluruh jalur bisa dites sekarang.

## Kontrak pesan MQTT

Semua payload JSON. ESP32 **tidak perlu jam/NTP**: waktu dicatat laptop saat pesan diterima.

**`focusbuddy/sensor`**: ESP32 DevKit → laptop, ±1 kali per detik
```json
{"session_id": "S07", "timer_state": "running", "elapsed_s": 312, "duration_s": 1500,
 "light": 2310, "temperature": 28.4, "humidity": 71.0, "motion": 0, "dock": 1}
```
`timer_state`: `idle` | `running` | `paused` | `completed`. `dock`: 1 = HP di dok (IR mendeteksi), 0 = diangkat. `motion`: status PIR saat itu (0/1).

**`focusbuddy/vision`**: ESP32-CAM → laptop, 1–3 kali per detik
```json
{"label": "phone_visible", "scores": {"phone_visible": 0.87, "book_only": 0.09, "empty": 0.04}}
```
`label`: `phone_visible` | `book_only` | `empty` (kelas model Edge Impulse).

**`focusbuddy/prediction`**: inference service → dashboard, tiap 10 detik
```json
{"session_id": "S07", "window_start_s": 300, "label": "MODERATE",
 "proba": {"LOW": 0.12, "MODERATE": 0.79, "HIGH": 0.09}, "features": {"phone_frames_ratio": 0.3, "...": 0}}
```

**`focusbuddy/command`**: inference service → ESP32 DevKit, tiap 10 detik
```json
{"level": "HIGH", "face": "worried", "buzz": true}
```
ESP32 cukup menuruti pesan ini: gambar wajah sesuai `face`, nyalakan LED sesuai `level` (hijau/kuning/merah), bunyikan buzzer singkat kalau `buzz` true (sudah dibatasi maksimal sekali per menit). Karena itu semua output fisik dipicu hasil prediksi model, bukan if-else dari nilai sensor.

## Untuk tim hardware: wajah OLED

`firmware/faces_oled.h` berisi 5 wajah (`happy`, `glance`, `worried`, `done`, `idle`) berukuran 128×44, siap untuk `display.drawBitmap()`. Contoh pemakaian ada di `tools/export_oled_bitmaps.py`. Gambar wajahnya ada di `focusbuddy/pixel.py`. Dashboard web memakai salinan wajah yang sama di `web/assets/js/buddy.js`, jadi kalau wajah diubah, ubah di kedua file supaya OLED dan dashboard tetap sama.

| Prediksi | Wajah OLED | LED | Warna dashboard (terang / gelap) |
|---|---|---|---|
| LOW | `happy` | hijau | `#12976F` / `#1BB287` |
| MODERATE | `glance` (melirik) | kuning | `#DB9A12` / `#E2A72A` |
| HIGH | `worried` | merah | `#E0413F` / `#EA5755` |
| sesi selesai | `done` | – | – |
| belum ada sesi | `idle` | – | – |

## Untuk tim ML: rekam dataset

Label = skenario yang sedang **diperankan**, bukan hasil hitung dari kolom fitur (supaya model tidak cuma menghafal ambang).

```bat
python tools\record_dataset.py --label LOW --session S01 --minutes 3
python tools\record_dataset.py --label MODERATE --session S02 --minutes 3
python tools\record_dataset.py --label HIGH --session S03 --minutes 3
```
Target: 6 sesi per kelas × 3 menit ≈ 320 window. Acak urutan kelas dan jam rekam supaya cahaya/suhu tidak ikut "membocorkan" label. Setelah itu:

```bat
python tools\train_example.py data\dataset.csv
```
Script ini membagi train/test **per sesi**, mencetak accuracy, precision, recall, F1, dan confusion matrix, lalu menyimpan `models/classifier.joblib` dalam format yang dibaca dashboard dan inference service.
