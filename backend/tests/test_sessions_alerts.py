from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import create_async_engine

from app.models import (
    AlertHistory,
    Device,
    EmergencyContact,
    RefreshToken,
    UsageSession,
    UserPreferences,
)
from tests.conftest import TEST_DATABASE_URL, ClientFactory, bearer, register


def _alert(priority: int, minutes_ago: int = 0, **extra: Any) -> dict[str, Any]:
    return {
        "priority": priority,
        "category": "vehicle" if priority == 0 else "scene",
        "message": f"alert p{priority}",
        "locale": "en",
        "source": "on_device",
        "confidence": 0.9,
        "created_at": (datetime.now(UTC) - timedelta(minutes=minutes_ago)).isoformat(),
        **extra,
    }


async def _enable_sync(client: httpx.AsyncClient, h: dict[str, str]) -> None:
    resp = await client.put("/api/v1/preferences", headers=h, json={"history_sync_enabled": True})
    assert resp.status_code == 200


async def test_session_start_and_end_is_idempotent(client: httpx.AsyncClient) -> None:
    h = bearer(await register(client))
    started = await client.post(
        "/api/v1/sessions", headers=h, json={"mode": "live_vision", "network_mode": "offline"}
    )
    assert started.status_code == 201
    assert started.json()["ended_at"] is None
    sid = started.json()["id"]
    ended = await client.patch(f"/api/v1/sessions/{sid}", headers=h, json={"ended": True})
    assert ended.status_code == 200
    ended_at = ended.json()["ended_at"]
    assert ended_at is not None
    again = await client.patch(f"/api/v1/sessions/{sid}", headers=h, json={"ended": True})
    assert again.json()["ended_at"] == ended_at


async def test_session_validation_and_ownership(client: httpx.AsyncClient) -> None:
    owner, other = bearer(await register(client)), bearer(await register(client))
    bad = await client.post(
        "/api/v1/sessions", headers=owner, json={"mode": "face_id", "network_mode": "online"}
    )
    assert bad.status_code == 422
    sid = (
        await client.post(
            "/api/v1/sessions", headers=owner, json={"mode": "ask_ai", "network_mode": "online"}
        )
    ).json()["id"]
    resp = await client.patch(f"/api/v1/sessions/{sid}", headers=other, json={"ended": True})
    assert resp.status_code == 404


async def test_alert_upload_requires_history_sync_opt_in(client: httpx.AsyncClient) -> None:
    h = bearer(await register(client))
    resp = await client.post("/api/v1/alerts:batch", headers=h, json={"alerts": [_alert(0)]})
    assert resp.status_code == 403


async def test_alert_batch_list_filter_and_delete(client: httpx.AsyncClient) -> None:
    h = bearer(await register(client))
    await _enable_sync(client, h)
    sid = (
        await client.post(
            "/api/v1/sessions", headers=h, json={"mode": "navigation", "network_mode": "offline"}
        )
    ).json()["id"]
    batch = [_alert(0, 30, session_id=sid), _alert(1, 20), _alert(4, 10), _alert(2, 0)]
    batch[1]["locale"] = "ta"
    batch[1]["message"] = "அருகில் ஒரு நபர் வருகிறார்"
    stored = await client.post("/api/v1/alerts:batch", headers=h, json={"alerts": batch})
    assert stored.status_code == 201
    assert stored.json() == {"stored": 4}

    listed = (await client.get("/api/v1/alerts", headers=h)).json()
    assert [a["priority"] for a in listed] == [2, 4, 1, 0]  # newest first
    assert listed[2]["message"] == "அருகில் ஒரு நபர் வருகிறார்"
    assert listed[3]["session_id"] == sid

    urgent = (await client.get("/api/v1/alerts?priority=0&priority=1", headers=h)).json()
    assert sorted(a["priority"] for a in urgent) == [0, 1]
    since = (datetime.now(UTC) - timedelta(minutes=15)).isoformat()
    recent = (await client.get("/api/v1/alerts", headers=h, params={"since": since})).json()
    assert [a["priority"] for a in recent] == [2, 4]
    assert len((await client.get("/api/v1/alerts?limit=1", headers=h)).json()) == 1
    assert (await client.get("/api/v1/alerts?priority=7", headers=h)).status_code == 422

    assert (await client.delete("/api/v1/alerts", headers=h)).status_code == 204
    assert (await client.get("/api/v1/alerts", headers=h)).json() == []


async def test_alert_validation(client_factory: ClientFactory) -> None:
    client = await client_factory(max_alert_batch=2)
    h = bearer(await register(client))
    await _enable_sync(client, h)
    future = _alert(0)
    future["created_at"] = (datetime.now(UTC) + timedelta(hours=1)).isoformat()
    naive = _alert(0)
    naive["created_at"] = datetime.now(UTC).replace(tzinfo=None).isoformat()
    for bad in (_alert(5), future, naive, _alert(0, confidence=1.5), _alert(0, locale="hi")):
        resp = await client.post("/api/v1/alerts:batch", headers=h, json={"alerts": [bad]})
        assert resp.status_code == 422, bad
    too_many = await client.post(
        "/api/v1/alerts:batch", headers=h, json={"alerts": [_alert(1)] * 3}
    )
    assert too_many.status_code == 413
    assert (
        await client.post("/api/v1/alerts:batch", headers=h, json={"alerts": []})
    ).status_code == 422


async def test_alert_cannot_reference_other_devices_session(client: httpx.AsyncClient) -> None:
    owner, other = bearer(await register(client)), bearer(await register(client))
    await _enable_sync(client, other)
    sid = (
        await client.post(
            "/api/v1/sessions", headers=owner, json={"mode": "ask_ai", "network_mode": "online"}
        )
    ).json()["id"]
    for session_id in (sid, str(uuid.uuid4())):
        resp = await client.post(
            "/api/v1/alerts:batch",
            headers=other,
            json={"alerts": [_alert(1, session_id=session_id)]},
        )
        assert resp.status_code == 404
    assert (await client.get("/api/v1/alerts", headers=other)).json() == []


async def test_delete_me_erases_all_device_data(client: httpx.AsyncClient) -> None:
    keep = await register(client)
    tokens = await register(client)
    h = bearer(tokens)
    await _enable_sync(client, h)
    await client.post(
        "/api/v1/emergency-contacts", headers=h, json={"name": "A", "phone_e164": "+919876543210"}
    )
    await client.post(
        "/api/v1/sessions", headers=h, json={"mode": "ask_ai", "network_mode": "online"}
    )
    await client.post("/api/v1/alerts:batch", headers=h, json={"alerts": [_alert(0)]})

    assert (await client.delete("/api/v1/me", headers=h)).status_code == 204
    assert (await client.get("/api/v1/preferences", headers=h)).status_code == 401
    refresh = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh.status_code == 401

    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.connect() as conn:
        device_id = uuid.UUID(tokens["device_id"])
        columns = (
            Device.id,
            UserPreferences.device_id,
            EmergencyContact.device_id,
            UsageSession.device_id,
            AlertHistory.device_id,
            RefreshToken.device_id,
        )
        for column in columns:
            count = await conn.scalar(select(func.count()).where(column == device_id))
            assert count == 0, column
        remaining = await conn.scalar(select(func.count()).select_from(Device))
    await engine.dispose()
    assert remaining == 1
    assert (await client.get("/api/v1/preferences", headers=bearer(keep))).status_code == 200


async def test_disabling_history_sync_deletes_server_copy(client: httpx.AsyncClient) -> None:
    h = bearer(await register(client))
    await _enable_sync(client, h)
    await client.post("/api/v1/alerts:batch", headers=h, json={"alerts": [_alert(1), _alert(2)]})
    assert len((await client.get("/api/v1/alerts", headers=h)).json()) == 2
    resp = await client.put("/api/v1/preferences", headers=h, json={"history_sync_enabled": False})
    assert resp.status_code == 200
    assert (await client.get("/api/v1/alerts", headers=h)).json() == []
