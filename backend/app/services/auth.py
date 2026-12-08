from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_token,
    utcnow,
)
from app.models import Device, RefreshToken, UserPreferences


@dataclass(frozen=True, slots=True)
class IssuedTokens:
    device_id: uuid.UUID
    access_token: str
    refresh_token: str
    expires_in: int


class AuthError(Exception):
    """Authentication failed; message is safe to return to the client."""


class DeviceRevokedError(AuthError):
    pass


async def _issue(
    session: AsyncSession, settings: Settings, device: Device
) -> tuple[IssuedTokens, RefreshToken]:
    raw = generate_refresh_token()
    token = RefreshToken(
        device_id=device.id,
        token_hash=hash_token(raw),
        expires_at=utcnow() + timedelta(seconds=settings.refresh_token_ttl_s),
    )
    session.add(token)
    await session.flush()
    issued = IssuedTokens(
        device_id=device.id,
        access_token=create_access_token(settings, device.id, device.token_version),
        refresh_token=raw,
        expires_in=settings.access_token_ttl_s,
    )
    return issued, token


async def register_device(
    session: AsyncSession,
    settings: Settings,
    *,
    install_id: uuid.UUID,
    platform: str,
    app_version: str,
) -> IssuedTokens:
    """Create the device on first contact, or re-issue tokens for a known install."""
    install_hash = hash_token(str(install_id))
    device = await session.scalar(select(Device).where(Device.install_id_hash == install_hash))
    if device is None:
        device = Device(
            install_id_hash=install_hash,
            platform=platform,
            app_version=app_version,
            token_version=0,
        )
        session.add(device)
        await session.flush()
        session.add(UserPreferences(device_id=device.id))
    elif device.revoked_at is not None:
        raise DeviceRevokedError("device has been revoked")
    else:
        device.platform = platform
        device.app_version = app_version
        device.last_seen_at = utcnow()
    issued, _ = await _issue(session, settings, device)
    await session.commit()
    return issued


async def rotate_refresh_token(
    session: AsyncSession, settings: Settings, raw_token: str
) -> IssuedTokens:
    """Single-use refresh tokens. Reusing a rotated token revokes the whole device family."""
    now = utcnow()
    token = await session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_token(raw_token))
        .with_for_update()
    )
    if token is None:
        raise AuthError("invalid refresh token")
    device = await session.get(Device, token.device_id)
    if device is None or device.revoked_at is not None:
        raise DeviceRevokedError("device has been revoked")
    if token.revoked_at is not None:
        await revoke_all(session, device)
        await session.commit()
        raise AuthError("refresh token reuse detected; all sessions revoked")
    if token.expires_at <= now:
        raise AuthError("refresh token expired")
    issued, new_token = await _issue(session, settings, device)
    token.revoked_at = now
    token.replaced_by = new_token.id
    device.last_seen_at = now
    await session.commit()
    return issued


async def revoke_all(session: AsyncSession, device: Device) -> None:
    """Invalidate every refresh token and every outstanding access token of the device."""
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.device_id == device.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
    device.token_version += 1
