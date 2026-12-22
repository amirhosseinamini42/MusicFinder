"""Small thread-safe sliding-window limiter (per process; best effort on serverless)."""
import math
import threading
import time
from collections import deque
from typing import Callable, Dict


class SlidingWindowLimiter:
    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 2000,
    ) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit must be a positive integer")

        if (
            isinstance(window_seconds, bool)
            or not isinstance(window_seconds, (int, float))
            or not math.isfinite(window_seconds)
            or window_seconds <= 0
        ):
            raise ValueError("window_seconds must be a positive finite number")

        if isinstance(max_keys, bool) or not isinstance(max_keys, int) or max_keys <= 0:
            raise ValueError("max_keys must be a positive integer")

        self.limit = limit
        self.window = float(window_seconds)
        self._clock = clock
        self._max_keys = max_keys
        self._hits: Dict[str, deque] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = self._clock()
        cutoff = now - self.window

        with self._lock:
            q = self._hits.get(key)

            if q is not None:
                while q and q[0] <= cutoff:
                    q.popleft()

                if not q:
                    del self._hits[key]
                    q = None

            if q is None:
                if len(self._hits) >= self._max_keys:
                    expired_keys = []

                    for existing_key, existing_q in self._hits.items():
                        while existing_q and existing_q[0] <= cutoff:
                            existing_q.popleft()

                        if not existing_q:
                            expired_keys.append(existing_key)

                    for expired_key in expired_keys:
                        del self._hits[expired_key]

                    if len(self._hits) >= self._max_keys:
                        return False

                q = deque()
                self._hits[key] = q

            if len(q) >= self.limit:
                return False

            q.append(now)
            return True