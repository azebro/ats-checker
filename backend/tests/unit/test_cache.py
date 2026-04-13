from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from ats_checker.core.cache import LLMResponseCache


@pytest.mark.unit
def test_cache_miss_returns_none() -> None:
    cache = LLMResponseCache()

    assert cache.get("missing") is None


@pytest.mark.unit
def test_cache_hit_returns_value() -> None:
    cache = LLMResponseCache()
    cache.set("key", {"value": 1})

    assert cache.get("key") == {"value": 1}


@pytest.mark.unit
def test_cache_ttl_expiry(monkeypatch: pytest.MonkeyPatch) -> None:
    current_time = 100.0

    def fake_monotonic() -> float:
        return current_time

    monkeypatch.setattr("ats_checker.core.cache.time.monotonic", fake_monotonic)

    cache = LLMResponseCache(ttl_seconds=5)
    cache.set("key", "value")
    assert cache.get("key") == "value"

    current_time = 106.0

    assert cache.get("key") is None


@pytest.mark.unit
def test_cache_max_size_eviction() -> None:
    cache = LLMResponseCache(max_size=2)
    cache.set("first", 1)
    cache.set("second", 2)
    cache.set("third", 3)

    assert cache.get("first") is None
    assert cache.get("second") == 2
    assert cache.get("third") == 3


@pytest.mark.unit
def test_cache_invalidation() -> None:
    cache = LLMResponseCache()
    cache.set("key", "value")

    assert cache.invalidate("key") is True
    assert cache.get("key") is None


@pytest.mark.unit
def test_cache_clear() -> None:
    cache = LLMResponseCache()
    cache.set("one", 1)
    cache.set("two", 2)

    cache.clear()

    assert cache.stats()["size"] == 0


@pytest.mark.unit
def test_cache_stats() -> None:
    cache = LLMResponseCache()
    cache.set("key", "value")
    assert cache.get("key") == "value"
    assert cache.get("missing") is None

    stats = cache.stats()

    assert stats["size"] == 1
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["hit_rate"] == pytest.approx(0.5)
    assert stats["ttl_seconds"] == 3600


@pytest.mark.unit
def test_cache_key_generation() -> None:
    key = LLMResponseCache.make_key("gpt-4.1", "abc123", "hello world")

    assert key.startswith("gpt-4.1:abc123:")
    assert len(key.split(":")) == 3
    assert len(key.split(":")[-1]) == 16


@pytest.mark.unit
def test_cache_thread_safety() -> None:
    cache = LLMResponseCache(max_size=200)

    def worker(index: int) -> str | None:
        key = f"key-{index % 25}"
        cache.set(key, index)
        value = cache.get(key)
        return str(value) if value is not None else None

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(worker, range(200)))

    assert any(result is not None for result in results)
    stats = cache.stats()
    assert stats["size"] <= 200
    assert stats["hits"] > 0
