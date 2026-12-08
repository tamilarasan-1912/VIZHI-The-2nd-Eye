from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import Settings

_ACCESS_TYPE = "access"


@dataclass(frozen=True, slots=True)
class AccessClaims:
    device_id: uuid.UUID
    token_version: int


class InvalidTokenError(Exception):
    pass


def utcnow() -> datetime:
    return datetime.now(UTC)


def create_access_token(settings: Settings, device_id: uuid.UUID, token_version: int) -> str:
    now = utcnow()
    claims = {
        "sub": str(device_id),
        "tv": token_version,
        "typ": _ACCESS_TYPE,
        "iss": settings.jwt_issuer,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=settings.access_token_ttl_s)).timestamp()),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(
        claims, settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm
    )


def decode_access_token(settings: Settings, token: str) -> AccessClaims:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            options={"require": ["sub", "exp", "iat", "iss", "tv", "typ"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
    if claims.get("typ") != _ACCESS_TYPE:
        raise InvalidTokenError("wrong token type")
    try:
        return AccessClaims(device_id=uuid.UUID(claims["sub"]), token_version=int(claims["tv"]))
    except (ValueError, TypeError) as exc:
        raise InvalidTokenError("malformed claims") from exc


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(value: str) -> str:
    """SHA-256 of a high-entropy random token (refresh tokens, install IDs)."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
