import time
from collections.abc import Callable
from enum import StrEnum

DEFAULT_FAILURE_THRESHOLD = 3
DEFAULT_BASE_BACKOFF_SECONDS = 30.0
DEFAULT_MAX_BACKOFF_SECONDS = 300.0


class BreakerState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half-open"


class CircuitBreaker:
    """Per-feed breaker that backs off repeated fetch failures and probes once."""

    def __init__(
        self,
        *,
        failure_threshold: int = DEFAULT_FAILURE_THRESHOLD,
        base_backoff_seconds: float = DEFAULT_BASE_BACKOFF_SECONDS,
        max_backoff_seconds: float = DEFAULT_MAX_BACKOFF_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure threshold must be at least 1")
        if base_backoff_seconds <= 0:
            raise ValueError("base backoff must be positive")
        if max_backoff_seconds < base_backoff_seconds:
            raise ValueError("max backoff must not be smaller than base backoff")
        self._failure_threshold = failure_threshold
        self._base_backoff = base_backoff_seconds
        self._max_backoff = max_backoff_seconds
        self._clock = clock
        self._state = BreakerState.CLOSED
        self._failures = 0
        self._backoff = base_backoff_seconds
        self._retry_at: float | None = None

    @property
    def state(self) -> BreakerState:
        return self._state

    @property
    def failures(self) -> int:
        return self._failures

    @property
    def retry_at(self) -> float | None:
        return self._retry_at

    def allows(self, now: float | None = None) -> bool:
        if self._state is BreakerState.CLOSED:
            return True
        if self._state is BreakerState.OPEN:
            current = self._clock() if now is None else now
            if self._retry_at is not None and current >= self._retry_at:
                self._state = BreakerState.HALF_OPEN
                return True
        return False

    def record_success(self) -> None:
        self._state = BreakerState.CLOSED
        self._failures = 0
        self._backoff = self._base_backoff
        self._retry_at = None

    def record_failure(self, now: float | None = None) -> None:
        self._failures += 1
        if self._state is BreakerState.HALF_OPEN or self._failures >= self._failure_threshold:
            self._state = BreakerState.OPEN
            current = self._clock() if now is None else now
            self._retry_at = current + self._backoff
            self._backoff = min(self._backoff * 2, self._max_backoff)
