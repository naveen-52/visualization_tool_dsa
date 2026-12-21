import os
import threading
import time
from collections import deque
from functools import wraps
from flask import current_app, jsonify, request


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client IP."""

    def __init__(self):
        self._buckets = {}
        self._lock = threading.Lock()

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets.get(key)
            if q is None:
                q = deque()
                self._buckets[key] = q
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
                return False, retry_after
            q.append(now)
            # Periodic cleanup when bucket count grows
            if len(self._buckets) > 5000:
                stale = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
                for k in stale:
                    del self._buckets[k]
            return True, 0


_limiter = SlidingWindowRateLimiter()


def get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def rate_limit(scope: str, default_rpm: int, env_var: str = ""):
    """Decorator enforcing per-IP requests-per-minute limits."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_app.config.get("TESTING") and not current_app.config.get("ENFORCE_RATE_LIMIT_IN_TESTS"):
                return fn(*args, **kwargs)
            rpm = default_rpm
            if env_var:
                try:
                    rpm = int(os.environ.get(env_var, default_rpm))
                except ValueError:
                    rpm = default_rpm
            if rpm <= 0:
                return fn(*args, **kwargs)
            key = f"{scope}:{get_client_ip()}"
            allowed, retry_after = _limiter.is_allowed(key, rpm, 60)
            if not allowed:
                resp = jsonify({"success": False, "error": "Too many requests. Please try again later."})
                resp.status_code = 429
                resp.headers["Retry-After"] = str(retry_after)
                return resp
            return fn(*args, **kwargs)

        return wrapper

    return decorator
