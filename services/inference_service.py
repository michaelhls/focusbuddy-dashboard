"""Inference service: MQTT -> fitur per window -> model -> prediksi + perintah aktuator.

Jalan terpisah dari dashboard, jadi OLED/LED/buzzer tetap bereaksi walau dashboard ditutup.
Semua output fisik dipicu hasil prediksi model (bukan if-else dari nilai sensor).

    python services/inference_service.py --broker localhost
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd
import paho.mqtt.client as mqtt

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from focusbuddy.config import (  # noqa: E402
    BUZZ_COOLDOWN_S, CLASS_FACE, CLASSES, DEFAULT_BROKER, DEFAULT_PORT, FEATURES,
    TOPIC_COMMAND, TOPIC_PREDICTION, TOPIC_SENSOR, TOPIC_VISION,
)
from focusbuddy.features import WindowAggregator  # noqa: E402
from focusbuddy.model import DEFAULT_MODEL_PATH, load_model  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--broker", default=DEFAULT_BROKER)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--model", default=str(DEFAULT_MODEL_PATH))
    args = ap.parse_args()

    model = load_model(args.model)
    if model is None:
        sys.exit(f"Model tidak ditemukan di {args.model}. Latih dulu (lihat tools/train_example.py).")
    print(f"Model dimuat ({model.note or 'tanpa catatan'}).")

    agg = WindowAggregator()
    state = {"session": None, "last_buzz": 0.0}

    def on_message(client, userdata, msg):
        data = json.loads(msg.payload)
        if msg.topic == TOPIC_SENSOR:
            sid = data.get("session_id")
            if sid != state["session"] and data.get("timer_state", "running") == "running":
                state["session"] = sid
                agg.start_session(sid or "S00")
                print(f"Sesi baru: {sid}")
            agg.add_sensor(data)
        elif msg.topic == TOPIC_VISION:
            agg.add_vision(data)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="focusbuddy-inference")
    client.on_message = on_message
    client.connect(args.broker, args.port)
    client.subscribe([(TOPIC_SENSOR, 0), (TOPIC_VISION, 0)])
    client.loop_start()

    while True:
        row = agg.flush_if_due()
        if row and row["n_sensor"] > 0:
            pred = model.predict(pd.DataFrame([row])).iloc[0]
            label = pred["label"]
            proba = {c: round(float(pred[f"p_{c}"]), 4) for c in CLASSES}
            client.publish(
                TOPIC_PREDICTION,
                json.dumps(
                    {
                        "session_id": row["session_id"],
                        "window_start_s": row["window_start_s"],
                        "label": label,
                        "proba": proba,
                        "features": {k: (None if pd.isna(row[k]) else row[k]) for k in FEATURES},
                    }
                ),
            )
            now = time.time()
            buzz = label == "HIGH" and now - state["last_buzz"] >= BUZZ_COOLDOWN_S
            if buzz:
                state["last_buzz"] = now
            client.publish(
                TOPIC_COMMAND,
                json.dumps({"level": label, "face": CLASS_FACE[label], "buzz": buzz}),
            )
            print(f"[{row['window_start_s']:>6.0f} s] {label:<8} {max(proba.values()):.0%}  buzz={buzz}")
        time.sleep(0.2)


if __name__ == "__main__":
    main()
