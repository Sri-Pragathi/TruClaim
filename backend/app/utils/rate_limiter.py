"""In-memory sliding-window rate limiter for TruClaim API endpoints (Phase 23)."""

from __future__ import annotations

from collections import defaultdict, deque
from functools import wraps
import threading
import time
from typing import Callable

from flask import current_app, g, jsonify, request

_LOCK = threading.Lock()
_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def reset_rate_limiter() -> None:
    """Clear all in-memory rate limit buckets (used in tests)."""
    with _LOCK:
        _BUCKETS.clear()


def _client_identifier() -> str:
    user = getattr(g, "current_user", None)
    if user is not None and getattr(user, "id", None) is not None:
        return f"user:{user.id}"
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return f"ip:{forwarded or request.remote_addr or 'unknown'}"


def rate_limit(
    *,
    limit: int,
    window_seconds: int = 60,
    scope: str,
) -> Callable:
    """Apply a configurable sliding-window rate limit returning HTTP 429 on breach."""

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_app.config.get("RATE_LIMIT_ENABLED", True):
                return fn(*args, **kwargs)
            if current_app.config.get("TESTING") and not current_app.config.get(
                "RATE_LIMIT_IN_TESTING", False
            ):
                return fn(*args, **kwargs)

            now = time.monotonic()
            bucket_key = f"{scope}:{_client_identifier()}"
            cutoff = now - float(window_seconds)

            with _LOCK:
                q = _BUCKETS[bucket_key]
                while q and q[0] <= cutoff:
                    q.popleft()
                if len(q) >= limit:
                    retry_after = max(1, int(window_seconds - (now - q[0])))
                    resp = jsonify(
                        {
                            "status": "error",
                            "error": "rate_limit_exceeded",
                            "message": "Too many requests. Please retry after the cooldown period.",
                            "retry_after_seconds": retry_after,
                        }
                    )
                    resp.status_code = 429
                    resp.headers["Retry-After"] = str(retry_after)
                    return resp
                q.append(now)

            return fn(*args, **kwargs)

        return wrapper

    return decorator
