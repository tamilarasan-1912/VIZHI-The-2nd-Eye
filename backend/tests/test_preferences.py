from __future__ import annotations

import httpx

from tests.conftest import bearer, register


async def test_partial_update_persists_and_leaves_other_fields(client: httpx.AsyncClient) -> None:
    tokens = await register(client)
    resp = await client.put(
        "/api/v1/preferences",
        headers=bearer(tokens),
        json={"locale": "ta", "speech_rate": 1.5, "history_sync_enabled": True},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["locale"] == "ta"
    assert body["speech_rate"] == 1.5
    assert body["history_sync_enabled"] is True
    assert body["haptics_enabled"] is True
    fetched = (await client.get("/api/v1/preferences", headers=bearer(tokens))).json()
    assert fetched == body


async def test_rejects_out_of_range_and_unknown_fields(client: httpx.AsyncClient) -> None:
    tokens = await register(client)
    for payload in (
        {"speech_rate": 3.0},
        {"locale": "fr"},
        {"p4_min_interval_s": 1},
        {"alert_frequency": "always"},
        {"face_recognition": True},
    ):
        resp = await client.put("/api/v1/preferences", headers=bearer(tokens), json=payload)
        assert resp.status_code == 422, payload


async def test_preferences_are_isolated_per_device(client: httpx.AsyncClient) -> None:
    a, b = await register(client), await register(client)
    await client.put("/api/v1/preferences", headers=bearer(a), json={"locale": "ta"})
    assert (await client.get("/api/v1/preferences", headers=bearer(b))).json()["locale"] == "en"
