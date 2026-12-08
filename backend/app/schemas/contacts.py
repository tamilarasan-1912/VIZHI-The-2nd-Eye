from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.common import ApiModel

E164_PATTERN = r"^\+[1-9][0-9]{6,14}$"


class ContactCreate(ApiModel):
    name: str = Field(min_length=1, max_length=100)
    phone_e164: str = Field(pattern=E164_PATTERN, description="E.164, e.g. +919876543210")
    relationship: str | None = Field(default=None, max_length=50)
    is_primary: bool = False


class ContactUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    phone_e164: str | None = Field(default=None, pattern=E164_PATTERN)
    relationship: str | None = Field(default=None, max_length=50)
    is_primary: bool | None = None


class ContactOut(ApiModel):
    id: uuid.UUID
    name: str
    phone_e164: str
    relationship: str | None
    is_primary: bool
    created_at: datetime
    updated_at: datetime
