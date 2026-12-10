"""Format galat API yang seragam: {"detail": "...", "code": "..."}, ditambah "errors" untuk validasi.

Pesan untuk pengguna berbahasa Indonesia dan menyebut cara memperbaikinya.
Nilai yang dikirim pengguna tidak pernah diulang di pesan galat (bisa berisi sandi).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("focusbuddy.api")


class ApiError(Exception):
    """Galat yang sengaja dikirim ke klien. `code` stabil untuk dicek di frontend, `detail` untuk dibaca orang."""

    def __init__(self, status_code: int, detail: str, code: str, *, headers: Mapping[str, str] | None = None) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.code = code
        self.headers = dict(headers or {})


# Pesan per jenis galat Pydantic. {nama} diisi dari ctx galat.
_MESSAGES: dict[str, str] = {
    "missing": "Wajib diisi.",
    "extra_forbidden": "Kolom ini tidak dikenal. Hapus atau cek ejaannya.",
    "string_type": "Harus berupa teks.",
    "string_too_short": "Terlalu pendek, minimal {min_length} karakter.",
    "string_too_long": "Terlalu panjang, maksimal {max_length} karakter.",
    "string_pattern_mismatch": "Formatnya belum sesuai. Pakai huruf, angka, - atau _ saja.",
    "int_type": "Harus berupa bilangan bulat.",
    "int_parsing": "Harus berupa bilangan bulat.",
    "int_from_float": "Harus berupa bilangan bulat, tanpa koma.",
    "float_type": "Harus berupa angka.",
    "float_parsing": "Harus berupa angka.",
    "finite_number": "Angka harus terhingga (bukan NaN atau Infinity).",
    "bool_type": "Harus true atau false.",
    "bool_parsing": "Harus true atau false.",
    "date_type": "Harus berupa tanggal dengan format YYYY-MM-DD.",
    "date_parsing": "Harus berupa tanggal dengan format YYYY-MM-DD.",
    "date_from_datetime_parsing": "Harus berupa tanggal dengan format YYYY-MM-DD.",
    "greater_than": "Harus lebih dari {gt}.",
    "greater_than_equal": "Minimal {ge}.",
    "less_than": "Harus kurang dari {lt}.",
    "less_than_equal": "Maksimal {le}.",
    "literal_error": "Pilih salah satu: {expected}.",
    "enum": "Pilih salah satu: {expected}.",
    "dict_type": "Harus berupa objek JSON.",
    "model_type": "Harus berupa objek JSON.",
    "model_attributes_type": "Harus berupa objek JSON.",
    "list_type": "Harus berupa daftar (array).",
    "json_invalid": "Isi body bukan JSON yang valid. Cek tanda kutip dan koma.",
    "json_type": "Isi body harus JSON.",
}

_HTTP_DEFAULTS: dict[int, tuple[str, str]] = {
    404: ("Alamat tidak ditemukan. Cek lagi URL-nya; daftar alamat API ada di /docs.", "not_found"),
    405: ("Metode HTTP ini tidak didukung di alamat tersebut. Cek metode yang benar di /docs.", "method_not_allowed"),
}


def _ctx_text(value: Any) -> str:
    text = str(value)
    return text.replace(" or ", " atau ")


def error_message(err: Mapping[str, Any]) -> str:
    etype = str(err.get("type", ""))
    raw = str(err.get("msg", "Nilai tidak valid."))
    if etype in ("value_error", "assertion_error"):
        msg = raw.removeprefix("Value error, ").removeprefix("Assertion failed, ")
        if "email address" in msg:
            return "Format email belum benar. Contoh: nama@contoh.com."
        return msg
    template = _MESSAGES.get(etype)
    if template is None:
        return raw
    ctx = {k: _ctx_text(v) for k, v in (err.get("ctx") or {}).items()}
    try:
        return template.format(**ctx)
    except (KeyError, IndexError):
        return raw


def field_path(loc: Iterable[Any]) -> str | None:
    parts = [str(p) for p in loc]
    if parts and parts[0] in ("body", "query", "path", "header", "cookie"):
        parts = parts[1:]
    return ".".join(parts) or None


def describe_errors(errors: Iterable[Mapping[str, Any]]) -> list[dict[str, str | None]]:
    return [{"field": field_path(e.get("loc", ())), "message": error_message(e)} for e in errors]


def _json(status: int, body: dict[str, Any], headers: Mapping[str, str] | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content=body, headers=dict(headers or {}))


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return _json(exc.status_code, {"detail": exc.detail, "code": exc.code}, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return _json(
            422,
            {
                "detail": "Data yang dikirim belum valid. Perbaiki kolom yang disebut di errors.",
                "code": "validation_error",
                "errors": describe_errors(exc.errors()),
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        # 404/405 dari routing diganti pesan yang jelas; status lain memakai detail aslinya.
        detail, code = _HTTP_DEFAULTS.get(exc.status_code, (str(exc.detail), f"http_{exc.status_code}"))
        return _json(exc.status_code, {"detail": detail, "code": code}, getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        log.exception("Galat tak terduga", exc_info=exc)
        return _json(
            500,
            {
                "detail": "Terjadi kesalahan di server. Coba lagi sebentar; kalau tetap gagal, cek log backend.",
                "code": "internal_error",
            },
        )
