"""
Cache backend (SDD §11.1: Redis cache, 10-min TTL for risk results).
Uses Redis when REDIS_URL is set, otherwise a thread-safe in-process TTL
store, so development and tests need no extra services.
"""
import json
import logging
import threading
import time
from typing import Any

from .config import settings

log = logging.getLogger("app.cache")


class _MemoryBackend:
    def __init__(self) -> None:
        self._data: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> str | None:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            if item[0] < time.monotonic():
                self._data.pop(key, None)
                return None
            return item[1]

    def set(self, key: str, value: str, ttl: int) -> None:
        with self._lock:
            self._data[key] = (time.monotonic() + ttl, value)

    def incr(self, key: str, ttl: int) -> int:
        with self._lock:
            now = time.monotonic()
            exp, val = self._data.get(key, (now + ttl, "0"))
            if exp < now:
                exp, val = now + ttl, "0"
            new = int(val) + 1
            self._data[key] = (exp, str(new))
            return new

    def clear(self) -> None:
        with self._lock:
            self._data.clear()

    def ping(self) -> bool:
        return True


class _RedisBackend:
    def __init__(self, url: str) -> None:
        import redis
        self._r = redis.Redis.from_url(url, decode_responses=True, socket_timeout=1)

    def get(self, key: str) -> str | None:
        return self._r.get(key)

    def set(self, key: str, value: str, ttl: int) -> None:
        self._r.set(key, value, ex=ttl)

    def incr(self, key: str, ttl: int) -> int:
        pipe = self._r.pipeline()
        pipe.incr(key)
        pipe.expire(key, ttl, nx=True)
        return int(pipe.execute()[0])

    def clear(self) -> None:
        self._r.flushdb()

    def ping(self) -> bool:
        return bool(self._r.ping())


class Cache:
    """Never lets a cache outage break a request: errors degrade to a miss."""

    def __init__(self) -> None:
        self.backend = _RedisBackend(settings.REDIS_URL) if settings.REDIS_URL else _MemoryBackend()
        self.kind = "redis" if settings.REDIS_URL else "memory"

    def get_json(self, key: str) -> Any | None:
        try:
            raw = self.backend.get(key)
            return None if raw is None else json.loads(raw)
        except Exception as exc:
            log.warning("cache get failed: %s", exc)
            return None

    def set_json(self, key: str, value: Any, ttl: int) -> None:
        try:
            self.backend.set(key, json.dumps(value), ttl)
        except Exception as exc:
            log.warning("cache set failed: %s", exc)

    def hit_counter(self, key: str, window_seconds: int) -> int:
        try:
            return self.backend.incr(key, window_seconds)
        except Exception as exc:
            log.warning("rate counter failed: %s", exc)
            return 0

    def healthy(self) -> bool:
        try:
            return self.backend.ping()
        except Exception:
            return False


cache = Cache()
