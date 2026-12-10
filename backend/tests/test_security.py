"""Hash sandi, token akses, dan pembatas percobaan masuk."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest

from backend.core.ratelimit import LoginLimiter
from backend.core.security import (
    ALGORITHM,
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    load_or_create_secret,
    needs_rehash,
    verify_password,
)

from .helpers import TEST_SECRET

IT = 1_000


class TestPasswordHash:
    def test_roundtrip(self) -> None:
        stored = hash_password("rahasia123", iterations=IT)
        assert stored.startswith("pbkdf2_sha256$1000$")
        assert verify_password("rahasia123", stored)

    def test_wrong_password(self) -> None:
        assert not verify_password("rahasia124", hash_password("rahasia123", iterations=IT))

    def test_salt_makes_hashes_unique(self) -> None:
        assert hash_password("sama", iterations=IT) != hash_password("sama", iterations=IT)

    def test_unicode_and_spaces_are_kept(self) -> None:
        stored = hash_password("  sandi rahasia ✓ ", iterations=IT)
        assert verify_password("  sandi rahasia ✓ ", stored)
        assert not verify_password("sandi rahasia ✓", stored)

    @pytest.mark.parametrize(
        "stored",
        [
            "",
            "plaintext",
            "pbkdf2_sha256$abc$c2FsdA$aGFzaA",
            "pbkdf2_sha256$0$c2FsdA$aGFzaA",
            "pbkdf2_sha256$-5$c2FsdA$aGFzaA",
            "bcrypt$1000$c2FsdA$aGFzaA",
            "pbkdf2_sha256$1000$!!!$aGFzaA",
            "pbkdf2_sha256$1000$c2FsdA",
        ],
    )
    def test_malformed_hash_never_verifies(self, stored: str) -> None:
        assert verify_password("apa saja", stored) is False

    def test_needs_rehash(self) -> None:
        stored = hash_password("x" * 8, iterations=IT)
        assert not needs_rehash(stored, iterations=IT)
        assert needs_rehash(stored, iterations=IT * 2)
        assert needs_rehash("rusak", iterations=IT)


class TestAccessToken:
    def test_roundtrip(self) -> None:
        token = create_access_token(user_id=7, token_version=2, secret=TEST_SECRET, minutes=5)
        assert decode_access_token(token, secret=TEST_SECRET) == (7, 2)

    def test_expired(self) -> None:
        past = datetime.now(UTC) - timedelta(hours=2)
        token = create_access_token(user_id=1, token_version=0, secret=TEST_SECRET, minutes=5, now=past)
        with pytest.raises(TokenError) as err:
            decode_access_token(token, secret=TEST_SECRET)
        assert err.value.reason == "expired"

    def test_wrong_secret(self) -> None:
        token = create_access_token(user_id=1, token_version=0, secret=TEST_SECRET, minutes=5)
        with pytest.raises(TokenError) as err:
            decode_access_token(token, secret="x" * 40)
        assert err.value.reason == "invalid"

    def test_tampered_payload(self) -> None:
        token = create_access_token(user_id=1, token_version=0, secret=TEST_SECRET, minutes=5)
        head, _, sig = token.split(".")
        forged = jwt.encode({"sub": "2", "ver": 0, "typ": "access", "iat": 1, "exp": 9_999_999_999}, "lain" * 10)
        with pytest.raises(TokenError):
            decode_access_token(f"{head}.{forged.split('.')[1]}.{sig}", secret=TEST_SECRET)

    def test_alg_none_rejected(self) -> None:
        token = jwt.encode(
            {"sub": "1", "ver": 0, "typ": "access", "iat": 1, "exp": 9_999_999_999}, None, algorithm="none"
        )
        with pytest.raises(TokenError):
            decode_access_token(token, secret=TEST_SECRET)

    @pytest.mark.parametrize(
        "payload",
        [
            {"ver": 0, "typ": "access"},  # tanpa sub
            {"sub": "1", "typ": "access"},  # tanpa ver
            {"sub": "1", "ver": 0, "typ": "refresh"},  # jenis token lain
            {"sub": "abc", "ver": 0, "typ": "access"},  # sub bukan angka
            {"sub": "1", "ver": "0", "typ": "access"},  # ver bukan int
            {"sub": "1", "ver": True, "typ": "access"},  # bool bukan int
        ],
    )
    def test_invalid_claims(self, payload: dict[str, object]) -> None:
        now = int(datetime.now(UTC).timestamp())
        token = jwt.encode({"iat": now, "exp": now + 60, **payload}, TEST_SECRET, algorithm=ALGORITHM)
        with pytest.raises(TokenError) as err:
            decode_access_token(token, secret=TEST_SECRET)
        assert err.value.reason == "invalid"

    @pytest.mark.parametrize("token", ["", "bukan.token", "a.b.c", "Bearer xyz"])
    def test_garbage(self, token: str) -> None:
        with pytest.raises(TokenError):
            decode_access_token(token, secret=TEST_SECRET)


class TestLoginLimiter:
    def test_blocks_after_max_and_recovers(self) -> None:
        now = [0.0]
        limiter = LoginLimiter(max_attempts=3, window_s=60, clock=lambda: now[0])
        for _ in range(3):
            assert limiter.retry_after("k") == 0
            limiter.fail("k")
        assert limiter.retry_after("k") == 60
        now[0] = 45
        assert limiter.retry_after("k") == 15
        now[0] = 60
        assert limiter.retry_after("k") == 0

    def test_reset_and_keys_are_separate(self) -> None:
        limiter = LoginLimiter(max_attempts=1, window_s=60, clock=lambda: 0.0)
        limiter.fail("a")
        assert limiter.retry_after("a") > 0
        assert limiter.retry_after("b") == 0
        limiter.reset("a")
        assert limiter.retry_after("a") == 0

    def test_memory_is_bounded(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("backend.core.ratelimit._MAX_KEYS", 10)
        limiter = LoginLimiter(max_attempts=5, window_s=60, clock=lambda: 0.0)
        for i in range(50):
            limiter.fail(f"k{i}")
        assert len(limiter._fails) <= 10


class TestSecretFile:
    def test_created_once_then_reused(self, tmp_path: Path) -> None:
        path = tmp_path / "data" / "secret_key"
        first = load_or_create_secret(path)
        assert first and len(first) >= 32 and path.read_text() == first
        assert load_or_create_secret(path) == first

    def test_short_content_is_replaced(self, tmp_path: Path) -> None:
        path = tmp_path / "secret_key"
        path.write_text("pendek")
        secret = load_or_create_secret(path)
        assert secret and secret != "pendek" and len(secret) >= 32

    def test_unusable_path_returns_none(self, tmp_path: Path) -> None:
        (tmp_path / "folder").mkdir()
        assert load_or_create_secret(tmp_path / "folder") is None
