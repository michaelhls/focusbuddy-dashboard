"""Jalur yang jarang terjadi tapi harus aman: balapan permintaan, database gagal, upgrade hash, data lama."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.exc import OperationalError

from backend.db.models import Preference, User
from backend.iot.mqtt_bridge import default_client_factory
from backend.services import sessions as sessions_svc
from backend.services import users as users_svc

from .helpers import DEVICE, PASSWORD, FakeClock, assert_error, sensor, start_session


def _run(client: TestClient, fn: Any) -> Any:
    return client.portal.call(fn)  # type: ignore[union-attr]


def test_session_detail(client: TestClient, auth: dict[str, str], clock: FakeClock) -> None:
    sid = start_session(client, auth, method="bebas")["id"]
    clock.advance(600)
    ended = client.post(f"/api/sessions/{sid}/end", headers=auth).json()
    assert client.get(f"/api/sessions/{sid}", headers=auth).json() == ended


def test_concurrent_start_is_blocked_by_unique_index(
    client: TestClient, auth: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Pura-pura dua permintaan lolos pengecekan bersamaan: indeks unik di database harus menolak yang kedua.
    async def no_open(*_: Any) -> None:
        return None

    monkeypatch.setattr(sessions_svc, "get_open", no_open)
    start_session(client, auth)
    assert_error(client.post("/api/sessions", json={"method": "bebas"}, headers=auth), 409, "session_open")


def test_concurrent_register_is_blocked_by_unique_email(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def nobody(*_: Any) -> None:
        return None

    body = {"name": "Princess", "email": "princess@contoh.com", "password": PASSWORD}
    assert client.post("/api/auth/register", json=body).status_code == 201
    monkeypatch.setattr(users_svc, "get_by_email", nobody)
    assert_error(client.post("/api/auth/register", json=body), 409, "email_taken")


def test_login_upgrades_old_hash(client: TestClient, register: Any) -> None:
    register()
    login = {"email": "princess@contoh.com", "password": PASSWORD}
    client.app.state.settings.password_iterations = 2_000  # type: ignore[attr-defined]
    assert client.post("/api/auth/login", json=login).status_code == 200

    async def stored_hash() -> str:
        async with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
            user = await users_svc.get_by_email(db, "princess@contoh.com")
            return user.password_hash  # type: ignore[union-attr]

    assert _run(client, stored_hash).startswith("pbkdf2_sha256$2000$")
    assert client.post("/api/auth/login", json=login).status_code == 200


def test_missing_preferences_row_is_recreated(client: TestClient, auth: dict[str, str]) -> None:
    async def drop() -> None:
        async with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
            await db.execute(delete(Preference))
            await db.commit()

    _run(client, drop)
    assert client.get("/api/users/me/preferences", headers=auth).json()["preset"] == "25/5"


def test_naive_datetime_is_refused(client: TestClient) -> None:
    async def insert() -> None:
        async with client.app.state.sessionmaker() as db:  # type: ignore[attr-defined]
            db.add(User(name="X", email="x@contoh.com", password_hash="h", created_at=datetime(2026, 1, 1)))
            await db.commit()

    with pytest.raises(Exception, match="zona waktu"):
        _run(client, insert)


def test_database_failure_keeps_live_data(
    client: TestClient, auth: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    start_session(client, auth)

    async def broken(*_: Any) -> None:
        raise OperationalError("SELECT", {}, Exception("database is locked"))

    monkeypatch.setattr(sessions_svc, "attachable", broken)
    r = client.post("/api/iot/sensor", json=sensor(light=999), headers=DEVICE)
    assert r.status_code == 202 and r.json() == {"accepted": True, "stored": False, "sessionId": None}
    assert client.get("/api/live", headers=auth).json()["sensor"]["light"] == 999.0


def test_default_paho_client_is_v2() -> None:
    import paho.mqtt.client as mqtt

    client = default_client_factory()
    assert isinstance(client, mqtt.Client)
    assert client._callback_api_version == mqtt.CallbackAPIVersion.VERSION2
