"""Integration fixtures: tests run against a REAL PostgreSQL and Redis.

Defaults match `docker compose up postgres redis` (see repo docker-compose.yml);
override with VIZHI_TEST_DATABASE_URL / VIZHI_TEST_REDIS_URL. Tests fail (not skip)
when the services are unreachable so a green run always means a real database run.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = os.environ.get(
    "VIZHI_TEST_DATABASE_URL",
    "postgresql+asyncpg://vizhi:vizhi_local_dev@localhost:5432/vizhi_test",
)
TEST_REDIS_URL = os.environ.get("VIZHI_TEST_REDIS_URL", "redis://localhost:6379/15")
TEST_JWT_SECRET = "test-only-jwt-secret-" + "0" * 32

TABLES = (
    "alert_history",
    "sessions",
    "emergency_contacts",
    "user_preferences",
    "refresh_tokens",
    "devices",
)


def run_alembic(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env={
            **os.environ,
            "VIZHI_DATABASE_URL": TEST_DATABASE_URL,
            "VIZHI_JWT_SECRET": TEST_JWT_SECRET,
        },
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture(scope="session", autouse=True)
def _migrated_database() -> None:
    result = run_alembic("upgrade", "head")
    assert result.returncode == 0, result.stderr


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "env": "test",
        "log_level": "WARNING",
        "database_url": TEST_DATABASE_URL,
        "redis_url": TEST_REDIS_URL,
        "jwt_secret": TEST_JWT_SECRET,
        "rate_limit_auth_per_min": 1000,
        "rate_limit_api_per_min": 1000,
    }
    values.update(overrides)
    return Settings(**values)


@pytest.fixture
async def clean_state() -> AsyncIterator[None]:
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {', '.join(TABLES)} CASCADE"))
    await engine.dispose()
    redis = Redis.from_url(TEST_REDIS_URL)
    await redis.flushdb()
    await redis.aclose()
    yield


ClientFactory = Callable[..., Awaitable[httpx.AsyncClient]]


@pytest.fixture
async def client_factory(clean_state: None) -> AsyncIterator[ClientFactory]:
    """Builds an app with a real lifespan (engine + Redis) and an httpx client for it."""
    stack: list[tuple[Any, httpx.AsyncClient]] = []

    async def factory(**overrides: Any) -> httpx.AsyncClient:
        app = create_app(make_settings(**overrides))
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        )
        stack.append((lifespan, client))
        return client

    yield factory
    for lifespan, client in reversed(stack):
        await client.aclose()
        await lifespan.__aexit__(None, None, None)


@pytest.fixture
async def client(client_factory: ClientFactory) -> httpx.AsyncClient:
    return await client_factory()


async def register(
    client: httpx.AsyncClient, install_id: uuid.UUID | None = None, platform: str = "android"
) -> dict[str, Any]:
    resp = await client.post(
        "/api/v1/auth/device",
        json={
            "platform": platform,
            "app_version": "0.1.0",
            "install_id": str(install_id or uuid.uuid4()),
        },
    )
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    return body


def bearer(tokens: dict[str, Any]) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}
