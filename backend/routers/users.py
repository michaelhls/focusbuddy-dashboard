"""Profil, ganti sandi, dan preferensi pengguna yang sedang masuk."""

from __future__ import annotations

from fastapi import APIRouter, Request

from ..deps import Clock, CurrentUser, DbSession, SettingsDep
from ..schemas.common import error_responses
from ..schemas.users import PasswordChange, PreferencesOut, PreferencesUpdate, ProfileUpdate, TokenOut, UserOut
from ..services import users
from .auth import token_out

router = APIRouter(prefix="/users/me", tags=["Akun"], responses=error_responses(401))


@router.get("", response_model=UserOut, summary="Profil saya")
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.patch("", response_model=UserOut, responses=error_responses(422), summary="Ubah nama")
async def update_me(payload: ProfileUpdate, user: CurrentUser, db: DbSession, clock: Clock) -> UserOut:
    return UserOut.model_validate(await users.update_profile(db, user, name=payload.name, now=clock()))


@router.post(
    "/password",
    response_model=TokenOut,
    responses=error_responses(400, 422),
    summary="Ganti kata sandi",
    description="Semua token lama langsung tidak berlaku. Pakai token baru dari respons ini.",
)
async def change_password(
    payload: PasswordChange, request: Request, user: CurrentUser, db: DbSession, settings: SettingsDep, clock: Clock
) -> TokenOut:
    user = await users.change_password(db, user, payload, iterations=settings.password_iterations, now=clock())
    return token_out(request, user)


@router.get("/preferences", response_model=PreferencesOut, summary="Preferensi saya")
async def get_preferences(user: CurrentUser, db: DbSession) -> PreferencesOut:
    return PreferencesOut.model_validate(await users.get_preferences(db, user.id))


@router.patch("/preferences", response_model=PreferencesOut, responses=error_responses(422), summary="Ubah preferensi")
async def update_preferences(payload: PreferencesUpdate, user: CurrentUser, db: DbSession) -> PreferencesOut:
    return PreferencesOut.model_validate(await users.update_preferences(db, user.id, payload))
