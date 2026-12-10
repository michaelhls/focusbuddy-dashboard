"""Langganan broker MQTT lalu teruskan pesan alat ke Ingestor.

paho-mqtt memanggil callback dari thread-nya sendiri. Pesan dipindah ke event loop asyncio lewat
antrean, jadi status langsung dan database hanya disentuh dari satu tempat.

Aktif kalau FB_MQTT_ENABLED=true. Broker yang mati tidak membuat backend gagal jalan: paho mencoba
menyambung ulang tiap 1-30 detik, dan statusnya terlihat di GET /api/device.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Any

from focusbuddy.config import TOPIC_COMMAND, TOPIC_PREDICTION, TOPIC_SENSOR, TOPIC_VISION

from ..core.clock import utcnow
from ..core.settings import Settings
from .contract import CommandMessage
from .ingest import Ingestor
from .live import LiveState

log = logging.getLogger("focusbuddy.iot")

SUBSCRIBE_TOPICS = (TOPIC_SENSOR, TOPIC_VISION, TOPIC_PREDICTION)
ClientFactory = Callable[[], Any]


def default_client_factory() -> Any:
    import paho.mqtt.client as mqtt

    return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"focusbuddy-backend-{uuid.uuid4().hex[:6]}")


class MqttBridge:
    def __init__(
        self,
        settings: Settings,
        ingestor: Ingestor,
        live: LiveState,
        *,
        client_factory: ClientFactory | None = None,
        clock: Callable[[], datetime] = utcnow,
    ) -> None:
        self.host = settings.mqtt_host
        self.port = settings.mqtt_port
        self.username = settings.mqtt_username
        self.password = settings.mqtt_password.get_secret_value()
        self.queue_size = settings.ingest_queue_size
        self.ingestor = ingestor
        self.live = live
        self.clock = clock
        self._factory = client_factory or default_client_factory
        self._client: Any = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._queue: asyncio.Queue[tuple[str, bytes, datetime]] | None = None
        self._consumer: asyncio.Task[None] | None = None

    # -- dipanggil dari event loop ------------------------------------------------
    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._queue = asyncio.Queue(maxsize=self.queue_size)
        self._consumer = asyncio.create_task(self._consume(), name="mqtt-consumer")
        client = self._factory()
        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        if self.username:
            client.username_pw_set(self.username, self.password or None)
        client.reconnect_delay_set(1, 30)
        self._client = client
        try:
            client.connect_async(self.host, self.port, keepalive=30)
            client.loop_start()
        except Exception as exc:
            error = (
                f"Broker {self.host}:{self.port} belum bisa dihubungi. Pastikan Mosquitto sudah jalan "
                f"dan FB_MQTT_HOST benar. Detail: {exc}"
            )
            self.live.set_broker(False, error)
            log.warning(error)

    async def stop(self) -> None:
        if self._client is not None:
            with contextlib.suppress(Exception):
                self._client.loop_stop()
                self._client.disconnect()
        if self._consumer is not None:
            self._consumer.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._consumer
        self._loop = None

    async def drain(self) -> None:
        """Tunggu sampai semua pesan di antrean selesai diproses (dipakai tes)."""
        if self._queue is not None:
            await self._queue.join()

    def publish_command(self, cmd: CommandMessage) -> bool:
        """Kirim perintah ke ESP32 lewat focusbuddy/command.

        Belum dipanggil route mana pun: saat ini perintah dikirim services/inference_service.py.
        Disiapkan kalau nanti dashboard perlu memerintah alat sendiri (mis. wajah "done" saat sesi
        diakhiri dari web). Kabari tim hardware dulu sebelum memakainya.
        """
        if self._client is None or not self.live.broker_connected:
            return False
        info = self._client.publish(TOPIC_COMMAND, cmd.model_dump_json(), qos=0)
        return getattr(info, "rc", 1) == 0

    async def _consume(self) -> None:
        assert self._queue is not None
        while True:
            topic, payload, at = await self._queue.get()
            try:
                await self.ingestor.handle_raw(topic, payload, at)
            except Exception:
                log.exception("Gagal memproses pesan %s", topic)
            finally:
                self._queue.task_done()

    def _enqueue(self, topic: str, payload: bytes, at: datetime) -> None:
        assert self._queue is not None
        try:
            self._queue.put_nowait((topic, payload, at))
        except asyncio.QueueFull:
            self.live.dropped += 1

    # -- callback paho (jalan di thread paho) --------------------------------------
    def _call_soon(self, fn: Callable[..., Any], *args: Any) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        with contextlib.suppress(RuntimeError):  # loop sudah berhenti saat backend dimatikan
            loop.call_soon_threadsafe(fn, *args)

    def _on_connect(self, client: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        if getattr(reason_code, "is_failure", False):
            error = (
                f"Broker menolak sambungan ({reason_code}). "
                "Cek FB_MQTT_USERNAME/FB_MQTT_PASSWORD dan listener di mosquitto.conf."
            )
            self._call_soon(self.live.set_broker, False, error)
            return
        client.subscribe([(topic, 0) for topic in SUBSCRIBE_TOPICS])
        self._call_soon(self.live.set_broker, True, None)

    def _on_disconnect(self, client: Any, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        self._call_soon(self.live.set_broker, False, "Sambungan ke broker terputus, mencoba menyambung ulang…")

    def _on_message(self, client: Any, userdata: Any, msg: Any) -> None:
        self._call_soon(self._enqueue, str(msg.topic), bytes(msg.payload), self.clock())
