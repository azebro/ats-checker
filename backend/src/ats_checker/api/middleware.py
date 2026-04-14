from __future__ import annotations

import time
from collections import defaultdict
from threading import Lock
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory sliding-window rate limiter.

    Production would use Redis; this is suitable for single-instance deployment.
    """

    def __init__(
        self,
        app: Any,
        requests_per_minute: int = 60,
        burst_limit: int = 10,
        trusted_proxies: set[str] | None = None,
    ) -> None:
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.burst_limit = burst_limit
        self.trusted_proxies = trusted_proxies or set()
        self._lock = Lock()
        self._requests: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next: Any) -> Response:  # noqa: ANN401
        """Check rate limits before processing request."""
        client_ip = self._get_client_ip(request)

        if request.url.path in {"/api/v1/health", "/api/v1/health/ready"}:
            response: Response = await call_next(request)
            return response

        if self._is_rate_limited(client_ip):
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."},
                headers={"Retry-After": "60"},
            )

        response = await call_next(request)
        return response

    def _get_client_ip(self, request: Request) -> str:
        client_host = request.client.host if request.client else "unknown"
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded and client_host in self.trusted_proxies:
            return forwarded.split(",")[0].strip()
        return client_host

    def _is_rate_limited(self, client_ip: str) -> bool:
        now = time.monotonic()
        window = 60.0

        with self._lock:
            self._requests[client_ip] = [
                request_time
                for request_time in self._requests[client_ip]
                if now - request_time < window
            ]

            if len(self._requests[client_ip]) >= self.requests_per_minute:
                return True

            self._requests[client_ip].append(now)
            return False


class RequestTimingMiddleware(BaseHTTPMiddleware):
    """Add X-Process-Time header to all responses."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:  # noqa: ANN401
        start = time.monotonic()
        response: Response = await call_next(request)
        process_time = time.monotonic() - start
        response.headers["X-Process-Time"] = f"{process_time:.4f}"
        return response
