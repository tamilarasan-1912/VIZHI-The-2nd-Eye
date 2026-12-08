from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

from redis.asyncio import Redis


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    remaining: int
    retry_after_s: int


class SlidingWindowRateLimiter:
    """Sliding-window-log limiter on a Redis sorted set (one member per request).

    Atomic via MULTI/EXEC: trim old entries, add this request, count, set TTL.
    A rejected request is removed again so it does not consume quota.
    """

    def __init__(self, redis: Redis, prefix: str = "rl") -> None:
        self._redis = redis
        self._prefix = prefix

    async def hit(self, key: str, limit: int, window_s: int) -> RateLimitResult:
        now_ms = int(time.time() * 1000)
        window_ms = window_s * 1000
        redis_key = f"{self._prefix}:{key}"
        member = f"{now_ms}:{uuid.uuid4().hex}"
        async with self._redis.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(redis_key, 0, now_ms - window_ms)
            pipe.zadd(redis_key, {member: now_ms})
            pipe.zcard(redis_key)
            pipe.zrange(redis_key, 0, 0, withscores=True)
            pipe.pexpire(redis_key, window_ms)
            _, _, count, oldest, _ = await pipe.execute()
        if count <= limit:
            return RateLimitResult(allowed=True, remaining=limit - count, retry_after_s=0)
        await self._redis.zrem(redis_key, member)
        oldest_ms = int(oldest[0][1]) if oldest else now_ms
        retry_ms = max(oldest_ms + window_ms - now_ms, 0)
        return RateLimitResult(
            allowed=False, remaining=0, retry_after_s=max(1, -(-retry_ms // 1000))
        )
