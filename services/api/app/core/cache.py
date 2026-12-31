import hashlib
import time
from typing import Protocol

import redis


class CacheBackend(Protocol):
    def get(self, key: str) -> str | None: ...

    def setex(self, key: str, ttl_seconds: int, value: str) -> None: ...

    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int: ...


class InMemoryCacheBackend:
    """In-memory TTL cache and counter for tests and local runs without Redis."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float]] = {}
        self._counters: dict[str, tuple[int, float]] = {}

    def get(self, key: str) -> str | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def setex(self, key: str, ttl_seconds: int, value: str) -> None:
        self._store[key] = (value, time.monotonic() + ttl_seconds)

    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        now = time.monotonic()
        entry = self._counters.get(key)
        if entry is None or now >= entry[1]:
            self._counters[key] = (1, now + ttl_seconds)
            return 1
        count = entry[0] + 1
        self._counters[key] = (count, entry[1])
        return count


class RedisCacheBackend:
    """Redis-backed cache and fixed-window rate limiter."""

    def __init__(self, redis_url: str) -> None:
        self._client = redis.Redis.from_url(redis_url, decode_responses=True)

    def get(self, key: str) -> str | None:
        val = self._client.get(key)
        return str(val) if val is not None else None

    def setex(self, key: str, ttl_seconds: int, value: str) -> None:
        self._client.setex(key, ttl_seconds, value)

    def incr_with_ttl(self, key: str, ttl_seconds: int) -> int:
        count = int(self._client.incr(key))
        if count == 1:
            self._client.expire(key, ttl_seconds)
        return count


class QueryCache:
    """Caches grounded policy answers by normalized query and top_k."""

    def __init__(self, backend: CacheBackend, ttl_seconds: int = 300) -> None:
        self._backend = backend
        self._ttl_seconds = ttl_seconds

    @staticmethod
    def _make_key(query: str, top_k: int) -> str:
        normalized = " ".join(query.lower().split())
        digest = hashlib.sha256(f"{normalized}|{top_k}".encode()).hexdigest()
        return f"policy_query:{digest}"

    def get(self, query: str, top_k: int) -> str | None:
        return self._backend.get(self._make_key(query, top_k))

    def set(self, query: str, top_k: int, payload_json: str) -> None:
        self._backend.setex(self._make_key(query, top_k), self._ttl_seconds, payload_json)


class RateLimiter:
    """Fixed-window per-client rate limiter."""

    def __init__(
        self,
        backend: CacheBackend,
        max_requests: int = 30,
        window_seconds: int = 60,
    ) -> None:
        self._backend = backend
        self._max_requests = max_requests
        self._window_seconds = window_seconds

    def allow(self, client_id: str) -> bool:
        count = self._backend.incr_with_ttl(
            f"rl:{client_id}",
            ttl_seconds=self._window_seconds,
        )
        return count <= self._max_requests
