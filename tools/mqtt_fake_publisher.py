"""Pura-pura jadi ESP32 DevKit + ESP32-CAM, untuk mengetes mode langsung sebelum alat siap.

Mengirim pesan dengan format yang sama persis seperti yang nanti dikirim firmware.
Skenario berganti LOW -> MODERATE -> HIGH setiap --scenario-seconds.

    python tools/mqtt_fake_publisher.py --broker localhost
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
import time
from pathlib import Path

import paho.mqtt.client as mqtt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from focusbuddy.config import CLASSES, DEFAULT_BROKER, DEFAULT_PORT, TOPIC_SENSOR, TOPIC_VISION  # noqa: E402

PHONE_P = {"LOW": 0.03, "MODERATE": 0.3, "HIGH": 0.8}
DOCK_P = {"LOW": 0.98, "MODERATE": 0.75, "HIGH": 0.2}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--broker", default=DEFAULT_BROKER)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--scenario-seconds", type=int, default=60)
    ap.add_argument("--duration-min", type=int, default=25)
    args = ap.parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="focusbuddy-fake-devices")
    client.connect(args.broker, args.port)
    client.loop_start()

    session_id = time.strftime("F%H%M%S")
    duration_s = args.duration_min * 60
    start = time.time()
    dock, light = 1, 2200.0
    scenarios = itertools.cycle(CLASSES)
    scenario, switch_at = next(scenarios), start + args.scenario_seconds
    print(f"Sesi {session_id}: skenario {scenario}")

    tick = 0
    while True:
        now = time.time()
        elapsed = now - start
        if now >= switch_at:
            scenario, switch_at = next(scenarios), now + args.scenario_seconds
            print(f"[{elapsed:6.0f} s] skenario {scenario}")

        # ESP32-CAM: 2 frame per detik
        r = random.random()
        label = "phone_visible" if r < PHONE_P[scenario] else ("book_only" if r < 0.85 else "empty")
        phone_score = min(1.0, max(0.0, random.gauss(0.85 if label == "phone_visible" else 0.08, 0.08)))
        client.publish(
            TOPIC_VISION,
            json.dumps({"label": label, "scores": {"phone_visible": round(phone_score, 3)}}),
        )

        # ESP32 DevKit: 1 pesan per detik
        if tick % 2 == 0:
            if random.random() < 0.15:
                dock = 1 if random.random() < DOCK_P[scenario] else 0
            light += random.gauss(0, 8)
            state = "completed" if elapsed >= duration_s else "running"
            client.publish(
                TOPIC_SENSOR,
                json.dumps(
                    {
                        "session_id": session_id,
                        "timer_state": state,
                        "elapsed_s": int(min(elapsed, duration_s)),
                        "duration_s": duration_s,
                        "light": int(light),
                        "temperature": round(28.6 + random.gauss(0, 0.1), 1),
                        "humidity": round(71 + random.gauss(0, 0.5), 1),
                        "motion": int(random.random() < 0.1),
                        "dock": dock,
                    }
                ),
            )
            if state == "completed":
                print("Sesi selesai.")
                break
        tick += 1
        time.sleep(0.5)
    client.loop_stop()


if __name__ == "__main__":
    main()
