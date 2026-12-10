"""Fixture bersama.

Tiap tes memakai database SQLite baru di folder sementara dan jam palsu (FakeClock),
jadi lama sesi bisa "dimajukan" tanpa menunggu.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.core.settings import Settings
from backend.main import create_app

from .helpers import PASSWORD, FakeClock, make_settings


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture
def client(settings: Settings, clock: FakeClock) -> Iterator[TestClient]:
    with TestClient(create_app(settings, clock=clock)) as c:
        yield c


Register = Callable[..., dict[str, str]]


@pytest.fixture
def register(client: TestClient) -> Register:
    """Daftar akun lalu kembalikan header Authorization-nya."""

    def _register(
        email: str = "princess@contoh.com", name: str = "Princess", password: str = PASSWORD
    ) -> dict[str, str]:
        r = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
        assert r.status_code == 201, r.text
        return {"Authorization": f"Bearer {r.json()['accessToken']}"}

    return _register


@pytest.fixture
def auth(register: Register) -> dict[str, str]:
    return register()
