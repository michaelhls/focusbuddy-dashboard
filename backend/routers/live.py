"""Data langsung dari alat: snapshot lewat HTTP dan aliran lewat WebSocket.

WebSocket /api/live/ws
    1. Sambungkan, lalu kirim pesan pertama {"type": "auth", "token": "<token akses>"} dalam 10 detik.
       Token tidak ditaruh di URL supaya tidak tercatat di log server.
    2. Server membalas {"type": "snapshot", ...}, lalu mengirim "sensor", "vision", "prediction",
       "event" (kejadian sesi milikmu), dan "session" (sesimu dimulai/dijeda/diakhiri di tab lain).
    3. Kirim {"type": "ping"} kapan saja, server membalas {"type": "pong"}.
    Token salah atau tidak dikirim: koneksi ditutup dengan kode 1008.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect, status

from ..core.errors import ApiError
from ..deps import Clock, CurrentUser, user_from_token
from ..schemas.common import error_responses
from ..schemas.live import DeviceInfo, LiveSnapshot

router = APIRouter(tags=["Alat"])
log = logging.getLogger("focusbuddy.api")

AUTH_TIMEOUT_S = 10.0


def snapshot(app: Any, now_ts: float) -> LiveSnapshot:
    return LiveSnapshot.model_validate(app.state.live.snapshot(now_ts, app.state.settings.target))


def device_info(request: Request, now: datetime) -> DeviceInfo:
    settings = request.app.state.settings
    live = request.app.state.live
    ts = now.timestamp()
    return DeviceInfo(
        name=settings.device_name,
        firmware=settings.device_firmware,
        online=live.online(ts),
        mqtt_enabled=live.mqtt_enabled,
        broker_connected=live.broker_connected,
        devices=live.devices(ts),
        stats=live.ingest_stats(),
    )


@router.get("/live", response_model=LiveSnapshot, responses=error_responses(401), summary="Kondisi alat saat ini")
async def live_snapshot(request: Request, _user: CurrentUser, clock: Clock) -> LiveSnapshot:
    return snapshot(request.app, clock().timestamp())


@router.get(
    "/device",
    response_model=DeviceInfo,
    responses=error_responses(401),
    summary="Status perangkat",
    description="Termasuk jumlah pesan yang ditolak dan alasan terakhirnya, untuk membantu tim hardware.",
)
async def device(request: Request, _user: CurrentUser, clock: Clock) -> DeviceInfo:
    return device_info(request, clock())


async def _authenticate(ws: WebSocket) -> int | None:
    try:
        raw = await asyncio.wait_for(ws.receive_text(), timeout=AUTH_TIMEOUT_S)
        msg = json.loads(raw)
    except (TimeoutError, json.JSONDecodeError, KeyError, WebSocketDisconnect):
        return None
    if not isinstance(msg, dict) or msg.get("type") != "auth" or not isinstance(msg.get("token"), str):
        return None
    app = ws.app
    try:
        async with app.state.sessionmaker() as db:
            user = await user_from_token(db, msg["token"], app.state.jwt_secret)
    except ApiError:
        return None
    return user.id


async def _pump(ws: WebSocket, queue: asyncio.Queue[dict[str, Any]]) -> None:
    while True:
        await ws.send_json(await queue.get())


async def _listen(ws: WebSocket, queue: asyncio.Queue[dict[str, Any]]) -> None:
    hub = ws.app.state.hub
    while True:
        try:
            msg = json.loads(await ws.receive_text())
        except (json.JSONDecodeError, KeyError):  # KeyError: frame biner, bukan teks
            msg = None
        now = ws.app.state.clock()
        if isinstance(msg, dict) and msg.get("type") == "ping":
            hub.put(queue, hub.message("pong", None, now))
        else:
            hub.put(queue, hub.message("error", {"detail": 'Pesan tidak dikenal. Kirim {"type": "ping"}.'}, now))


@router.websocket("/live/ws")
async def live_ws(ws: WebSocket) -> None:
    await ws.accept()
    user_id = await _authenticate(ws)
    if user_id is None:
        # Klien bisa saja sudah memutus sambungan sebelum mengirim token.
        with contextlib.suppress(RuntimeError, WebSocketDisconnect):
            await ws.close(
                code=status.WS_1008_POLICY_VIOLATION, reason="Token tidak valid. Masuk lagi lalu sambungkan ulang."
            )
        return
    app = ws.app
    hub = app.state.hub
    queue = hub.subscribe(user_id)
    try:
        now = app.state.clock()
        await ws.send_json(hub.message("snapshot", snapshot(app, now.timestamp()).model_dump(mode="json"), now))
        tasks = {asyncio.create_task(_pump(ws, queue)), asyncio.create_task(_listen(ws, queue))}
        done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        for task in pending:
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect):
                await task
        for task in done:
            if (exc := task.exception()) and not isinstance(exc, WebSocketDisconnect):
                log.debug("WebSocket ditutup: %r", exc)
    except WebSocketDisconnect:
        pass
    finally:
        hub.unsubscribe(queue)
