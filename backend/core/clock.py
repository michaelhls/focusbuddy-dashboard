"""Waktu: semua disimpan dalam UTC, diubah ke zona lokal (FB_TIMEZONE) hanya saat ditampilkan."""

from __future__ import annotations

from datetime import UTC, datetime, tzinfo


def utcnow() -> datetime:
    return datetime.now(UTC)


def active_seconds(
    started_at: datetime,
    now: datetime,
    *,
    paused_at: datetime | None = None,
    paused_total_s: float = 0.0,
) -> float:
    """Lama sesi berjalan (detik) tanpa waktu jeda. Saat dijeda, hitungan berhenti di paused_at."""
    until = paused_at if paused_at is not None and paused_at < now else now
    return max(0.0, (until - started_at).total_seconds() - paused_total_s)


def hhmm(dt: datetime, tz: tzinfo) -> str:
    return dt.astimezone(tz).strftime("%H:%M")


def clock_text(seconds: float) -> str:
    """Format MM:SS, menit boleh lebih dari 59. Sama dengan FB.clock di web."""
    s = max(0, int(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


def epoch_ms(dt: datetime) -> int:
    """Milidetik sejak epoch, sama dengan Date.now() di browser."""
    return int(dt.timestamp() * 1000)


def iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def from_timestamp(ts: float | None) -> datetime | None:
    return None if ts is None else datetime.fromtimestamp(ts, UTC)
