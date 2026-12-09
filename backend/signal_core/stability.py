"""Circuit breaker: stop calling a dependency that keeps failing, and try again after a pause."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable


class CircuitBreaker:
    def __init__(self, failures: int = 3, reset_s: float = 60.0, clock: Callable[[], float] = time.monotonic):
        self.max_failures, self.reset_s, self.clock = failures, reset_s, clock
        self._failures = 0
        self._opened_at: float | None = None
        self._lock = threading.Lock()

    def allows(self) -> bool:
        """False while open. After the pause one caller is let through to test the dependency."""
        with self._lock:
            if self._opened_at is None:
                return True
            if self.clock() - self._opened_at < self.reset_s:
                return False
            self._opened_at = self.clock()  # half-open: block the others until this probe reports back
            return True

    def succeeded(self) -> None:
        with self._lock:
            self._failures, self._opened_at = 0, None

    def failed(self) -> None:
        with self._lock:
            self._failures += 1
            if self._failures >= self.max_failures:
                self._opened_at = self.clock()

    @property
    def is_open(self) -> bool:
        return self._opened_at is not None
