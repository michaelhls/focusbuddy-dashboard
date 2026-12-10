"""Perilaku umum aplikasi: health, format galat, CORS, dokumentasi, dan web statis."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend.main import create_app

from .helpers import assert_error, make_settings


def test_health(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["database"] == "ok" and body["env"] == "test"
    assert body["time"] == "2026-12-11T02:00:00Z"


def test_health_reports_broken_database(client: TestClient) -> None:
    @asynccontextmanager
    async def broken() -> AsyncIterator[Any]:
        raise OperationalError("SELECT 1", {}, Exception("disk I/O error"))
        yield  # pragma: no cover

    client.app.state.sessionmaker = broken  # type: ignore[attr-defined]
    r = client.get("/api/health")
    assert r.status_code == 503 and r.json()["database"] == "error" and r.json()["status"] == "degraded"


def test_unknown_route_and_method(client: TestClient) -> None:
    assert_error(client.get("/api/tidak-ada"), 404, "not_found")
    assert_error(client.put("/api/auth/login", json={}), 405, "method_not_allowed")


def test_unexpected_error_is_hidden(tmp_path: Path) -> None:
    app = create_app(make_settings(tmp_path))

    @app.get("/api/_boom")
    async def boom() -> None:
        raise RuntimeError("rahasia internal")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/api/_boom")
    body = assert_error(r, 500, "internal_error")
    assert "rahasia internal" not in r.text and "log backend" in body["detail"]


def test_cors(client: TestClient) -> None:
    pre = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"}
    ok = client.options("/api/auth/login", headers={"Origin": "http://localhost", **pre})
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == "http://localhost"
    bad = client.options("/api/auth/login", headers={"Origin": "http://jahat.example", **pre})
    assert "access-control-allow-origin" not in bad.headers


def test_openapi_and_docs(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    for path in (
        "/api/auth/register",
        "/api/sessions",
        "/api/sessions/{session_id}/end",
        "/api/dashboard",
        "/api/live",
        "/api/iot/sensor",
        "/api/health",
    ):
        assert path in spec["paths"], path
    sensor_body = spec["paths"]["/api/iot/sensor"]["post"]["requestBody"]["content"]["application/json"]["schema"]
    assert "timer_state" in sensor_body["properties"]
    assert client.get("/docs").status_code == 200


def test_serves_web_folder(tmp_path: Path) -> None:
    with TestClient(create_app(make_settings(tmp_path, serve_web=True))) as c:
        page = c.get("/beranda.html")
        assert page.status_code == 200 and "text/html" in page.headers["content-type"]
        assert c.get("/").status_code == 200
        assert c.get("/api/health").status_code == 200  # API tetap didahulukan
        assert_error(c.get("/api/tidak-ada"), 404, "not_found")
        assert c.get("/../backend/.env").status_code == 404


def test_web_not_served_when_disabled(client: TestClient) -> None:
    assert client.get("/beranda.html").status_code == 404


def test_generated_secret_survives_restart(tmp_path: Path) -> None:
    settings = make_settings(tmp_path, secret_key="")
    body = {"name": "Princess", "email": "princess@contoh.com", "password": "rahasia123"}
    with TestClient(create_app(settings)) as c:
        token = c.post("/api/auth/register", json=body).json()["accessToken"]
    assert (tmp_path / "secret_key").is_file()
    with TestClient(create_app(settings)) as c:  # backend dijalankan ulang
        assert c.get("/api/users/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
