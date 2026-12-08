from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import get_db
from app.models import Device
from app.services.rate_limit import SlidingWindowRateLimiter

_bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_redis(request: Request) -> Redis:
    redis: Redis = request.app.state.redis
    return redis


AppSettings = Annotated[Settings, Depends(get_app_settings)]


def _unauthorized() -> HTTPException:
    # A new instance per raise: re-raising one shared exception grows its traceback.
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_device(
    db: DbSession,
    settings: AppSettings,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Device:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    try:
        claims = decode_access_token(settings, credentials.credentials)
    except InvalidTokenError:
        raise _unauthorized() from None
    device = await db.get(Device, claims.device_id)
    if device is None or device.revoked_at is not None:
        raise _unauthorized()
    if device.token_version != claims.token_version:
        raise _unauthorized()
    return device


CurrentDevice = Annotated[Device, Depends(get_current_device)]


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit_ip(scope: str) -> Callable[..., Awaitable[None]]:
    """Per-client-IP limit for unauthenticated endpoints."""

    async def dependency(request: Request, settings: AppSettings) -> None:
        await _enforce(
            request, f"{scope}:ip:{_client_ip(request)}", settings.rate_limit_auth_per_min
        )

    return dependency


async def rate_limit_device(request: Request, settings: AppSettings, device: CurrentDevice) -> None:
    """Per-device limit for authenticated endpoints."""
    await _enforce(request, f"api:dev:{device.id}", settings.rate_limit_api_per_min)


async def _enforce(request: Request, key: str, limit: int) -> None:
    limiter = SlidingWindowRateLimiter(get_redis(request))
    result = await limiter.hit(key, limit=limit, window_s=60)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(result.retry_after_s)},
        )
