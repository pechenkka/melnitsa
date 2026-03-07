from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict

logger = logging.getLogger(__name__)

_CLEANUP_INTERVAL_S = 120

class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, list[float]] = defaultdict(list)
        self._last_cleanup = time.monotonic()

    def is_allowed(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            self._maybe_cleanup(now)
            entries = self._counters[key]
            entries[:] = [t for t in entries if t > cutoff]
            if len(entries) >= limit:
                return False
            entries.append(now)
            return True

    def cooldown_check(self, key: str, cooldown_ms: int) -> bool:
        now = time.monotonic()
        cutoff = now - (cooldown_ms / 1000.0)
        with self._lock:
            self._maybe_cleanup(now)
            entries = self._counters.get(key)
            if entries and entries[-1] > cutoff:
                return False
            self._counters[key] = [now]
            return True

    def _maybe_cleanup(self, now: float) -> None:
        if now - self._last_cleanup < _CLEANUP_INTERVAL_S:
            return
        self._last_cleanup = now
        cutoff = now - _CLEANUP_INTERVAL_S
        stale = [k for k, v in self._counters.items() if not v or v[-1] < cutoff]
        for k in stale:
            del self._counters[k]

_fallback_limiter = InMemoryRateLimiter()

def get_fallback_limiter() -> InMemoryRateLimiter:
    return _fallback_limiter
