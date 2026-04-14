from __future__ import annotations

from collections.abc import Generator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request

from ats_checker.api.middleware import RateLimitMiddleware, RequestTimingMiddleware

pytestmark = pytest.mark.unit


def _build_test_app(*, requests_per_minute: int = 60) -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestTimingMiddleware)
    app.add_middleware(RateLimitMiddleware, requests_per_minute=requests_per_minute)

    @app.get("/limited")
    async def limited() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/health")
    async def health() -> dict[str, str]:
        return {"status": "healthy"}

    @app.get("/api/v1/health/ready")
    async def ready() -> dict[str, str]:
        return {"status": "ready"}

    return app


@pytest.fixture
def client() -> Generator[TestClient]:
    with TestClient(_build_test_app(requests_per_minute=2)) as test_client:
        yield test_client


def _build_request(
    *,
    path: str = "/limited",
    headers: list[tuple[bytes, bytes]] | None = None,
    client: tuple[str, int] | None = ("127.0.0.1", 12345),
) -> Request:
    scope: dict[str, Any] = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": b"",
        "headers": headers or [],
        "client": client,
        "server": ("testserver", 80),
    }
    return Request(scope)


def test_rate_limiting_under_and_at_limit(client: TestClient) -> None:
    first = client.get("/limited")
    second = client.get("/limited")

    assert first.status_code == 200
    assert second.status_code == 200


def test_rate_limiting_over_limit(client: TestClient) -> None:
    client.get("/limited")
    client.get("/limited")
    response = client.get("/limited")

    assert response.status_code == 429
    assert response.json() == {"detail": "Rate limit exceeded. Please try again later."}
    assert response.headers["Retry-After"] == "60"


def test_rate_limit_window_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    current_time = 100.0

    def fake_monotonic() -> float:
        return current_time

    monkeypatch.setattr("ats_checker.api.middleware.time.monotonic", fake_monotonic)

    app = _build_test_app(requests_per_minute=2)
    with TestClient(app) as test_client:
        assert test_client.get("/limited").status_code == 200
        current_time = 101.0
        assert test_client.get("/limited").status_code == 200
        current_time = 161.5
        assert test_client.get("/limited").status_code == 200


def test_health_endpoints_bypass_rate_limit() -> None:
    app = _build_test_app(requests_per_minute=1)

    with TestClient(app) as test_client:
        assert test_client.get("/api/v1/health").status_code == 200
        assert test_client.get("/api/v1/health").status_code == 200
        assert test_client.get("/api/v1/health/ready").status_code == 200
        assert test_client.get("/limited").status_code == 200
        assert test_client.get("/limited").status_code == 429


def test_request_timing_header(client: TestClient) -> None:
    response = client.get("/limited")

    assert response.status_code == 200
    assert "X-Process-Time" in response.headers
    assert float(response.headers["X-Process-Time"]) >= 0.0


def test_client_ip_extraction_direct() -> None:
    middleware = RateLimitMiddleware(app=FastAPI())
    request = _build_request(client=("203.0.113.10", 8080))

    assert middleware._get_client_ip(request) == "203.0.113.10"


def test_client_ip_extraction_forwarded_for() -> None:
    middleware = RateLimitMiddleware(app=FastAPI(), trusted_proxies={"203.0.113.10"})
    request = _build_request(
        headers=[(b"x-forwarded-for", b"198.51.100.1, 203.0.113.7")],
        client=("203.0.113.10", 8080),
    )

    assert middleware._get_client_ip(request) == "198.51.100.1"


@pytest.mark.unit
def test_client_ip_ignores_forwarded_for_from_untrusted_proxy() -> None:
    middleware = RateLimitMiddleware(app=FastAPI())
    request = _build_request(
        headers=[(b"x-forwarded-for", b"198.51.100.1, 203.0.113.7")],
        client=("203.0.113.10", 8080),
    )

    assert middleware._get_client_ip(request) == "203.0.113.10"
