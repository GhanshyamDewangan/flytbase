import re
import time
from collections import defaultdict, deque

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


_PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(api\s+key|secret|password|env)", re.IGNORECASE),
    re.compile(r"drop\s+table|delete\s+from|;\s*--", re.IGNORECASE),
]


def sanitize_user_query(text: str) -> tuple[str, bool]:
    """
    Sanitize natural-language input and flag potential prompt-injection attempts.
    Returns (cleaned_text, is_suspicious).
    """
    cleaned = " ".join(text.strip().split())
    suspicious = any(pattern.search(cleaned) for pattern in _PROMPT_INJECTION_PATTERNS)
    return cleaned[:1000], suspicious


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Reject payloads exceeding configured max_request_size_bytes."""

    def __init__(self, app, max_bytes: int) -> None:
        super().__init__(app)
        self.max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > self.max_bytes:
            return JSONResponse(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                content={
                    "error": {
                        "code": "PAYLOAD_TOO_LARGE",
                        "message": f"Request exceeds maximum size of {self.max_bytes} bytes.",
                        "details": {},
                    }
                },
            )
        return await call_next(request)


class SimpleRateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory sliding-window rate limiter per client IP."""

    def __init__(self, app, max_requests_per_minute: int) -> None:
        super().__init__(app)
        self.max_requests = max_requests_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        if settings.app_env == "test":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window_start = now - 60.0
        bucket = self._hits[client_ip]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Rate limit exceeded. Please retry shortly.",
                        "details": {},
                    }
                },
            )
        bucket.append(now)
        return await call_next(request)
