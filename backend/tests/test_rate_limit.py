from __future__ import annotations

import uuid

from redis.asyncio import Redis

from app.services.rate_limit import SlidingWindowRateLimiter
from tests.conftest import TEST_REDIS_URL, ClientFactory, bearer, register


async def test_limiter_allows_up_to_limit_then_blocks(clean_state: None) -> None:
    redis = Redis.from_url(TEST_REDIS_URL, decode_responses=True)
    limiter = SlidingWindowRateLimiter(redis)
    key = f"unit:{uuid.uuid4()}"
    results = [await limiter.hit(key, limit=3, window_s=60) for _ in range(5)]
    assert [r.allowed for r in results] == [True, True, True, False, False]
    assert [r.remaining for r in results[:3]] == [2, 1, 0]
    assert 1 <= results[3].retry_after_s <= 60
    # Rejected hits are not counted against the window.
    assert await redis.zcard(f"rl:{key}") == 3
    await redis.aclose()


async def test_auth_endpoint_is_rate_limited_per_ip(client_factory: ClientFactory) -> None:
    client = await client_factory(rate_limit_auth_per_min=2)
    await register(client)
    await register(client)
    blocked = await client.post(
        "/api/v1/auth/device",
        json={"platform": "android", "app_version": "0.1.0", "install_id": str(uuid.uuid4())},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1
    assert blocked.headers["content-type"].startswith("application/problem+json")


async def test_api_is_rate_limited_per_device(client_factory: ClientFactory) -> None:
    client = await client_factory(rate_limit_api_per_min=3)
    a, b = await register(client), await register(client)
    statuses = [
        (await client.get("/api/v1/preferences", headers=bearer(a))).status_code for _ in range(4)
    ]
    assert statuses == [200, 200, 200, 429]
    # Another device has its own budget.
    assert (await client.get("/api/v1/preferences", headers=bearer(b))).status_code == 200
