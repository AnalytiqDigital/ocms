"""Read-through cache with Redis as the shared store and a local fallback.

Only deterministic, role-independent payloads belong here. Eligibility
screening results are keyed by two monotonically increasing epoch counters:

* ``eligibility:officers`` — bumped whenever any officer record that feeds the
  engine changes (rank, corps, officer type, service dates, course history) or
  the officer becomes inactive.
* ``eligibility:course:<id>`` — bumped whenever that course or its rules change.

A cached page therefore stays valid until an input to the engine changes, and
never longer than the configured TTL. Epoch bumps survive a Redis restart
because they live in Redis; when Redis is unavailable the process falls back to
a local store and still invalidates correctly within that process.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Protocol

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings, get_settings

logger = logging.getLogger("ocms.cache")

OFFICER_EPOCH = "eligibility:officers"
COURSE_EPOCH = "eligibility:course:{course_id}"
_EPOCH_TTL_SECONDS = 60 * 60 * 24 * 30

# JSON null is a legitimate cached value (for example a null evaluation time);
# wrap payloads so a stored null is distinguishable from a cache miss.
_NULL = "__ocms_null__"


class CacheBackend(Protocol):
    async def get(self, key: str) -> str | None: ...

    async def set(self, key: str, value: str, ttl: int) -> None: ...

    async def delete(self, *keys: str) -> None: ...

    async def incr(self, key: str) -> int: ...

    async def mget(self, keys: list[str]) -> list[str | None]: ...

    async def clear(self, prefix: str) -> None: ...

    async def close(self) -> None: ...


class MemoryBackend:
    """Process-local store used by tests and when Redis is unreachable."""

    def __init__(self) -> None:
        self._values: dict[str, tuple[float, str]] = {}

    def _alive(self, key: str) -> bool:
        entry = self._values.get(key)
        if entry is None:
            return False
        expires_at, _ = entry
        if expires_at and expires_at <= time.monotonic():
            self._values.pop(key, None)
            return False
        return True

    async def get(self, key: str) -> str | None:
        if not self._alive(key):
            return None
        return self._values[key][1]

    async def set(self, key: str, value: str, ttl: int) -> None:
        expires_at = time.monotonic() + ttl if ttl > 0 else 0.0
        self._values[key] = (expires_at, value)

    async def delete(self, *keys: str) -> None:
        for key in keys:
            self._values.pop(key, None)

    async def incr(self, key: str) -> int:
        current = await self.get(key)
        value = int(current or 0) + 1
        await self.set(key, str(value), 0)
        return value

    async def mget(self, keys: list[str]) -> list[str | None]:
        return [await self.get(key) for key in keys]

    async def clear(self, prefix: str) -> None:
        for key in [key for key in self._values if key.startswith(prefix)]:
            self._values.pop(key, None)

    async def close(self) -> None:
        self._values.clear()


class RedisBackend:
    def __init__(self, url: str) -> None:
        self._client = Redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
        )

    async def get(self, key: str) -> str | None:
        return await self._client.get(key)

    async def set(self, key: str, value: str, ttl: int) -> None:
        if ttl > 0:
            await self._client.set(key, value, ex=ttl)
        else:
            await self._client.set(key, value)

    async def delete(self, *keys: str) -> None:
        if keys:
            await self._client.delete(*keys)

    async def incr(self, key: str) -> int:
        value = int(await self._client.incr(key))
        if value == 1:
            await self._client.expire(key, _EPOCH_TTL_SECONDS)
        return value

    async def mget(self, keys: list[str]) -> list[str | None]:
        if not keys:
            return []
        return list(await self._client.mget(keys))

    async def clear(self, prefix: str) -> None:
        batch: list[str] = []
        async for key in self._client.scan_iter(match=f"{prefix}*", count=500):
            batch.append(key)
            if len(batch) >= 500:
                await self._client.delete(*batch)
                batch.clear()
        if batch:
            await self._client.delete(*batch)

    async def close(self) -> None:
        await self._client.aclose()


class Cache:
    """Facade that degrades from Redis to memory instead of failing requests."""

    def __init__(self, settings: Settings | None = None, *, backend: str | None = None) -> None:
        self._settings = settings or get_settings()
        self._prefix = self._settings.cache_key_prefix.rstrip(":")
        self._memory = MemoryBackend()
        self._redis: RedisBackend | None = None
        self._degraded = False
        mode = backend or self._settings.cache_backend
        self._enabled = mode != "disabled" and self._settings.eligibility_cache_ttl_seconds > 0
        if self._enabled and mode in {"auto", "redis"}:
            self._redis = RedisBackend(self._settings.redis_url)

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def using_redis(self) -> bool:
        return self._redis is not None

    def key(self, *parts: object) -> str:
        return ":".join([self._prefix, "cache", "v1", *(str(part) for part in parts)])

    async def _call(self, operation: str, *args: Any) -> Any:
        if not self._enabled:
            return None
        backend: CacheBackend
        if self._redis is not None:
            try:
                return await getattr(self._redis, operation)(*args)
            except (RedisError, OSError) as exc:
                self._redis = None
                if not self._degraded:
                    self._degraded = True
                    logger.warning(
                        "Redis unavailable (%s); falling back to the in-process cache.",
                        exc,
                    )
                backend = self._memory
        else:
            backend = self._memory
        return await getattr(backend, operation)(*args)

    async def get_text(self, key: str) -> str | None:
        return await self._call("get", key)

    async def set_text(self, key: str, value: str, *, ttl: int | None = None) -> None:
        effective_ttl = (
            ttl if ttl is not None else self._settings.eligibility_cache_ttl_seconds
        )
        await self._call("set", key, value, effective_ttl)

    async def get_json(self, key: str) -> Any | None:
        raw = await self.get_text(key)
        if raw is None:
            return None
        try:
            payload = json.loads(raw)
        except ValueError:
            return None
        return None if payload == _NULL else payload

    async def set_json(self, key: str, value: Any, *, ttl: int | None = None) -> None:
        await self.set_text(key, json.dumps(_NULL if value is None else value), ttl=ttl)

    async def version(self, namespace: str) -> int:
        raw = await self._call("get", self.key("epoch", namespace))
        try:
            return int(raw or 0)
        except (TypeError, ValueError):
            return 0

    async def versions(self, namespaces: list[str]) -> list[int]:
        raw_values = await self._call("mget", [self.key("epoch", name) for name in namespaces])
        values: list[int] = []
        for raw in raw_values or []:
            try:
                values.append(int(raw or 0))
            except (TypeError, ValueError):
                values.append(0)
        return values

    async def bump(self, *namespaces: str) -> None:
        for namespace in namespaces:
            await self._call("incr", self.key("epoch", namespace))

    async def invalidate_course(self, course_id: object) -> None:
        await self.bump(COURSE_EPOCH.format(course_id=course_id))

    async def clear(self) -> None:
        if not self._enabled:
            return
        if self._redis is not None:
            try:
                await self._redis.clear(f"{self._prefix}:")
                return
            except (RedisError, OSError):
                self._redis = None
        await self._memory.clear(f"{self._prefix}:")

    async def close(self) -> None:
        if self._redis is not None:
            try:
                await self._redis.close()
            except (RedisError, OSError):
                pass
            self._redis = None
        await self._memory.close()


_cache: Cache | None = None


def get_cache() -> Cache:
    global _cache
    if _cache is None:
        _cache = Cache()
    return _cache


async def close_cache() -> None:
    global _cache
    if _cache is not None:
        await _cache.close()
        _cache = None


def reset_cache() -> None:
    """Discard the process singleton; tests rely on a clean store per case."""
    global _cache
    _cache = None


async def invalidate_officer_eligibility() -> None:
    """Any officer change can move a result in every course."""
    await get_cache().bump(OFFICER_EPOCH)


async def invalidate_course_eligibility(course_id: object) -> None:
    await get_cache().invalidate_course(course_id)


__all__ = [
    "COURSE_EPOCH",
    "OFFICER_EPOCH",
    "Cache",
    "MemoryBackend",
    "RedisBackend",
    "close_cache",
    "get_cache",
    "invalidate_course_eligibility",
    "invalidate_officer_eligibility",
    "reset_cache",
]
