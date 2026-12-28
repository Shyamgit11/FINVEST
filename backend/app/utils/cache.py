"""Small cache facade: Redis when REDIS_URL is set, otherwise an in-process TTL store."""

import json
import logging
import threading
import time
from collections.abc import Callable
from functools import lru_cache
from typing import Any, Protocol

import redis

from app.core.config import get_settings

logger = logging.getLogger("finvest.cache")


class Cache(Protocol):
    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl: int) -> None: ...
    def increment(self, key: str, ttl: int) -> int: ...


class MemoryCache:
    def __init__(self, max_items: int = 5000) -> None:
        self._data: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()
        self._max = max_items

    def _prune(self) -> None:
        if len(self._data) < self._max:
            return
        now = time.monotonic()
        self._data = {k: v for k, v in self._data.items() if v[0] > now}
        while len(self._data) >= self._max:
            self._data.pop(next(iter(self._data)))

    def get(self, key: str) -> Any | None:
        with self._lock:
            item = self._data.get(key)
            return item[1] if item and item[0] > time.monotonic() else None

    def set(self, key: str, value: Any, ttl: int) -> None:
        with self._lock:
            self._prune()
            self._data[key] = (time.monotonic() + ttl, value)

    def increment(self, key: str, ttl: int) -> int:
        with self._lock:
            item = self._data.get(key)
            if not item or item[0] <= time.monotonic():
                self._prune()
                item = (time.monotonic() + ttl, 0)
            self._data[key] = (item[0], item[1] + 1)
            return item[1] + 1

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


class RedisCache:
    """Falls back to the in-process cache whenever Redis cannot be reached."""

    def __init__(self, url: str) -> None:
        self._client = redis.Redis.from_url(url, socket_timeout=1, socket_connect_timeout=1)
        self._fallback = MemoryCache()

    def get(self, key: str) -> Any | None:
        try:
            raw = self._client.get(f"finvest:{key}")
            return json.loads(raw) if raw is not None else None
        except redis.RedisError as exc:
            logger.warning("Redis unavailable, using in-process cache: %s", type(exc).__name__)
            return self._fallback.get(key)

    def set(self, key: str, value: Any, ttl: int) -> None:
        try:
            self._client.set(f"finvest:{key}", json.dumps(value), ex=ttl)
        except redis.RedisError:
            self._fallback.set(key, value, ttl)

    def increment(self, key: str, ttl: int) -> int:
        try:
            name = f"finvest:{key}"
            with self._client.pipeline() as pipe:
                pipe.set(name, 0, ex=ttl, nx=True)
                pipe.incr(name)
                return int(pipe.execute()[1])
        except redis.RedisError:
            return self._fallback.increment(key, ttl)


@lru_cache
def get_cache() -> Cache:
    url = get_settings().redis_url
    return RedisCache(url) if url else MemoryCache()


def cached(key: str, ttl: int, producer: Callable[[], Any]) -> Any:
    """Return the cached JSON-compatible value for key, producing and storing it on a miss."""
    cache = get_cache()
    value = cache.get(key)
    if value is None:
        value = producer()
        cache.set(key, value, ttl)
    return value
