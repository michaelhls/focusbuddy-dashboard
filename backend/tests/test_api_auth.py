"""POST /api/auth/register, /api/auth/login, dan perlindungan token."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient

from backend.core.security import create_access_token

from .conftest import Register
from .helpers import PASSWORD, TEST_SECRET, assert_error

NEW = {"name": "Princess", "email": "princess@contoh.com", "password": PASSWORD}


def _register(client: TestClient, **over: Any) -> Any:
    return client.post("/api/auth/register", json={**NEW, **over})


def _fields(body: dict[str, Any]) -> dict[str, str]:
    return {e["field"]: e["message"] for e in body["errors"]}


class TestRegister:
    def test_success_shape(self, client: TestClient) -> None:
        r = _register(client)
        assert r.status_code == 201
        body = r.json()
        assert set(body) == {"accessToken", "tokenType", "expiresIn", "user"}
        assert body["tokenType"] == "bearer" and body["expiresIn"] == 7 * 24 * 3600
        assert set(body["user"]) == {"id", "name", "email", "role", "createdAt"}
        assert body["user"]["role"] == "Pelajar"
        assert "password" not in r.text and "pbkdf2" not in r.text

    def test_email_normalized_and_name_trimmed(self, client: TestClient) -> None:
        r = _register(client, email="  Princess@Contoh.COM ", name="  Princess Aurora  ")
        assert r.json()["user"]["email"] == "princess@contoh.com"
        assert r.json()["user"]["name"] == "Princess Aurora"

    def test_duplicate_email_case_insensitive(self, client: TestClient) -> None:
        assert _register(client).status_code == 201
        assert_error(_register(client, email="PRINCESS@contoh.com"), 409, "email_taken")

    @pytest.mark.parametrize(
        ("over", "field", "needle"),
        [
            ({"email": "bukan-email"}, "email", "Format email"),
            ({"email": "a@b"}, "email", "Format email"),
            ({"email": ""}, "email", "Format email"),
            ({"email": "x" * 250 + "@contoh.com"}, "email", ""),
            ({"password": "pendek"}, "password", "minimal 8"),
            ({"password": "        "}, "password", "spasi"),
            ({"password": "x" * 129}, "password", "maksimal 128"),
            ({"name": "A"}, "name", "minimal 2"),
            ({"name": "   "}, "name", "minimal 2"),
            ({"name": "x" * 61}, "name", "maksimal 60"),
            ({"name": "Prin\tcess"}, "name", "karakter kontrol"),
            ({"name": 123}, "name", "teks"),
            ({"password": 12345678}, "password", "teks"),
        ],
    )
    def test_invalid_fields(self, client: TestClient, over: dict[str, Any], field: str, needle: str) -> None:
        body = assert_error(_register(client, **over), 422, "validation_error")
        errors = _fields(body)
        assert field in errors and needle in errors[field]

    def test_missing_fields(self, client: TestClient) -> None:
        body = assert_error(client.post("/api/auth/register", json={}), 422, "validation_error")
        assert _fields(body) == {"name": "Wajib diisi.", "email": "Wajib diisi.", "password": "Wajib diisi."}

    def test_unknown_field_rejected(self, client: TestClient) -> None:
        body = assert_error(_register(client, role="Admin"), 422, "validation_error")
        assert "tidak dikenal" in _fields(body)["role"]

    def test_invalid_json(self, client: TestClient) -> None:
        r = client.post("/api/auth/register", content=b'{"name": ', headers={"Content-Type": "application/json"})
        body = assert_error(r, 422, "validation_error")
        assert "JSON" in body["errors"][0]["message"]

    def test_body_not_object(self, client: TestClient) -> None:
        assert_error(client.post("/api/auth/register", json=["a", "b"]), 422, "validation_error")

    def test_error_never_echoes_password(self, client: TestClient) -> None:
        r = _register(client, password="pendek!")
        assert "pendek!" not in r.text


class TestLogin:
    def test_success(self, client: TestClient, register: Register) -> None:
        register()
        r = client.post("/api/auth/login", json={"email": "PRINCESS@contoh.com", "password": PASSWORD})
        assert r.status_code == 200 and r.json()["user"]["email"] == "princess@contoh.com"

    def test_wrong_password_and_unknown_email_look_the_same(self, client: TestClient, register: Register) -> None:
        register()
        a = client.post("/api/auth/login", json={"email": "princess@contoh.com", "password": "salah1234"})
        b = client.post("/api/auth/login", json={"email": "siapa@contoh.com", "password": "salah1234"})
        assert_error(a, 401, "invalid_credentials")
        assert a.json() == b.json()

    def test_empty_password_is_validation_error(self, client: TestClient) -> None:
        assert_error(
            client.post("/api/auth/login", json={"email": "a@contoh.com", "password": ""}), 422, "validation_error"
        )

    def test_rate_limit_then_reset_on_success(self, client: TestClient, register: Register) -> None:
        register()
        bad = {"email": "princess@contoh.com", "password": "salah1234"}
        for _ in range(3):  # login_max_attempts=3 di tes
            assert client.post("/api/auth/login", json=bad).status_code == 401
        r = client.post("/api/auth/login", json={"email": "princess@contoh.com", "password": PASSWORD})
        assert_error(r, 429, "too_many_attempts")
        assert 0 < int(r.headers["Retry-After"]) <= 60
        # email lain dari IP yang sama tidak ikut terkunci
        assert client.post("/api/auth/login", json={"email": "lain@contoh.com", "password": "x" * 8}).status_code == 401

    def test_success_resets_counter(self, client: TestClient, register: Register) -> None:
        register()
        bad = {"email": "princess@contoh.com", "password": "salah1234"}
        good = {"email": "princess@contoh.com", "password": PASSWORD}
        for _ in range(2):
            client.post("/api/auth/login", json=bad)
        assert client.post("/api/auth/login", json=good).status_code == 200
        for _ in range(2):
            client.post("/api/auth/login", json=bad)
        assert client.post("/api/auth/login", json=good).status_code == 200


class TestTokenGuard:
    def test_missing_header(self, client: TestClient) -> None:
        r = client.get("/api/users/me")
        assert_error(r, 401, "not_authenticated")
        assert r.headers["WWW-Authenticate"] == "Bearer"

    @pytest.mark.parametrize("header", ["Basic dXNlcjpwYXNz", "Bearer", "token-tanpa-skema"])
    def test_wrong_scheme(self, client: TestClient, header: str) -> None:
        assert_error(client.get("/api/users/me", headers={"Authorization": header}), 401, "not_authenticated")

    def test_garbage_token(self, client: TestClient) -> None:
        assert_error(client.get("/api/users/me", headers={"Authorization": "Bearer abc.def.ghi"}), 401, "token_invalid")

    def test_expired_token(self, client: TestClient, register: Register) -> None:
        register()
        past = datetime.now(UTC) - timedelta(days=30)
        token = create_access_token(user_id=1, token_version=0, secret=TEST_SECRET, minutes=5, now=past)
        assert_error(client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"}), 401, "token_expired")

    def test_token_signed_with_other_secret(self, client: TestClient, register: Register) -> None:
        register()
        token = create_access_token(user_id=1, token_version=0, secret="x" * 40, minutes=5)
        assert_error(client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"}), 401, "token_invalid")

    def test_token_for_unknown_user(self, client: TestClient) -> None:
        token = create_access_token(user_id=999, token_version=0, secret=TEST_SECRET, minutes=5)
        assert_error(client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"}), 401, "token_revoked")

    def test_alg_none_token(self, client: TestClient, register: Register) -> None:
        register()
        token = jwt.encode(
            {"sub": "1", "ver": 0, "typ": "access", "iat": 1, "exp": 9_999_999_999}, None, algorithm="none"
        )
        assert_error(client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"}), 401, "token_invalid")
