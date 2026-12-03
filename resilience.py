"""Shared resilience primitives (used by the LLM client and by the data providers)."""

from __future__ import annotations

import time
from typing import Callable, Optional


class CircuitBreaker:
    def __init__(self, threshold: int = 3, cooldown_s: float = 30.0, clock: Callable[[], float] = time.monotonic) -> None:
        self.threshold = threshold
        self.cooldown_s = cooldown_s
        self._clock = clock
        self._failures = 0
        self._opened_at: Optional[float] = None

    @property
    def is_open(self) -> bool:
        return self._opened_at is not None and (self._clock() - self._opened_at) < self.cooldown_s

    def allow(self) -> bool:
        """Closed -> allow; open -> deny until the cooldown passes, then allow a trial call."""
        if self._opened_at is None:
            return True
        if (self._clock() - self._opened_at) >= self.cooldown_s:
            return True  # half-open trial
        return False

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.threshold or self._opened_at is not None:
            self._opened_at = self._clock()
