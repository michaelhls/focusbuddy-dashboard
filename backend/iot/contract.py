"""Kontrak pesan MQTT FocusBuddy sebagai model Pydantic.

Sumber: bagian "Kontrak pesan MQTT" di README.md root, plus kelas, fitur, dan topik dari focusbuddy/config.py.
Kalau kontrak berubah, ubah di sini dan kabari tim hardware, karena firmware ESP32 mengikuti bentuk ini.

Validasinya ketat (tipe dan rentang nilai), tapi kolom tambahan dari firmware diabaikan,
supaya firmware versi baru tidak langsung memutus backend.
"""

from __future__ import annotations

import json
import math
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    field_validator,
    model_validator,
)

from focusbuddy.config import CLASS_FACE, CLASSES, FEATURES, TOPIC_PREDICTION, TOPIC_SENSOR, TOPIC_VISION

from ..core.errors import describe_errors

MAX_PAYLOAD_BYTES = 16 * 1024
MAX_ELAPSED_S = 24 * 3600
PROBA_SUM_TOLERANCE = 0.05
VISION_LABELS = ("phone_visible", "book_only", "empty")  # kelas model Edge Impulse di ESP32-CAM
FACES = (*dict.fromkeys(CLASS_FACE.values()), "done", "idle")  # wajah OLED, lihat focusbuddy/pixel.py

Label = Literal[tuple(CLASSES)]  # type: ignore[valid-type]
VisionLabel = Literal[VISION_LABELS]  # type: ignore[valid-type]
Face = Literal[FACES]  # type: ignore[valid-type]
TimerState = Literal["idle", "running", "paused", "completed"]
Bit = Literal[0, 1]
DeviceSessionId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,32}$")]


def _nan_to_none(value: Any) -> Any:
    # json.loads menerima NaN (ArduinoJson menulisnya saat DHT gagal baca): anggap "tidak ada data".
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _reading(lo: float, hi: float) -> Any:
    return Annotated[Annotated[float, Field(ge=lo, le=hi, allow_inf_nan=False)] | None, BeforeValidator(_nan_to_none)]


Light = _reading(0, 4095)  # LDR, ADC 12-bit mentah
Temperature = _reading(-40, 80)  # DHT, °C
Humidity = _reading(0, 100)  # DHT, %RH
Seconds = Annotated[float, Field(ge=0, le=MAX_ELAPSED_S, allow_inf_nan=False)]
Probability = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
FeatureValue = Annotated[Annotated[float, Field(allow_inf_nan=False)] | None, BeforeValidator(_nan_to_none)]


def _check_total(values: dict[str, float], name: str) -> None:
    total = sum(values.values())
    if abs(total - 1) > PROBA_SUM_TOLERANCE:
        raise ValueError(f"Jumlah {name} harus sekitar 1 (sekarang {total:.2f}). Kirim hasil softmax model apa adanya.")


class _Message(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, frozen=True)


class SensorMessage(_Message):
    """focusbuddy/sensor: ESP32 DevKit -> laptop, ±1 kali per detik."""

    session_id: DeviceSessionId | None = None
    timer_state: TimerState = "running"
    elapsed_s: Seconds | None = None
    duration_s: Seconds | None = None
    light: Light = None
    temperature: Temperature = None
    humidity: Humidity = None
    motion: Bit | None = None  # status PIR saat itu
    dock: Bit | None = None  # 1 = HP di dok (IR mendeteksi), 0 = diangkat


class VisionMessage(_Message):
    """focusbuddy/vision: ESP32-CAM -> laptop, 1-3 kali per detik."""

    label: VisionLabel
    scores: dict[VisionLabel, Probability] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_scores(self) -> VisionMessage:
        if len(self.scores) == len(VISION_LABELS):
            _check_total(self.scores, "scores")
        return self


class PredictionMessage(_Message):
    """focusbuddy/prediction: inference service -> dashboard, tiap window (10 detik)."""

    session_id: DeviceSessionId | None = None
    window_start_s: Seconds
    label: Label
    proba: dict[Label, Probability] = Field(default_factory=dict)
    features: dict[str, FeatureValue] = Field(default_factory=dict)

    @field_validator("features")
    @classmethod
    def _known_features(cls, value: dict[str, float | None]) -> dict[str, float | None]:
        unknown = sorted(set(value) - set(FEATURES))
        if unknown:
            raise ValueError(
                f"Fitur tidak dikenal: {', '.join(unknown)}. "
                "Nama fitur harus sama dengan FEATURES di focusbuddy/config.py."
            )
        return value

    @model_validator(mode="after")
    def _check_proba(self) -> PredictionMessage:
        if not self.proba:
            return self
        if len(self.proba) == len(CLASSES):
            _check_total(self.proba, "proba")
        if self.proba.get(self.label, 0.0) < max(self.proba.values()) - 1e-6:
            raise ValueError(f"label {self.label} bukan kelas dengan peluang tertinggi. Kirim label = argmax(proba).")
        return self


class CommandMessage(_Message):
    """focusbuddy/command: inference service -> ESP32 DevKit. Dipakai MqttBridge.publish_command."""

    model_config = ConfigDict(extra="forbid")

    level: Label
    face: Face
    buzz: bool


Message = SensorMessage | VisionMessage | PredictionMessage
TOPIC_MODELS: dict[str, type[SensorMessage] | type[VisionMessage] | type[PredictionMessage]] = {
    TOPIC_SENSOR: SensorMessage,
    TOPIC_VISION: VisionMessage,
    TOPIC_PREDICTION: PredictionMessage,
}


class ContractError(ValueError):
    """Pesan alat tidak sesuai kontrak. Isinya bisa langsung dibaca tim hardware."""


def parse_message(topic: str, payload: bytes | str) -> Message:
    model = TOPIC_MODELS.get(topic)
    if model is None:
        raise ContractError(f"Topik '{topic}' tidak dikenal. Topik yang diterima: {', '.join(TOPIC_MODELS)}.")
    raw = payload.encode("utf-8") if isinstance(payload, str) else payload
    if len(raw) > MAX_PAYLOAD_BYTES:
        raise ContractError(f"Pesan terlalu besar ({len(raw)} byte, maksimal {MAX_PAYLOAD_BYTES}).")
    try:
        data = json.loads(raw.decode("utf-8"))
    except UnicodeDecodeError:
        raise ContractError("Pesan bukan teks UTF-8. Kirim JSON biasa.") from None
    except json.JSONDecodeError as exc:
        raise ContractError(f"Pesan bukan JSON yang valid (baris {exc.lineno}, kolom {exc.colno}).") from None
    except RecursionError:
        raise ContractError("JSON terlalu bersarang. Kirim objek datar sesuai kontrak.") from None
    if not isinstance(data, dict):
        raise ContractError('Pesan harus berupa objek JSON, mis. {"label": "empty"}.')
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        parts = [f"{e['field'] or 'pesan'}: {e['message']}" for e in describe_errors(exc.errors())[:3]]
        raise ContractError("; ".join(parts)) from None
