from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import ApiModel, Locale

AlertFrequency = Literal["low", "normal", "high"]


class PreferencesUpdate(ApiModel):
    """Partial update: omitted fields are left unchanged."""

    locale: Locale | None = None
    speech_rate: float | None = Field(default=None, ge=0.5, le=2.0)
    haptics_enabled: bool | None = None
    spatial_audio_enabled: bool | None = None
    alert_frequency: AlertFrequency | None = None
    p4_min_interval_s: int | None = Field(default=None, ge=3, le=600)
    screen_curtain_default: bool | None = None
    auto_torch: bool | None = None
    cloud_assist_enabled: bool | None = None
    history_sync_enabled: bool | None = None


class PreferencesOut(ApiModel):
    locale: Locale
    speech_rate: float
    haptics_enabled: bool
    spatial_audio_enabled: bool
    alert_frequency: AlertFrequency
    p4_min_interval_s: int
    screen_curtain_default: bool
    auto_torch: bool
    cloud_assist_enabled: bool
    history_sync_enabled: bool
    updated_at: datetime
