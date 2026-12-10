"""Hash sandi dan token akses.

Sandi: PBKDF2-SHA256 bawaan Python (tanpa dependensi tambahan), format
`pbkdf2_sha256$<iterasi>$<salt>$<hash>` supaya jumlah iterasi bisa dinaikkan nanti.
Token: JWT HS256 (PyJWT). Klaim `ver` = User.token_version; naik saat sandi diganti
sehingga token lama otomatis ditolak.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import jwt

ALGORITHM = "HS256"
_SCHEME = "pbkdf2_sha256"
_SALT_BYTES = 16


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _derive(password: str, salt: bytes, iterations: int) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)


def hash_password(password: str, *, iterations: int) -> str:
    salt = secrets.token_bytes(_SALT_BYTES)
    return f"{_SCHEME}${iterations}${_b64(salt)}${_b64(_derive(password, salt, iterations))}"


def _parse(stored: str) -> tuple[int, bytes, bytes] | None:
    try:
        scheme, iterations, salt, digest = stored.split("$")
        if scheme != _SCHEME:
            return None
        n = int(iterations)
        if n < 1:
            return None
        return n, _unb64(salt), _unb64(digest)
    except (ValueError, binascii.Error):
        return None


def verify_password(password: str, stored: str) -> bool:
    parsed = _parse(stored)
    if parsed is None:
        return False
    iterations, salt, expected = parsed
    return hmac.compare_digest(_derive(password, salt, iterations), expected)


def needs_rehash(stored: str, *, iterations: int) -> bool:
    parsed = _parse(stored)
    return parsed is None or parsed[0] != iterations


@lru_cache(maxsize=4)
def _dummy_hash(iterations: int) -> str:
    return hash_password(secrets.token_urlsafe(16), iterations=iterations)


def dummy_verify(password: str, *, iterations: int) -> None:
    """Hitung hash palsu saat email tidak terdaftar, supaya lama respons tidak membocorkan email mana yang ada."""
    verify_password(password, _dummy_hash(iterations))


# ---------------------------------------------------------------------------
# Token akses
# ---------------------------------------------------------------------------
def load_or_create_secret(path: Path, *, min_length: int = 32) -> str | None:
    """Baca kunci token dari file; kalau belum ada, buat acak lalu simpan. None kalau file tidak bisa dipakai."""
    try:
        if path.is_file():
            saved = path.read_text(encoding="utf-8").strip()
            if len(saved) >= min_length:
                return saved
        path.parent.mkdir(parents=True, exist_ok=True)
        secret = secrets.token_urlsafe(48)
        path.write_text(secret, encoding="utf-8")
        path.chmod(0o600)
        return secret
    except OSError:
        return None


class TokenError(Exception):
    def __init__(self, reason: str) -> None:  # "expired" | "invalid"
        super().__init__(reason)
        self.reason = reason


def create_access_token(
    *, user_id: int, token_version: int, secret: str, minutes: int, now: datetime | None = None
) -> str:
    now = now or datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "ver": token_version,
        "typ": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def decode_access_token(token: str, *, secret: str) -> tuple[int, int]:
    """Kembalikan (user_id, token_version). Lempar TokenError kalau token kedaluwarsa atau tidak sah."""
    try:
        data = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["sub", "exp", "iat", "ver"]})
    except jwt.ExpiredSignatureError as exc:
        raise TokenError("expired") from exc
    except jwt.PyJWTError as exc:
        raise TokenError("invalid") from exc
    if data.get("typ") != "access":
        raise TokenError("invalid")
    sub, ver = data.get("sub"), data.get("ver")
    if not isinstance(sub, str) or not sub.isdigit() or type(ver) is not int:
        raise TokenError("invalid")
    return int(sub), ver
