from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

Locale = Literal["en", "ta"]
Platform = Literal["ios", "android"]


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
