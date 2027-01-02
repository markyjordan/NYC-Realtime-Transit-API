import asyncio
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from api.modules.ingestion.catalog import FeedSpec

DEFAULT_FAILURE_THRESHOLD = 3
DEFAULT_BASE_BACKOFF_SECONDS = 30.0
DEFAULT_MAX_BACKOFF_SECONDS = 300.0


@dataclass(frozen=True, slots=True)
class FetchResult:
    feed: FeedSpec
    payload: bytes
    lease_token: str
    received_at: float


class FetchQueue:
    """Bounded hand-off from pollers to the writer, newest result per feed wins."""

    def __init__(self, maxsize: int = 64) -> None:
        if maxsize < 1:
            raise ValueError("fetch queue maxsize must be at least 1")
        self._maxsize = maxsize
        self._items: deque[FetchResult] = deque()
        self._ready = asyncio.Event()

    def __len__(self) -> int:
        return len(self._items)

    @property
    def empty(self) -> bool:
        return not self._items

    def put_nowait(self, result: FetchResult) -> FetchResult | None:
        """Enqueue a result, returning the item dropped to make room, if any."""
        dropped: FetchResult | None = None
        for index, item in enumerate(self._items):
            if item.feed.id == result.feed.id:
                dropped = self._items[index]
                del self._items[index]
                break
        if dropped is None and len(self._items) >= self._maxsize:
            dropped = self._items.popleft()
        self._items.append(result)
        self._ready.set()
        return dropped

    async def get(self) -> FetchResult:
        while not self._items:
            self._ready.clear()
            await self._ready.wait()
        item = self._items.popleft()
        if not self._items:
            self._ready.clear()
        return item

    def drain_nowait(self) -> list[FetchResult]:
        items = list(self._items)
        self._items.clear()
        self._ready.clear()
        return items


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
