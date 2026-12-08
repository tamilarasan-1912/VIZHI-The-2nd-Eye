from __future__ import annotations

import uuid

import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.security import hash_token, utcnow
from app.models import Device, RefreshToken
from tests.conftest import TEST_DATABASE_URL, bearer, register


async def _set_device_revoked(device_id: str) -> None:
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.execute(
            update(Device).where(Device.id == uuid.UUID(device_id)).values(revoked_at=utcnow())
        )
    await engine.dispose()


async def test_register_creates_device_and_default_preferences(client: httpx.AsyncClient) -> None:
    tokens = await register(client)
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 900
    prefs = await client.get("/api/v1/preferences", headers=bearer(tokens))
    assert prefs.status_code == 200
    assert prefs.json()["locale"] == "en"
    assert prefs.json()["cloud_assist_enabled"] is False
    assert prefs.json()["history_sync_enabled"] is False


async def test_same_install_id_maps_to_same_device_and_raw_id_is_not_stored(
    client: httpx.AsyncClient,
) -> None:
    install_id = uuid.uuid4()
    first = await register(client, install_id)
    second = await register(client, install_id, platform="ios")
    assert first["device_id"] == second["device_id"]
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.connect() as conn:
        stored = await conn.scalar(select(Device.install_id_hash))
        platform = await conn.scalar(select(Device.platform))
    await engine.dispose()
    assert stored == hash_token(str(install_id))
    assert str(install_id) not in str(stored)
    assert platform == "ios"


async def test_register_validates_input(client: httpx.AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/auth/device",
        json={"platform": "windows", "app_version": "1", "install_id": "not-a-uuid"},
    )
    assert resp.status_code == 422
    assert resp.headers["content-type"].startswith("application/problem+json")
    locs = {tuple(e["loc"]) for e in resp.json()["errors"]}
    assert ("body", "platform") in locs
    assert ("body", "install_id") in locs


async def test_protected_route_requires_valid_token(client: httpx.AsyncClient) -> None:
    missing = await client.get("/api/v1/preferences")
    assert missing.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"
    garbage = await client.get("/api/v1/preferences", headers={"Authorization": "Bearer abc"})
    assert garbage.status_code == 401


async def test_refresh_rotates_and_old_token_is_single_use(client: httpx.AsyncClient) -> None:
    tokens = await register(client)
    rotated = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert rotated.status_code == 200
    new = rotated.json()
    assert new["refresh_token"] != tokens["refresh_token"]
    assert new["device_id"] == tokens["device_id"]
    ok = await client.get("/api/v1/preferences", headers=bearer(new))
    assert ok.status_code == 200


async def test_refresh_token_reuse_revokes_whole_family(client: httpx.AsyncClient) -> None:
    tokens = await register(client)
    rotated = (
        await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    ).json()
    reuse = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert reuse.status_code == 401
    assert "reuse" in reuse.json()["detail"]
    # The legitimately rotated pair is now dead too (refresh + access).
    after = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": rotated["refresh_token"]}
    )
    assert after.status_code == 401
    assert (await client.get("/api/v1/preferences", headers=bearer(rotated))).status_code == 401


async def test_unknown_and_expired_refresh_tokens_rejected(client: httpx.AsyncClient) -> None:
    unknown = await client.post("/api/v1/auth/refresh", json={"refresh_token": "x" * 64})
    assert unknown.status_code == 401
    tokens = await register(client)
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.execute(update(RefreshToken).values(expires_at=utcnow()))
    await engine.dispose()
    expired = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert expired.status_code == 401
    assert "expired" in expired.json()["detail"]


async def test_revoke_invalidates_access_and_refresh_tokens(client: httpx.AsyncClient) -> None:
    tokens = await register(client)
    resp = await client.post("/api/v1/auth/revoke", headers=bearer(tokens))
    assert resp.status_code == 204
    assert (await client.get("/api/v1/preferences", headers=bearer(tokens))).status_code == 401
    refresh = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh.status_code == 401
    # The device signs in again and gets a working token.
    again = await register(client)
    assert (await client.get("/api/v1/preferences", headers=bearer(again))).status_code == 200


async def test_explicitly_revoked_token_does_not_kill_new_session(
    client: httpx.AsyncClient,
) -> None:
    install_id = uuid.uuid4()
    old = await register(client, install_id)
    assert (await client.post("/api/v1/auth/revoke", headers=bearer(old))).status_code == 204
    fresh = await register(client, install_id)
    stale = await client.post("/api/v1/auth/refresh", json={"refresh_token": old["refresh_token"]})
    assert stale.status_code == 401
    assert "reuse" not in stale.json()["detail"]
    assert (await client.get("/api/v1/preferences", headers=bearer(fresh))).status_code == 200
    rotated = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": fresh["refresh_token"]}
    )
    assert rotated.status_code == 200


async def test_revoked_device_cannot_authenticate(client: httpx.AsyncClient) -> None:
    install_id = uuid.uuid4()
    tokens = await register(client, install_id)
    await _set_device_revoked(tokens["device_id"])
    assert (await client.get("/api/v1/preferences", headers=bearer(tokens))).status_code == 401
    resp = await client.post(
        "/api/v1/auth/device",
        json={"platform": "android", "app_version": "0.1.0", "install_id": str(install_id)},
    )
    assert resp.status_code == 403
    refresh = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh.status_code == 401
