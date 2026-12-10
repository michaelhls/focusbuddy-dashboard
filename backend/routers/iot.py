"""Jalur HTTP untuk alat, alternatif MQTT (mis. ESP32 yang mengirim lewat HTTP POST, atau untuk tes).

Body sama persis dengan pesan MQTT di README root. Wajib header X-Device-Key = FB_DEVICE_KEY.
Data diproses lewat Ingestor yang sama dengan MQTT, jadi hasilnya identik.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel

from focusbuddy.config import TOPIC_PREDICTION, TOPIC_SENSOR, TOPIC_VISION

from ..core.errors import ApiError
from ..deps import require_device_key
from ..iot.contract import ContractError, PredictionMessage, SensorMessage, VisionMessage, parse_message
from ..schemas.common import error_responses
from ..schemas.live import IngestOut

router = APIRouter(
    prefix="/iot",
    tags=["Alat"],
    dependencies=[Depends(require_device_key)],
    responses=error_responses(401, 413, 422, 503),
)


def _body_doc(model: type[BaseModel]) -> dict[str, Any]:
    # Body dibaca mentah supaya galat validasi tercatat di status alat, jadi skemanya ditulis manual untuk /docs.
    return {"requestBody": {"required": True, "content": {"application/json": {"schema": model.model_json_schema()}}}}


async def _ingest(request: Request, topic: str) -> IngestOut:
    ingestor = request.app.state.ingestor
    body = await request.body()
    try:
        msg = parse_message(topic, body)
    except ContractError as exc:
        ingestor.reject(topic, str(exc))
        raise ApiError(422, f"Pesan tidak sesuai kontrak {topic}. {exc}", "invalid_payload") from None
    result = await ingestor.handle(msg)
    return IngestOut(accepted=result.accepted, stored=result.stored, session_id=result.session_id)


@router.post(
    "/sensor",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=IngestOut,
    openapi_extra=_body_doc(SensorMessage),
    summary=f"Kirim data sensor ({TOPIC_SENSOR})",
)
async def post_sensor(request: Request) -> IngestOut:
    return await _ingest(request, TOPIC_SENSOR)


@router.post(
    "/vision",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=IngestOut,
    openapi_extra=_body_doc(VisionMessage),
    summary=f"Kirim hasil kamera ({TOPIC_VISION})",
)
async def post_vision(request: Request) -> IngestOut:
    return await _ingest(request, TOPIC_VISION)


@router.post(
    "/prediction",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=IngestOut,
    openapi_extra=_body_doc(PredictionMessage),
    summary=f"Kirim prediksi model ({TOPIC_PREDICTION})",
)
async def post_prediction(request: Request) -> IngestOut:
    return await _ingest(request, TOPIC_PREDICTION)
