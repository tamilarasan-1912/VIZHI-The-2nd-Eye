from __future__ import annotations

from collections.abc import AsyncIterator

from tests.conftest import ClientFactory


async def test_health_and_ready(client_factory: ClientFactory) -> None:
    client = await client_factory()
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    ready = await client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "checks": {"database": "ok", "redis": "ok"}}


async def test_ready_reports_unavailable_redis(client_factory: ClientFactory) -> None:
    client = await client_factory(redis_url="redis://127.0.0.1:1/0")
    resp = await client.get("/api/v1/ready")
    assert resp.status_code == 503
    assert resp.json()["checks"] == {"database": "ok", "redis": "unavailable"}


async def test_request_id_is_echoed_or_generated(client_factory: ClientFactory) -> None:
    client = await client_factory()
    echoed = await client.get("/api/v1/health", headers={"X-Request-ID": "req-123"})
    assert echoed.headers["x-request-id"] == "req-123"
    generated = await client.get("/api/v1/health")
    assert len(generated.headers["x-request-id"]) == 32


async def test_unknown_route_returns_problem_json(client_factory: ClientFactory) -> None:
    client = await client_factory()
    resp = await client.get("/api/v1/does-not-exist")
    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert resp.json()["status"] == 404


async def test_oversized_bodies_rejected_before_auth(client_factory: ClientFactory) -> None:
    client = await client_factory(max_request_body_bytes=2048)
    declared = await client.post("/api/v1/alerts:batch", content=b"x" * 4096)
    assert declared.status_code == 413
    assert declared.headers["content-type"].startswith("application/problem+json")
    assert "x-request-id" in declared.headers

    async def chunks() -> AsyncIterator[bytes]:
        for _ in range(4):
            yield b"x" * 1024

    streamed = await client.post("/api/v1/alerts:batch", content=chunks())
    assert streamed.status_code == 413
    small = await client.post("/api/v1/alerts:batch", json={"alerts": []})
    assert small.status_code == 401
