import time
import threading
from collections import defaultdict
from typing import Dict, List
from fastapi import HTTPException, status


class LoginRateLimiter:
    """
    In-memory sliding-window rate limiter for sensitive authentication endpoints.
    Protects against credential stuffing and brute-force attacks without requiring Redis.
    Thread-safe and self-evicting.
    """

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._attempts: Dict[str, List[float]] = defaultdict(list)

    def _cleanup_window(self, identifier: str, now: float) -> None:
        """Remove timestamps outside the sliding window."""
        cutoff = now - self.window_seconds
        self._attempts[identifier] = [t for t in self._attempts[identifier] if t > cutoff]

    def check_rate_limit(self, identifier: str) -> None:
        """
        Check if identifier has exceeded failed attempts threshold.
        Raises HTTP 429 if rate limit is exceeded.
        """
        now = time.time()
        with self._lock:
            self._cleanup_window(identifier, now)
            attempts = self._attempts.get(identifier, [])
            if len(attempts) >= self.max_attempts:
                oldest = attempts[0]
                retry_after = int(self.window_seconds - (now - oldest)) + 1
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Too many failed login attempts. Please try again in {retry_after} seconds.",
                    headers={"Retry-After": str(retry_after)},
                )

    def record_failure(self, identifier: str) -> None:
        """Record a failed login attempt."""
        now = time.time()
        with self._lock:
            self._cleanup_window(identifier, now)
            self._attempts[identifier].append(now)

    def record_success(self, identifier: str) -> None:
        """Reset failed attempts on successful login."""
        with self._lock:
            if identifier in self._attempts:
                del self._attempts[identifier]

    def reset_all(self) -> None:
        """Reset all rate limiter state (useful for test isolation)."""
        with self._lock:
            self._attempts.clear()


# Default singleton instance: 5 failed attempts per 60 seconds
login_rate_limiter = LoginRateLimiter(max_attempts=5, window_seconds=60)
