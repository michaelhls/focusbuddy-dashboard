# FocusBuddy AI: dashboard Streamlit

Dashboard sesi belajar untuk pelajar, dengan maskot **Buddy**, untuk Final Project Stage 3 SIC Batch 8. Bisa dipakai sekarang dengan **mode simulasi** (putar ulang CSV), lalu pindah ke **mode Alat** (MQTT langsung dari ESP32) begitu ESP32 siap. Tampilan tidak perlu diubah.

- **Mode terang (biru muda-putih) dan gelap (biru malam)**: klik menu ⋮ di kanan atas, pilih **Light** atau **Dark** (atau **System** untuk ikut setting perangkat).
- **Mobile friendly**: di laptop tampil sebagai dashboard lebar; di HP panel otomatis menyusun ke bawah dan sidebar jadi menu lipat. Buka dari HP lewat Network URL yang muncul saat `streamlit run` (HP dan laptop di WiFi yang sama).

```
app.py                        dashboard (streamlit run app.py)
DESIGN.md                     arah desain (Taste Skill), maskot Buddy, warna, gerak, bahasa
.streamlit/config.toml        tema: warna, font lokal, palet grafik
focusbuddy/config.py          kelas, warna, daftar fitur, topik MQTT (satu sumber untuk semua)
focusbuddy/sources.py         sumber data: SimulationSource & MqttSource
focusbuddy/features.py        hitung fitur per window (dipakai rekam dataset DAN inference)
focusbuddy/model.py           muat model scikit-learn
focusbuddy/pixel.py           wajah buddy + angka pixel (OLED & dashboard)
focusbuddy/mascot.py          maskot Buddy (modul OLED jadi karakter)
focusbuddy/theme.py           token warna, kartu, hero per mood, semua animasi CSS
focusbuddy/ui.py              potongan HTML kecil (judul hero, angka, diagram alur data, kejadian)
services/inference_service.py MQTT -> fitur -> model -> prediksi + perintah aktuator
tools/record_dataset.py       rekam dataset berlabel dari MQTT
tools/train_example.py        contoh training + format file model
tools/mqtt_fake_publisher.py  pura-pura jadi ESP32, untuk tes mode Alat
tools/export_oled_bitmaps.py  ekspor wajah ke firmware/faces_oled.h
tools/make_demo_csv.py        buat CSV contoh sintetis (hanya untuk coba tampilan)
```

## Menjalankan (Windows)

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Butuh Python 3.10+ dan Streamlit 1.68+ (dashboard memakai `st.echarts_chart`, `st.grid`, `st.html`, dan tema dual).

## Mode simulasi

Tanpa upload apa pun, dashboard memutar `data/demo_synthetic_dev_only.csv`.

> **Data contoh ini buatan (sintetis).** Hanya untuk mencoba tampilan. Jangan dipakai untuk training, laporan, atau video. Guideline SIC mewajibkan dataset asli dari sensor.

Begitu dataset asli ada, upload CSV-nya di sidebar. Kolom wajib (satu baris = satu window 10 detik):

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

Kalau `models/classifier.joblib` ada, warna timeline berasal dari **prediksi model** (label rekaman tetap terlihat di tooltip). Kalau belum ada, dashboard memakai label rekaman dan menuliskannya di layar.

Mode simulasi juga memenuhi poin guideline "dashboard bisa berjalan tanpa MQTT".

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
Pilih **Alat** di sidebar.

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

`firmware/faces_oled.h` berisi 5 wajah (`happy`, `glance`, `worried`, `done`, `idle`) berukuran 128×44, siap untuk `display.drawBitmap()`. Contoh pemakaian ada di `tools/export_oled_bitmaps.py`. Gambar wajahnya ada di `focusbuddy/pixel.py`, jadi kalau diubah di sana, dashboard dan OLED tetap sama.

| Prediksi | Wajah OLED | LED | Warna dashboard (terang / gelap) |
|---|---|---|---|
| LOW | `happy` | hijau | `#0A8F7A` / `#14A38A` |
| MODERATE | `glance` (melirik) | kuning | `#C98F00` / `#C99410` |
| HIGH | `worried` | merah | `#D2393B` / `#D9434F` |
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

## Isi dashboard

| Bagian | Isi |
|---|---|
| Sidebar | Logo Buddy dengan tulisan FocusBuddy, sumber data (Simulasi atau Alat), pengaturan pemutaran |
| Bar atas | Status data dengan titik bercincin, jam pembaruan, tombol **Jeda**, tombol **Tema**, rentang grafik |
| Hero | Buddy (layarnya = OLED alat: wajah + sisa waktu), judul sesuai tingkat distraksi, chip waktu berjalan, sisa, streak fokus, kamera, dan tempat HP, ring progres sesi. Rona hero ikut warna tingkat |
| KPI | Distraksi, keyakinan, HP terlihat, HP diangkat. Tiap angka punya pembanding (rata-rata sesi) dan grafik kecil |
| Tebakan Buddy | Gauge skor 1 sampai 3 + batang keyakinan tiap tingkat |
| Perjalanan sesi | Batang per 10 detik, tinggi dan warna sesuai tingkat (grafik historis wajib guideline) |
| Alur data | Diagram kamera dan sensor, broker MQTT, model, OLED/LED dan dashboard. Titik bergerak di garis = data mengalir. Di bawahnya: kapan tiap perangkat terakhir kirim data |
| Sensor | Cahaya, suhu, kelembapan, gerakan: nilai terakhir, rata-rata rentang yang dipilih, grafik |
| Keyakinan Buddy per 10 detik | Area bertumpuk keyakinan 3 tingkat |
| Kejadian sesi | Sesi mulai, dijeda, selesai, HP diangkat atau kembali, distraksi naik atau turun |

## Arah desain

Detail lengkap ada di `DESIGN.md`. Ringkasnya:

- Dirombak dengan **Taste Skill**: halaman jenis tech, warna milik tim (biru muda-putih, gelap: biru malam), huruf Sora + Figtree, kartu bergaris tipis tanpa bayangan, hero berlatar gradasi langit.
- Gerak lebih banyak tapi tiap gerak punya alasan: judul hero naik kata per kata saat mood berganti, angka menggulung saat berubah, batang keyakinan tumbuh, denyut data di diagram Alur data, titik status bercincin, Buddy melayang dan bergerak sesuai mood. Semua berhenti saat **Jeda** dan diam untuk setelan "kurangi gerakan".
- Teks ditulis ulang dengan **bahasa-skills**: santai, satu sapaan (*kamu*), satu istilah per konsep, galat menyebut cara memperbaiki, dan tidak menilai orangnya.
- Warna tingkat = warna LED di alat: hijau toska (rendah), kuning (sedang), merah (tinggi). Lolos validator buta warna dan selalu disertai teks.
