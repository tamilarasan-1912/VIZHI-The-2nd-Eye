from __future__ import annotations

import uuid
from typing import Literal

from pydantic import Field

from app.schemas.common import ApiModel, Platform


class DeviceRegisterRequest(ApiModel):
    platform: Platform
    app_version: str = Field(min_length=1, max_length=32, pattern=r"^[0-9A-Za-z.+\-]+$")
    install_id: uuid.UUID = Field(
        description="Random UUID generated once per install and kept in secure storage."
    )


class RefreshRequest(ApiModel):
    refresh_token: str = Field(min_length=32, max_length=128)


class TokenResponse(ApiModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105  (OAuth2 scheme name)
    expires_in: int
    device_id: uuid.UUID
