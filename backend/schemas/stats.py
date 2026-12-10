"""Ringkasan Beranda dan isi lengkap FB.data untuk dashboard web."""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import Field

from .common import ApiModel, Level
from .live import DeviceInfo, EnvNow, SensorNow
from .sessions import SessionOut
from .users import UserOut

Range = Literal["today", "week", "all"]


class RangeSummary(ApiModel):
    """Bentuknya sama dengan FB.data.summary.<rentang> di web."""

    sessions: int
    focus_min: int
    avg_min: int
    streak: int = Field(description="Hari berturut-turut dengan minimal satu sesi.")
    delta: str
    title: str
    text: str


class SummaryAll(ApiModel):
    today: RangeSummary
    week: RangeSummary
    all: RangeSummary


class TrendDay(ApiModel):
    d: str = Field(description="Nama hari singkat: Sen, Sel, Rab, Kam, Jum, Sab, Min.")
    date: dt.date
    min: int = Field(description="Total menit fokus hari itu.")
    level: Level | None = Field(description="Kosong kalau tidak ada sesi berdata alat hari itu.")


class Insight(ApiModel):
    text: str
    tags: list[str]
    source: Literal["rule", "none"] = Field(description="rule = aturan sederhana (belum LLM), none = data belum cukup.")


class FlowNode(ApiModel):
    name: str
    sub: str
    dot: bool = False


class TargetOut(ApiModel):
    temp_max: float
    temp_ideal: float
    hum_min: float
    hum_max: float
    light_max: float


class DashboardOut(ApiModel):
    """Isi FB.data di web/assets/js/data.js dalam satu panggilan."""

    user: UserOut
    device: DeviceInfo
    summary: SummaryAll
    trend7: list[TrendDay]
    env: EnvNow | None
    insight: Insight
    flow: list[FlowNode]
    target: TargetOut
    sensors_start: SensorNow | None
    sessions: list[SessionOut]
