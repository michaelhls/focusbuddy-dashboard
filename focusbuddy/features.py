"""Hitung fitur per window dari stream sensor + vision.

Dipakai oleh DUA tempat supaya training dan inference identik:
- tools/record_dataset.py      (rekam dataset berlabel ke CSV)
- services/inference_service.py (prediksi live)
"""

from __future__ import annotations

import math
import statistics
import time
from dataclasses import dataclass, field

from .config import FEATURES, WINDOW_S


def _mean(values: list[float]) -> float:
    clean = [v for v in values if v is not None and not math.isnan(v)]
    return float(statistics.fmean(clean)) if clean else float("nan")


def _std(values: list[float]) -> float:
    clean = [v for v in values if v is not None and not math.isnan(v)]
    return float(statistics.pstdev(clean)) if len(clean) > 1 else 0.0


def _num(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass
class WindowAggregator:
    """Kumpulkan pesan selama WINDOW_S detik, lalu keluarkan satu baris fitur.

    Waktu memakai jam laptop saat pesan diterima, jadi ESP32 tidak perlu jam/NTP
    (sistem tetap jalan tanpa internet).
    """

    window_s: float = WINDOW_S
    session_id: str = "S00"
    window_start: float | None = None
    session_start: float | None = None
    sensors: list[dict] = field(default_factory=list)
    visions: list[dict] = field(default_factory=list)
    last_dock: int | None = None
    last_motion: int | None = None

    def start_session(self, session_id: str, now: float | None = None) -> None:
        now = time.time() if now is None else now
        self.session_id = session_id
        self.session_start = now
        self.window_start = now
        self.sensors.clear()
        self.visions.clear()
        self.last_dock = None
        self.last_motion = None

    def add_sensor(self, msg: dict, now: float | None = None) -> None:
        self._ensure_started(now)
        self.sensors.append(msg)

    def add_vision(self, msg: dict, now: float | None = None) -> None:
        self._ensure_started(now)
        self.visions.append(msg)

    def _ensure_started(self, now: float | None) -> None:
        if self.window_start is None:
            self.start_session(self.session_id, now)

    def flush_if_due(self, now: float | None = None) -> dict | None:
        """Kembalikan baris fitur kalau window sudah penuh, selain itu None."""
        now = time.time() if now is None else now
        if self.window_start is None or now - self.window_start < self.window_s:
            return None
        row = self._compute()
        self.window_start += self.window_s
        self.sensors.clear()
        self.visions.clear()
        return row

    def _compute(self) -> dict:
        labels = [v.get("label") for v in self.visions]
        phone_scores = [
            _num((v.get("scores") or {}).get("phone_visible")) for v in self.visions
        ]
        n_vis = len(self.visions)

        docks = [int(s["dock"]) for s in self.sensors if s.get("dock") is not None]
        pickups, prev = 0, self.last_dock
        for d in docks:
            if prev == 1 and d == 0:
                pickups += 1
            prev = d
        if docks:
            self.last_dock = docks[-1]

        motions = [int(s["motion"]) for s in self.sensors if s.get("motion") is not None]
        rises, prev = 0, self.last_motion
        for m in motions:
            if m == 1 and prev in (0, None):
                rises += 1
            prev = m
        if motions:
            self.last_motion = motions[-1]

        lights = [_num(s.get("light")) for s in self.sensors]
        row = {
            "session_id": self.session_id,
            "window_start_s": round(self.window_start - (self.session_start or self.window_start), 1),
            "phone_frames_ratio": labels.count("phone_visible") / n_vis if n_vis else 0.0,
            "phone_score_mean": _mean(phone_scores) if n_vis else 0.0,
            "phone_score_max": max([p for p in phone_scores if p is not None], default=0.0),
            "book_frames_ratio": labels.count("book_only") / n_vis if n_vis else 0.0,
            "dock_ratio": statistics.fmean(docks) if docks else float("nan"),
            "dock_pickups": pickups,
            "motion_count": rises,
            "light_mean": _mean(lights),
            "light_std": _std(lights),
            "temperature": _mean([_num(s.get("temperature")) for s in self.sensors]),
            "humidity": _mean([_num(s.get("humidity")) for s in self.sensors]),
            "n_sensor": len(self.sensors),
            "n_vision": n_vis,
        }
        for key in FEATURES:
            row.setdefault(key, float("nan"))
        return row
