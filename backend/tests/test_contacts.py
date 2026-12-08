from __future__ import annotations

import asyncio
import uuid
from typing import Any

import httpx

from tests.conftest import ClientFactory, bearer, register


def _contact(n: int, **extra: Any) -> dict[str, Any]:
    return {"name": f"Contact {n}", "phone_e164": f"+9198765432{n:02d}", **extra}


async def test_crud_and_first_contact_becomes_primary(client: httpx.AsyncClient) -> None:
    tokens = await register(client)
    h = bearer(tokens)
    first = await client.post("/api/v1/emergency-contacts", headers=h, json=_contact(1))
    assert first.status_code == 201
    assert first.json()["is_primary"] is True
    second = (
        await client.post(
            "/api/v1/emergency-contacts", headers=h, json=_contact(2, relationship="sister")
        )
    ).json()
    assert second["is_primary"] is False

    updated = await client.put(
        f"/api/v1/emergency-contacts/{second['id']}", headers=h, json={"is_primary": True}
    )
    assert updated.status_code == 200
    listed = (await client.get("/api/v1/emergency-contacts", headers=h)).json()
    assert [c["id"] for c in listed if c["is_primary"]] == [second["id"]]
    assert listed[0]["id"] == second["id"]

    cleared = await client.put(
        f"/api/v1/emergency-contacts/{second['id']}", headers=h, json={"relationship": None}
    )
    assert cleared.json()["relationship"] is None

    deleted = await client.delete(f"/api/v1/emergency-contacts/{first.json()['id']}", headers=h)
    assert deleted.status_code == 204
    assert len((await client.get("/api/v1/emergency-contacts", headers=h)).json()) == 1


async def test_rejects_non_e164_phone(client: httpx.AsyncClient) -> None:
    tokens = await register(client)
    for phone in ("9876543210", "+0123456789", "+91 98765 43210", "+91987654321012345"):
        resp = await client.post(
            "/api/v1/emergency-contacts",
            headers=bearer(tokens),
            json={"name": "X", "phone_e164": phone},
        )
        assert resp.status_code == 422, phone


async def test_contact_limit_enforced(client_factory: ClientFactory) -> None:
    client = await client_factory(max_emergency_contacts=2)
    h = bearer(await register(client))
    for n in range(2):
        assert (
            await client.post("/api/v1/emergency-contacts", headers=h, json=_contact(n))
        ).status_code == 201
    over = await client.post("/api/v1/emergency-contacts", headers=h, json=_contact(9))
    assert over.status_code == 409


async def test_cannot_touch_other_devices_contacts(client: httpx.AsyncClient) -> None:
    owner, other = bearer(await register(client)), bearer(await register(client))
    contact = (
        await client.post("/api/v1/emergency-contacts", headers=owner, json=_contact(1))
    ).json()
    url = f"/api/v1/emergency-contacts/{contact['id']}"
    assert (await client.put(url, headers=other, json={"name": "Hacked"})).status_code == 404
    assert (await client.delete(url, headers=other)).status_code == 404
    assert (await client.get("/api/v1/emergency-contacts", headers=other)).json() == []
    missing = f"/api/v1/emergency-contacts/{uuid.uuid4()}"
    assert (await client.delete(missing, headers=owner)).status_code == 404


async def test_concurrent_creates_respect_limit_and_single_primary(
    client_factory: ClientFactory,
) -> None:
    client = await client_factory(max_emergency_contacts=2)
    h = bearer(await register(client))
    responses = await asyncio.gather(
        *(client.post("/api/v1/emergency-contacts", headers=h, json=_contact(n)) for n in range(6))
    )
    assert sorted(r.status_code for r in responses) == [201, 201, 409, 409, 409, 409]
    listed = (await client.get("/api/v1/emergency-contacts", headers=h)).json()
    assert len(listed) == 2
    assert sum(c["is_primary"] for c in listed) == 1
