"""Buat CSV contoh SINTETIS untuk mencoba tampilan dashboard.

BUKAN dataset untuk training/laporan. Guideline SIC mewajibkan data asli dari sensor.
Format kolomnya sama dengan output tools/record_dataset.py.

    python tools/make_demo_csv.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from focusbuddy.config import CLASSES, WINDOW_S  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "demo_synthetic_dev_only.csv"
SESSIONS_PER_CLASS, WINDOWS_PER_SESSION = 6, 18  # 18 x 10 s = 3 menit per sesi

PROFILE = {  # (phone_ratio, dock_ratio, book_ratio) rata-rata per kelas
    "LOW": (0.03, 0.97, 0.80),
    "MODERATE": (0.28, 0.75, 0.50),
    "HIGH": (0.75, 0.20, 0.20),
}


def main() -> None:
    rng = np.random.default_rng(42)
    rows, sid = [], 0
    for cls in CLASSES:
        for _ in range(SESSIONS_PER_CLASS):
            sid += 1
            light_base = rng.uniform(1700, 2700)  # sengaja tidak terkait kelas
            temp_base, hum_base = rng.uniform(27, 31), rng.uniform(60, 80)
            phone, dock, book = PROFILE[cls]
            for w in range(WINDOWS_PER_SESSION):
                p = float(np.clip(rng.normal(phone, 0.12), 0, 1))
                score_mean = float(np.clip(p * 0.8 + rng.normal(0.08, 0.05), 0, 1))
                rows.append(
                    {
                        "session_id": f"S{sid:02d}",
                        "window_start_s": w * WINDOW_S,
                        "phone_frames_ratio": round(p, 3),
                        "phone_score_mean": round(score_mean, 3),
                        "phone_score_max": round(float(np.clip(score_mean + rng.uniform(0.05, 0.3), 0, 1)), 3),
                        "book_frames_ratio": round(float(np.clip(rng.normal(book, 0.12), 0, 1 - p)), 3),
                        "dock_ratio": round(float(np.clip(rng.normal(dock, 0.12), 0, 1)), 3),
                        "dock_pickups": int(rng.poisson({"LOW": 0.05, "MODERATE": 0.6, "HIGH": 0.3}[cls])),
                        "motion_count": int(rng.poisson({"LOW": 1.0, "MODERATE": 2.0, "HIGH": 2.5}[cls])),
                        "light_mean": round(light_base + rng.normal(0, 25), 1),
                        "light_std": round(abs(rng.normal(12, 5)), 2),
                        "temperature": round(temp_base + rng.normal(0, 0.15), 2),
                        "humidity": round(hum_base + rng.normal(0, 0.6), 1),
                        "label": cls,
                    }
                )
    OUT.parent.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(f"{len(rows)} baris sintetis -> {OUT}")


if __name__ == "__main__":
    main()
