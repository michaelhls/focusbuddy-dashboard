"""Rekam dataset berlabel dari MQTT, satu sesi skenario per perintah.

Label = skenario yang sedang DIPERANKAN (protokol), bukan hasil hitung dari fitur.

    python tools/record_dataset.py --label LOW --session S01 --minutes 3
    python tools/record_dataset.py --label HIGH --session S02 --minutes 3

Baris baru ditambahkan ke data/dataset.csv (kolom sama dengan yang dibaca dashboard).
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
    CLASSES, DEFAULT_BROKER, DEFAULT_PORT, FEATURES, META_COLUMNS, TOPIC_SENSOR, TOPIC_VISION,
)
from focusbuddy.features import WindowAggregator  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, choices=CLASSES)
    ap.add_argument("--session", required=True, help="ID unik per sesi rekam, mis. S07")
    ap.add_argument("--minutes", type=float, default=3)
    ap.add_argument("--out", default=str(ROOT / "data" / "dataset.csv"))
    ap.add_argument("--broker", default=DEFAULT_BROKER)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists() and args.session in set(pd.read_csv(out, usecols=["session_id"])["session_id"].astype(str)):
        sys.exit(f"Sesi {args.session} sudah ada di {out}. Pakai ID lain.")

    agg = WindowAggregator()
    agg.start_session(args.session)

    def on_message(client, userdata, msg):
        data = json.loads(msg.payload)
        (agg.add_sensor if msg.topic == TOPIC_SENSOR else agg.add_vision)(data)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"focusbuddy-rec-{args.session}")
    client.on_message = on_message
    client.connect(args.broker, args.port)
    client.subscribe([(TOPIC_SENSOR, 0), (TOPIC_VISION, 0)])
    client.loop_start()

    rows, end = [], time.time() + args.minutes * 60
    print(f"Merekam {args.label} sesi {args.session} selama {args.minutes} menit. Perankan skenarionya sekarang.")
    while time.time() < end:
        row = agg.flush_if_due()
        if row:
            if row["n_sensor"] == 0 or row["n_vision"] == 0:
                print(f"  window {row['window_start_s']:>5.0f} s dilewati: sensor={row['n_sensor']} vision={row['n_vision']}")
            else:
                row["label"] = args.label
                rows.append(row)
                print(f"  window {row['window_start_s']:>5.0f} s  HP terlihat {row['phone_frames_ratio']:.0%}")
        time.sleep(0.2)
    client.loop_stop()

    df = pd.DataFrame(rows, columns=[*META_COLUMNS, *FEATURES, "label"])
    out.parent.mkdir(exist_ok=True)
    df.to_csv(out, mode="a", header=not out.exists(), index=False)
    print(f"{len(df)} window ditambahkan ke {out}")


if __name__ == "__main__":
    main()
