"""Dependency bersama untuk router: database, pengaturan, jam, pengguna yang sedang masuk, kunci alat."""

from __future__ import annotations

import secrets
from collections.abc import Callable
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from .core.errors import ApiError
from .core.security import TokenError, decode_access_token
from .core.settings import Settings
from .db.engine import get_db
from .db.models import User

_WWW = {"WWW-Authenticate": "Bearer"}
_bearer = HTTPBearer(auto_error=False, description="Token dari /api/auth/login atau /api/auth/register.")

DbSession = Annotated[AsyncSession, Depends(get_db)]


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_clock(request: Request) -> Callable[[], datetime]:
    return request.app.state.clock


SettingsDep = Annotated[Settings, Depends(get_settings_dep)]
Clock = Annotated[Callable[[], datetime], Depends(get_clock)]


async def user_from_token(db: AsyncSession, token: str, secret: str) -> User:
    try:
        user_id, version = decode_access_token(token, secret=secret)
    except TokenError as exc:
        if exc.reason == "expired":
            raise ApiError(
                401, "Sesi masuk sudah habis. Masuk lagi untuk melanjutkan.", "token_expired", headers=_WWW
            ) from None
        raise ApiError(
            401, "Token tidak valid. Masuk lagi untuk mendapatkan token baru.", "token_invalid", headers=_WWW
        ) from None
    user = await db.get(User, user_id)
    if user is None or user.token_version != version:
        raise ApiError(
            401,
            "Token ini sudah tidak berlaku (mungkin kata sandi baru saja diganti). Masuk lagi.",
            "token_revoked",
            headers=_WWW,
        )
    return user


async def get_current_user(
    request: Request,
    db: DbSession,
    cred: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if cred is None:
        raise ApiError(
            401, "Kamu belum masuk. Kirim header Authorization: Bearer <token>.", "not_authenticated", headers=_WWW
        )
    return await user_from_token(db, cred.credentials, request.app.state.jwt_secret)


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_device_key(
    settings: SettingsDep,
    x_device_key: Annotated[str | None, Header(description="Sama dengan FB_DEVICE_KEY di backend/.env.")] = None,
) -> None:
    expected = settings.device_key.get_secret_value()
    if not expected:
        raise ApiError(
            503,
            "Jalur HTTP untuk alat belum aktif. Isi FB_DEVICE_KEY di backend/.env lalu jalankan ulang backend.",
            "device_http_disabled",
        )
    if not x_device_key or not secrets.compare_digest(x_device_key.encode("utf-8"), expected.encode("utf-8")):
        raise ApiError(
            401,
            "Kunci alat salah atau belum dikirim. Kirim header X-Device-Key sesuai FB_DEVICE_KEY.",
            "device_key_invalid",
        )
