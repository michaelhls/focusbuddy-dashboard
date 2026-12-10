"""Kontrak pesan MQTT (README root): contoh resmi harus lolos, pesan rusak harus ditolak dengan alasan jelas."""

from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from backend.iot.contract import (
    FACES,
    MAX_PAYLOAD_BYTES,
    CommandMessage,
    ContractError,
    PredictionMessage,
    SensorMessage,
    VisionMessage,
    parse_message,
)
from focusbuddy.config import CLASS_FACE, FEATURES, TOPIC_COMMAND, TOPIC_PREDICTION, TOPIC_SENSOR, TOPIC_VISION

from .helpers import prediction, sensor, vision


def _parse(topic: str, data: Any) -> Any:
    return parse_message(topic, json.dumps(data, allow_nan=True))


# ---------------------------------------------------------------------------
# Contoh di README harus lolos
# ---------------------------------------------------------------------------
def test_readme_sensor_example() -> None:
    msg = _parse(TOPIC_SENSOR, sensor())
    assert isinstance(msg, SensorMessage)
    assert (msg.session_id, msg.timer_state, msg.light, msg.dock) == ("S07", "running", 2310.0, 1)


def test_readme_vision_example() -> None:
    msg = _parse(TOPIC_VISION, vision())
    assert isinstance(msg, VisionMessage) and msg.label == "phone_visible"


def test_readme_prediction_example() -> None:
    msg = _parse(TOPIC_PREDICTION, prediction("MODERATE"))
    assert isinstance(msg, PredictionMessage)
    assert msg.label == "MODERATE" and msg.proba["MODERATE"] == 0.79


def test_inference_service_output_with_all_features() -> None:
    feats = {k: 0.0 for k in FEATURES}
    feats["dock_ratio"] = float("nan")  # inference_service mengirim null, tapi NaN juga diterima
    msg = _parse(TOPIC_PREDICTION, prediction(features=feats))
    assert msg.features["dock_ratio"] is None
    assert set(msg.features) == set(FEATURES)


def test_fake_publisher_vision_with_partial_scores() -> None:
    # tools/mqtt_fake_publisher.py hanya mengirim skor phone_visible
    msg = _parse(TOPIC_VISION, {"label": "book_only", "scores": {"phone_visible": 0.08}})
    assert msg.scores == {"phone_visible": 0.08}


def test_minimal_sensor_uses_defaults() -> None:
    msg = _parse(TOPIC_SENSOR, {})
    assert msg.timer_state == "running" and msg.session_id is None and msg.dock is None


def test_extra_fields_from_new_firmware_are_ignored() -> None:
    msg = _parse(TOPIC_SENSOR, sensor(battery=87, rssi=-60))
    assert not hasattr(msg, "battery")


def test_nan_reading_becomes_none() -> None:
    msg = _parse(TOPIC_SENSOR, sensor(temperature=float("nan"), humidity=None))
    assert msg.temperature is None and msg.humidity is None


def test_json_true_counts_as_dock_bit() -> None:
    assert _parse(TOPIC_SENSOR, sensor(dock=True)).dock == 1


def test_messages_are_immutable() -> None:
    msg = _parse(TOPIC_SENSOR, sensor())
    with pytest.raises(ValidationError):
        msg.light = 1  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Pesan rusak harus ditolak
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("over", "field"),
    [
        ({"light": -1}, "light"),
        ({"light": 4096}, "light"),
        ({"light": "2310"}, "light"),  # angka dalam string
        ({"light": float("inf")}, "light"),
        ({"temperature": 81}, "temperature"),
        ({"temperature": -41}, "temperature"),
        ({"humidity": 100.5}, "humidity"),
        ({"motion": 2}, "motion"),
        ({"dock": "1"}, "dock"),
        ({"dock": -1}, "dock"),
        ({"timer_state": "stopped"}, "timer_state"),
        ({"elapsed_s": -1}, "elapsed_s"),
        ({"elapsed_s": 24 * 3600 + 1}, "elapsed_s"),
        ({"duration_s": "1500"}, "duration_s"),
        ({"session_id": "S 07"}, "session_id"),
        ({"session_id": "x" * 33}, "session_id"),
        ({"session_id": ""}, "session_id"),
        ({"session_id": 7}, "session_id"),
        ({"session_id": "S07<script>"}, "session_id"),
    ],
)
def test_bad_sensor(over: dict[str, Any], field: str) -> None:
    with pytest.raises(ContractError) as err:
        _parse(TOPIC_SENSOR, sensor(**over))
    assert field in str(err.value)


@pytest.mark.parametrize(
    "data",
    [
        {"label": "cat"},
        {"label": "PHONE_VISIBLE"},
        {},
        {"label": "empty", "scores": {"phone_visible": 1.2}},
        {"label": "empty", "scores": {"phone_visible": -0.1}},
        {"label": "empty", "scores": {"dog": 0.5}},
        {"label": "empty", "scores": [0.1, 0.2]},
        {"label": "empty", "scores": {"phone_visible": 0.5, "book_only": 0.5, "empty": 0.5}},  # jumlah 1,5
    ],
)
def test_bad_vision(data: dict[str, Any]) -> None:
    with pytest.raises(ContractError):
        _parse(TOPIC_VISION, data)


def test_vision_sum_message_is_helpful() -> None:
    with pytest.raises(ContractError, match="sekitar 1"):
        _parse(TOPIC_VISION, {"label": "empty", "scores": {"phone_visible": 0.5, "book_only": 0.5, "empty": 0.5}})


@pytest.mark.parametrize(
    ("over", "needle"),
    [
        ({"label": "VERY_HIGH"}, "label"),
        ({"label": "low"}, "label"),
        ({"window_start_s": -10}, "window_start_s"),
        ({"window_start_s": None}, "window_start_s"),
        ({"proba": {"LOW": 0.5, "MODERATE": 0.3, "HIGH": 0.5}}, "sekitar 1"),
        ({"proba": {"LOW": 1.5}}, "proba"),
        ({"proba": {"EXTREME": 0.5}}, "proba"),
        ({"label": "HIGH", "proba": {"LOW": 0.8, "MODERATE": 0.15, "HIGH": 0.05}}, "argmax"),
        ({"features": {"phone_ratio": 0.3}}, "phone_ratio"),
        ({"features": {"dock_pickups": "2"}}, "features"),
        ({"features": {"light_mean": float("inf")}}, "features"),
    ],
)
def test_bad_prediction(over: dict[str, Any], needle: str) -> None:
    with pytest.raises(ContractError) as err:
        _parse(TOPIC_PREDICTION, prediction(**over))
    assert needle in str(err.value)


def test_missing_window_start() -> None:
    data = prediction()
    del data["window_start_s"]
    with pytest.raises(ContractError, match="Wajib diisi"):
        _parse(TOPIC_PREDICTION, data)


def test_prediction_without_proba_is_allowed() -> None:
    msg = _parse(TOPIC_PREDICTION, prediction(proba={}))
    assert msg.proba == {}


def test_prediction_tie_is_allowed() -> None:
    msg = _parse(TOPIC_PREDICTION, prediction("MODERATE", proba={"LOW": 0.45, "MODERATE": 0.45, "HIGH": 0.1}))
    assert msg.label == "MODERATE"


# ---------------------------------------------------------------------------
# Lapisan transport
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("topic", "payload", "needle"),
    [
        ("focusbuddy/unknown", b"{}", "tidak dikenal"),
        (
            TOPIC_COMMAND,
            b"{}",
            "tidak dikenal",
        ),  # backend tidak menerima perintah, hanya inference service yang mengirim
        (TOPIC_SENSOR, b"\xff\xfe\x00", "UTF-8"),
        (TOPIC_SENSOR, b"{bukan json", "JSON"),
        (TOPIC_SENSOR, b"", "JSON"),
        (TOPIC_SENSOR, b"[1, 2, 3]", "objek JSON"),
        (TOPIC_SENSOR, b'"halo"', "objek JSON"),
        (TOPIC_SENSOR, b"null", "objek JSON"),
        (TOPIC_SENSOR, b"[" * 8_000 + b"]" * 8_000, "objek JSON"),  # sangat bersarang: ditolak, tidak crash
    ],
)
def test_transport_errors(topic: str, payload: bytes, needle: str) -> None:
    with pytest.raises(ContractError, match=needle):
        parse_message(topic, payload)


def test_payload_too_large() -> None:
    payload = json.dumps(sensor(padding="x" * MAX_PAYLOAD_BYTES))
    with pytest.raises(ContractError, match="terlalu besar"):
        parse_message(TOPIC_SENSOR, payload)


def test_error_lists_at_most_three_problems() -> None:
    bad = sensor(light=-1, temperature=200, humidity=200, motion=5, dock=5)
    with pytest.raises(ContractError) as err:
        _parse(TOPIC_SENSOR, bad)
    assert str(err.value).count(";") == 2


# ---------------------------------------------------------------------------
# Perintah ke ESP32
# ---------------------------------------------------------------------------
def test_command_faces_match_config() -> None:
    assert set(CLASS_FACE.values()) <= set(FACES)
    assert {"done", "idle"} <= set(FACES)


def test_command_roundtrip() -> None:
    cmd = CommandMessage(level="HIGH", face="worried", buzz=True)
    assert json.loads(cmd.model_dump_json()) == {"level": "HIGH", "face": "worried", "buzz": True}


@pytest.mark.parametrize(
    "data",
    [
        {"level": "HIGH", "face": "angry", "buzz": True},
        {"level": "EXTREME", "face": "worried", "buzz": True},
        {"level": "HIGH", "face": "worried", "buzz": 1},
        {"level": "HIGH", "face": "worried"},
        {"level": "HIGH", "face": "worried", "buzz": True, "extra": 1},
    ],
)
def test_bad_command(data: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        CommandMessage.model_validate(data)
