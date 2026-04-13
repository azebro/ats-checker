from __future__ import annotations

import hashlib
import time
from threading import Lock
from typing import Any


class LLMResponseCache:
    """In-memory cache for LLM responses to avoid duplicate calls."""

    def __init__(self, max_size: int = 1000, ttl_seconds: int = 3600) -> None:
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, CacheEntry] = {}
        self._lock = Lock()
        self._hits = 0
        self._misses = 0

    def get(self, key: str) -> Any | None:
        """Get cached response. Returns None on miss or expiry."""
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                self._misses += 1
                return None

            if time.monotonic() - entry.created_at > self.ttl_seconds:
                del self._cache[key]
                self._misses += 1
                return None

            entry.access_count += 1
            self._hits += 1
            return entry.value

    def set(self, key: str, value: Any) -> None:
        """Cache a response."""
        with self._lock:
            if len(self._cache) >= self.max_size:
                self._evict()
            self._cache[key] = CacheEntry(value=value, created_at=time.monotonic())

    def invalidate(self, key: str) -> bool:
        """Remove a specific cache entry."""
        with self._lock:
            return self._cache.pop(key, None) is not None

    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()

    def stats(self) -> dict[str, Any]:
        """Return cache statistics."""
        with self._lock:
            total = self._hits + self._misses
            return {
                "size": len(self._cache),
                "max_size": self.max_size,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": self._hits / total if total > 0 else 0.0,
                "ttl_seconds": self.ttl_seconds,
            }

    def _evict(self) -> None:
        """Evict the oldest cached entry."""
        if not self._cache:
            return

        oldest_key = min(self._cache, key=lambda key: self._cache[key].created_at)
        del self._cache[oldest_key]

    @staticmethod
    def make_key(model_id: str, prompt_hash: str, input_text: str) -> str:
        """Generate a cache key from model, prompt, and input text."""
        text_hash = hashlib.sha256(input_text.encode("utf-8")).hexdigest()[:16]
        return f"{model_id}:{prompt_hash}:{text_hash}"


class CacheEntry:
    __slots__ = ("value", "created_at", "access_count")

    def __init__(self, value: Any, created_at: float) -> None:
        self.value = value
        self.created_at = created_at
        self.access_count = 0


default_llm_response_cache = LLMResponseCache()
