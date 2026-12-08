from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import ApiModel, Locale

AlertSource = Literal["on_device", "cloud"]

MAX_CLOCK_SKEW = timedelta(minutes=5)


class AlertIn(ApiModel):
    priority: int = Field(ge=0, le=4)
    category: str = Field(min_length=1, max_length=32, pattern=r"^[a-z0-9_]+$")
    message: str = Field(min_length=1, max_length=1000)
    locale: Locale
    source: AlertSource
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    session_id: uuid.UUID | None = None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def _aware_and_not_future(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("created_at must include a timezone offset")
        if value > datetime.now(UTC) + MAX_CLOCK_SKEW:
            raise ValueError("created_at is in the future")
        return value


class AlertBatch(ApiModel):
    alerts: list[AlertIn] = Field(min_length=1)


class AlertOut(ApiModel):
    id: uuid.UUID
    priority: int
    category: str
    message: str
    locale: Locale
    source: AlertSource
    confidence: float | None
    session_id: uuid.UUID | None
    created_at: datetime


class AlertBatchResult(ApiModel):
    stored: int
