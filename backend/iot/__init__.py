"""Sambungan ke alat FocusBuddy.

    contract.py     bentuk pesan MQTT (sama dengan README root) sebagai model Pydantic
    live.py         status langsung di memori: sensor terakhir, kamera, prediksi, kesehatan perangkat
    hub.py          siaran ke WebSocket /api/live/ws
    ingest.py       satu jalur untuk semua data alat: validasi -> status langsung -> simpan ke sesi -> siarkan
    mqtt_bridge.py  langganan broker MQTT (aktif kalau FB_MQTT_ENABLED=true)

Jalur HTTP untuk alat ada di routers/iot.py (POST /api/iot/sensor, /vision, /prediction).
"""
