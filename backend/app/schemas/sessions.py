from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from app.schemas.common import ApiModel

SessionMode = Literal[
    "live_vision",
    "ask_ai",
    "read_text",
    "currency",
    "medicine",
    "transport",
    "navigation",
]
NetworkMode = Literal["online", "offline"]


class SessionCreate(ApiModel):
    mode: SessionMode
    network_mode: NetworkMode


class SessionEnd(ApiModel):
    ended: Literal[True]


class SessionOut(ApiModel):
    id: uuid.UUID
    mode: SessionMode
    network_mode: NetworkMode
    started_at: datetime
    ended_at: datetime | None
