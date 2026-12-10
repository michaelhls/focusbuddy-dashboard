"""Bridge MQTT dengan klien paho palsu: tidak butuh broker sungguhan.

Callback dipanggil dari thread tes, sama seperti paho memanggilnya dari thread jaringannya sendiri.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.iot.contract import CommandMessage
from backend.iot.mqtt_bridge import SUBSCRIBE_TOPICS, MqttBridge
from backend.main import create_app
from focusbuddy.config import TOPIC_COMMAND, TOPIC_PREDICTION, TOPIC_SENSOR, TOPIC_VISION

from .helpers import FakeClock, make_settings, sensor

OK = SimpleNamespace(is_failure=False)
REFUSED = SimpleNamespace(is_failure=True, __str__=lambda self: "Not authorized")


class FakeClient:
    def __init__(self, fail_connect: bool = False) -> None:
        self.fail_connect = fail_connect
        self.connected_to: tuple[str, int] | None = None
        self.credentials: tuple[str, str | None] | None = None
        self.subscribed: list[tuple[str, int]] = []
        self.published: list[tuple[str, str]] = []
        self.loop_running = False
        self.disconnected = False

    def username_pw_set(self, username: str, password: str | None) -> None:
        self.credentials = (username, password)

    def reconnect_delay_set(self, min_delay: int, max_delay: int) -> None:
        pass

    def connect_async(self, host: str, port: int, keepalive: int) -> None:
        if self.fail_connect:
            raise OSError("getaddrinfo failed")
        self.connected_to = (host, port)

    def loop_start(self) -> None:
        self.loop_running = True

    def loop_stop(self) -> None:
        self.loop_running = False

    def disconnect(self) -> None:
        self.disconnected = True

    def subscribe(self, topics: list[tuple[str, int]]) -> None:
        self.subscribed.extend(topics)

    def publish(self, topic: str, payload: str, qos: int = 0) -> Any:
        self.published.append((topic, payload))
        return SimpleNamespace(rc=0)


def _msg(topic: str, payload: Any) -> Any:
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return SimpleNamespace(topic=topic, payload=raw)


@pytest.fixture
def fake() -> FakeClient:
    return FakeClient()


@pytest.fixture
def mqtt_client(tmp_path: Path, clock: FakeClock, fake: FakeClient) -> Iterator[TestClient]:
    settings = make_settings(
        tmp_path,
        mqtt_enabled=True,
        mqtt_host="broker.lokal",
        mqtt_port=1884,
        mqtt_username="buddy",
        mqtt_password="rahasia",
        ingest_queue_size=10,
    )
    with TestClient(create_app(settings, clock=clock, mqtt_client_factory=lambda: fake)) as c:
        yield c


def _bridge(c: TestClient) -> MqttBridge:
    return c.app.state.bridge  # type: ignore[attr-defined,no-any-return]


def _process(c: TestClient) -> None:
    """Tunggu callback yang dijadwalkan dari thread tes selesai diproses di event loop."""
    c.portal.call(_bridge(c).drain)  # type: ignore[union-attr]


def _live(c: TestClient) -> Any:
    return c.app.state.live  # type: ignore[attr-defined]


def test_starts_and_stops_with_app(tmp_path: Path, clock: FakeClock, fake: FakeClient) -> None:
    settings = make_settings(tmp_path, mqtt_enabled=True, mqtt_username="buddy", mqtt_password="")
    with TestClient(create_app(settings, clock=clock, mqtt_client_factory=lambda: fake)):
        assert fake.connected_to == ("localhost", 1883) and fake.loop_running
        assert fake.credentials == ("buddy", None)
    assert not fake.loop_running and fake.disconnected


def test_connect_subscribes_contract_topics(mqtt_client: TestClient, fake: FakeClient) -> None:
    assert fake.credentials == ("buddy", "rahasia") and fake.connected_to == ("broker.lokal", 1884)
    _bridge(mqtt_client)._on_connect(fake, None, {}, OK, None)
    _process(mqtt_client)
    assert [t for t, _ in fake.subscribed] == list(SUBSCRIBE_TOPICS) == [TOPIC_SENSOR, TOPIC_VISION, TOPIC_PREDICTION]
    assert TOPIC_COMMAND not in SUBSCRIBE_TOPICS
    assert _live(mqtt_client).broker_connected is True


def test_refused_connection_shows_reason(mqtt_client: TestClient, fake: FakeClient) -> None:
    _bridge(mqtt_client)._on_connect(fake, None, {}, REFUSED, None)
    _process(mqtt_client)
    live = _live(mqtt_client)
    assert live.broker_connected is False and "FB_MQTT_USERNAME" in live.broker_error
    assert fake.subscribed == []


def test_disconnect_marks_broker_down(mqtt_client: TestClient, fake: FakeClient) -> None:
    bridge = _bridge(mqtt_client)
    bridge._on_connect(fake, None, {}, OK, None)
    bridge._on_disconnect(fake, None, {}, OK, None)
    _process(mqtt_client)
    assert _live(mqtt_client).broker_connected is False


def test_unreachable_broker_does_not_crash(tmp_path: Path, clock: FakeClock) -> None:
    broken = FakeClient(fail_connect=True)
    settings = make_settings(tmp_path, mqtt_enabled=True)
    with TestClient(create_app(settings, clock=clock, mqtt_client_factory=lambda: broken)) as c:
        assert c.get("/api/health").json()["brokerConnected"] is False
        assert "belum bisa dihubungi" in _live(c).broker_error


def test_messages_flow_into_live_state(mqtt_client: TestClient, fake: FakeClient) -> None:
    bridge = _bridge(mqtt_client)
    bridge._on_message(fake, None, _msg(TOPIC_SENSOR, sensor(light=1234)))
    bridge._on_message(fake, None, _msg(TOPIC_VISION, {"label": "phone_visible"}))
    _process(mqtt_client)
    live = _live(mqtt_client)
    assert live.sensor["light"] == 1234.0 and live.received == 2


def test_bad_message_does_not_stop_consumer(mqtt_client: TestClient, fake: FakeClient) -> None:
    bridge = _bridge(mqtt_client)
    for payload in (b"{rusak", b"\xff", json.dumps(sensor(light=-5)).encode()):
        bridge._on_message(fake, None, _msg(TOPIC_SENSOR, payload))
    bridge._on_message(fake, None, _msg("focusbuddy/lain", {}))
    bridge._on_message(fake, None, _msg(TOPIC_SENSOR, sensor(light=777)))
    _process(mqtt_client)
    live = _live(mqtt_client)
    assert live.invalid == 4 and live.received == 1 and live.sensor["light"] == 777.0
    assert "focusbuddy/lain" in live.last_error


def test_full_queue_counts_dropped(mqtt_client: TestClient) -> None:
    bridge = _bridge(mqtt_client)
    payload = json.dumps(sensor()).encode()

    def flood() -> None:  # jalan di event loop tanpa memberi kesempatan konsumen
        for _ in range(15):
            bridge._enqueue(TOPIC_SENSOR, payload, bridge.clock())

    mqtt_client.portal.call(flood)  # type: ignore[union-attr]
    _process(mqtt_client)
    assert _live(mqtt_client).dropped == 5 and _live(mqtt_client).received == 10


def test_publish_command(mqtt_client: TestClient, fake: FakeClient) -> None:
    bridge = _bridge(mqtt_client)
    cmd = CommandMessage(level="HIGH", face="worried", buzz=True)
    assert bridge.publish_command(cmd) is False  # belum tersambung
    bridge._on_connect(fake, None, {}, OK, None)
    _process(mqtt_client)
    assert bridge.publish_command(cmd) is True
    topic, payload = fake.published[-1]
    assert topic == TOPIC_COMMAND and json.loads(payload) == {"level": "HIGH", "face": "worried", "buzz": True}


def test_callback_after_shutdown_is_ignored(tmp_path: Path, clock: FakeClock, fake: FakeClient) -> None:
    settings = make_settings(tmp_path, mqtt_enabled=True)
    with TestClient(create_app(settings, clock=clock, mqtt_client_factory=lambda: fake)) as c:
        bridge = _bridge(c)
    bridge._on_message(fake, None, _msg(TOPIC_SENSOR, sensor()))  # tidak boleh melempar galat
    bridge._on_connect(fake, None, {}, OK, None)
