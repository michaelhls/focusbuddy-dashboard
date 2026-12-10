"""Akun dan preferensi."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from ..core.errors import ApiError
from ..core.security import dummy_verify, hash_password, needs_rehash, verify_password
from ..db.models import Preference, User
from ..schemas.users import PasswordChange, PreferencesUpdate, RegisterIn


def _email_taken() -> ApiError:
    return ApiError(
        409, "Email ini sudah terdaftar. Masuk dengan email tersebut, atau daftar dengan email lain.", "email_taken"
    )


# Hash sandi sengaja lambat (ratusan ms), jadi dijalankan di thread terpisah supaya server tidak macet.
async def _hash(password: str, iterations: int) -> str:
    return await run_in_threadpool(hash_password, password, iterations=iterations)


async def _verify(password: str, stored: str) -> bool:
    return await run_in_threadpool(verify_password, password, stored)


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email.lower()))


async def create_user(db: AsyncSession, payload: RegisterIn, *, iterations: int, now: datetime) -> User:
    if await get_by_email(db, payload.email) is not None:
        raise _email_taken()
    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=await _hash(payload.password, iterations),
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    try:
        await db.flush()
        db.add(Preference(user_id=user.id))
        await db.commit()
    except IntegrityError:  # dua pendaftaran bersamaan dengan email sama
        await db.rollback()
        raise _email_taken() from None
    return user


async def authenticate(db: AsyncSession, email: str, password: str, *, iterations: int) -> User | None:
    user = await get_by_email(db, email)
    if user is None:
        await run_in_threadpool(dummy_verify, password, iterations=iterations)
        return None
    if not await _verify(password, user.password_hash):
        return None
    if needs_rehash(user.password_hash, iterations=iterations):
        user.password_hash = await _hash(password, iterations)
        await db.commit()
    return user


async def update_profile(db: AsyncSession, user: User, *, name: str, now: datetime) -> User:
    user.name = name
    user.updated_at = now
    await db.commit()
    return user


async def change_password(
    db: AsyncSession, user: User, payload: PasswordChange, *, iterations: int, now: datetime
) -> User:
    if not await _verify(payload.current_password, user.password_hash):
        raise ApiError(400, "Kata sandi lama salah. Ketik ulang kata sandi yang sekarang kamu pakai.", "wrong_password")
    user.password_hash = await _hash(payload.new_password, iterations)
    user.token_version += 1
    user.updated_at = now
    await db.commit()
    return user


async def get_preferences(db: AsyncSession, user_id: int) -> Preference:
    prefs = await db.get(Preference, user_id)
    if prefs is None:  # akun lama tanpa baris preferensi
        prefs = Preference(user_id=user_id, buzzer=True, daily=True, method="pomodoro", preset="25/5", cycles=4)
        db.add(prefs)
        await db.commit()
    return prefs


async def update_preferences(db: AsyncSession, user_id: int, payload: PreferencesUpdate) -> Preference:
    prefs = await get_preferences(db, user_id)
    for key in payload.model_fields_set:
        setattr(prefs, key, getattr(payload, key))
    await db.commit()
    return prefs
