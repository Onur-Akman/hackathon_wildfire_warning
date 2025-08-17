import time
import functools
import threading
import asyncio
from typing import Any, Callable, Hashable


class TTLCache:
    def __init__(self, ttl_seconds: int = 300, maxsize: int = 256):
        self.ttl_seconds = ttl_seconds
        self.maxsize = maxsize
        self._store: dict[Hashable, tuple[float, Any]] = {}
        self._lock = threading.RLock()

    def get(self, key: Hashable) -> Any | None:
        with self._lock:
            item = self._store.get(key)
            if not item:
                return None
            expires_at, value = item
            if time.time() > expires_at:
                self._store.pop(key, None)
                return None
            return value

    def set(self, key: Hashable, value: Any) -> None:
        with self._lock:
            if len(self._store) >= self.maxsize:
                # simple eviction: remove oldest
                oldest_key = min(self._store.items(), key=lambda kv: kv[1][0])[0] if self._store else None
                if oldest_key is not None:
                    self._store.pop(oldest_key, None)
            self._store[key] = (time.time() + self.ttl_seconds, value)


def make_ttl_cache(ttl_seconds: int = 300, maxsize: int = 256) -> TTLCache:
    return TTLCache(ttl_seconds=ttl_seconds, maxsize=maxsize)


def ttl_cache(ttl_seconds: int = 300, maxsize: int = 256):
    cache = TTLCache(ttl_seconds=ttl_seconds, maxsize=maxsize)

    def decorator(func: Callable):
        if asyncio.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                key = (func.__name__, args, tuple(sorted(kwargs.items())))
                cached = cache.get(key)
                if cached is not None:
                    return cached
                result = await func(*args, **kwargs)
                cache.set(key, result)
                return result

            return async_wrapper
        else:

            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs):
                key = (func.__name__, args, tuple(sorted(kwargs.items())))
                cached = cache.get(key)
                if cached is not None:
                    return cached
                result = func(*args, **kwargs)
                cache.set(key, result)
                return result

            return sync_wrapper

    return decorator


