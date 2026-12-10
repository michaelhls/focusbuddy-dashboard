"""Siaran pesan ke semua WebSocket /api/live/ws yang tersambung.

Tiap koneksi punya antrean sendiri. Klien yang lambat kehilangan pesan lama, bukan menahan klien lain.
Pesan berbentuk {"type": "...", "data": {...}, "at": "<waktu UTC ISO>"}.
"""

from __future__ import annotations

import asyncio
import contextlib
from datetime import datetime
from typing import Any

from ..core.clock import iso_utc

QUEUE_SIZE = 100


class LiveHub:
    def __init__(self, queue_size: int = QUEUE_SIZE) -> None:
        self.queue_size = queue_size
        self._subs: dict[asyncio.Queue[dict[str, Any]], int] = {}

    def subscribe(self, user_id: int) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=self.queue_size)
        self._subs[queue] = user_id
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subs.pop(queue, None)

    def __len__(self) -> int:
        return len(self._subs)

    @staticmethod
    def message(type_: str, data: Any, at: datetime) -> dict[str, Any]:
        return {"type": type_, "data": data, "at": iso_utc(at)}

    @staticmethod
    def put(queue: asyncio.Queue[dict[str, Any]], message: dict[str, Any]) -> None:
        if queue.full():
            with contextlib.suppress(asyncio.QueueEmpty):
                queue.get_nowait()  # buang pesan paling lama
        queue.put_nowait(message)

    def publish(self, type_: str, data: Any, *, at: datetime, user_id: int | None = None) -> int:
        """Kirim ke semua (user_id None) atau hanya ke pengguna tertentu. Kembalikan jumlah penerima."""
        message = self.message(type_, data, at)
        sent = 0
        for queue, owner in list(self._subs.items()):
            if user_id is not None and owner != user_id:
                continue
            self.put(queue, message)
            sent += 1
        return sent
