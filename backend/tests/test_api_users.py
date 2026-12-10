"""Profil, ganti sandi, dan preferensi: /api/users/me."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from .conftest import Register
from .helpers import PASSWORD, assert_error

DEFAULT_PREFS = {"buzzer": True, "daily": True, "method": "pomodoro", "preset": "25/5", "cycles": 4}


class TestProfile:
    def test_me(self, client: TestClient, auth: dict[str, str]) -> None:
        r = client.get("/api/users/me", headers=auth)
        assert r.status_code == 200 and r.json()["name"] == "Princess"

    def test_rename(self, client: TestClient, auth: dict[str, str]) -> None:
        r = client.patch("/api/users/me", json={"name": "  Aurora  "}, headers=auth)
        assert r.status_code == 200 and r.json()["name"] == "Aurora"
        assert client.get("/api/users/me", headers=auth).json()["name"] == "Aurora"

    @pytest.mark.parametrize(
        "body", [{}, {"name": "A"}, {"name": None}, {"email": "baru@contoh.com"}, {"name": "Ok", "x": 1}]
    )
    def test_rename_invalid(self, client: TestClient, auth: dict[str, str], body: dict[str, Any]) -> None:
        assert_error(client.patch("/api/users/me", json=body, headers=auth), 422, "validation_error")

    def test_users_are_isolated(self, client: TestClient, register: Register) -> None:
        a = register("a@contoh.com", "Ani")
        b = register("b@contoh.com", "Budi")
        client.patch("/api/users/me", json={"name": "Ani Baru"}, headers=a)
        assert client.get("/api/users/me", headers=b).json()["name"] == "Budi"


class TestPassword:
    def _change(self, client: TestClient, auth: dict[str, str], current: str, new: str) -> Any:
        return client.post(
            "/api/users/me/password", json={"currentPassword": current, "newPassword": new}, headers=auth
        )

    def test_change_revokes_old_tokens(self, client: TestClient, auth: dict[str, str]) -> None:
        r = self._change(client, auth, PASSWORD, "sandibaru456")
        assert r.status_code == 200
        new_auth = {"Authorization": f"Bearer {r.json()['accessToken']}"}
        assert_error(client.get("/api/users/me", headers=auth), 401, "token_revoked")
        assert client.get("/api/users/me", headers=new_auth).status_code == 200
        login = client.post("/api/auth/login", json={"email": "princess@contoh.com", "password": "sandibaru456"})
        assert login.status_code == 200
        old = client.post("/api/auth/login", json={"email": "princess@contoh.com", "password": PASSWORD})
        assert old.status_code == 401

    def test_wrong_current(self, client: TestClient, auth: dict[str, str]) -> None:
        assert_error(self._change(client, auth, "salah1234", "sandibaru456"), 400, "wrong_password")
        assert client.get("/api/users/me", headers=auth).status_code == 200  # token lama masih berlaku

    def test_same_as_old(self, client: TestClient, auth: dict[str, str]) -> None:
        body = assert_error(self._change(client, auth, PASSWORD, PASSWORD), 422, "validation_error")
        assert "berbeda" in body["errors"][0]["message"]

    def test_new_too_short(self, client: TestClient, auth: dict[str, str]) -> None:
        assert_error(self._change(client, auth, PASSWORD, "pendek"), 422, "validation_error")

    def test_snake_case_body_accepted(self, client: TestClient, auth: dict[str, str]) -> None:
        r = client.post(
            "/api/users/me/password", json={"current_password": PASSWORD, "new_password": "sandibaru456"}, headers=auth
        )
        assert r.status_code == 200


class TestPreferences:
    def test_defaults(self, client: TestClient, auth: dict[str, str]) -> None:
        assert client.get("/api/users/me/preferences", headers=auth).json() == DEFAULT_PREFS

    def test_partial_update(self, client: TestClient, auth: dict[str, str]) -> None:
        r = client.patch("/api/users/me/preferences", json={"buzzer": False, "preset": "50/10"}, headers=auth)
        assert r.status_code == 200
        assert r.json() == {**DEFAULT_PREFS, "buzzer": False, "preset": "50/10"}
        assert client.get("/api/users/me/preferences", headers=auth).json()["preset"] == "50/10"

    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"buzzer": None},
            {"buzzer": "true"},
            {"buzzer": 1},
            {"method": "santai"},
            {"preset": "30/5"},
            {"cycles": 0},
            {"cycles": 13},
            {"cycles": "4"},
            {"cycles": 4.0},
            {"theme": "dark"},
        ],
    )
    def test_invalid(self, client: TestClient, auth: dict[str, str], body: dict[str, Any]) -> None:
        assert_error(client.patch("/api/users/me/preferences", json=body, headers=auth), 422, "validation_error")
        assert client.get("/api/users/me/preferences", headers=auth).json() == DEFAULT_PREFS

    def test_null_message_names_the_field(self, client: TestClient, auth: dict[str, str]) -> None:
        body = client.patch("/api/users/me/preferences", json={"daily": None}, headers=auth).json()
        assert "daily tidak boleh null" in body["errors"][0]["message"]

    def test_requires_login(self, client: TestClient) -> None:
        assert_error(client.get("/api/users/me/preferences"), 401, "not_authenticated")
