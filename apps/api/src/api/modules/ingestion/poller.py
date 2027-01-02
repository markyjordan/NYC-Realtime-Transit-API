import asyncio
import logging
import math
import random
import re
import secrets
import time
from collections import deque
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

import httpx
from redis.asyncio import Redis

from api.core.config import Settings

logger = logging.getLogger(__name__)

DEFAULT_LEASE_TTL_SECONDS = 30.0
DEFAULT_LEASE_RETRY_SECONDS = 5.0
DEFAULT_FETCH_TIMEOUT_SECONDS = 5.0
JITTER_FRACTION = 0.1

DEFAULT_FAILURE_THRESHOLD = 3
DEFAULT_BASE_BACKOFF_SECONDS = 30.0
DEFAULT_MAX_BACKOFF_SECONDS = 300.0


_FEED_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_MTA_DATA_BASE = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds"
_BUS_TIME_BASE = "https://gtfsrt.prod.obanyc.com"

SUBWAY_CADENCE_SECONDS = 15.0
RAIL_CADENCE_SECONDS = 15.0
BUS_CADENCE_SECONDS = 30.0
ALERTS_CADENCE_SECONDS = 60.0
ELEVATOR_CADENCE_SECONDS = 60.0


class FeedGroup(StrEnum):
    SUBWAY = "subway"
    RAIL = "rail"
    BUS = "bus"
    ALERTS = "alerts"
    ELEVATORS = "elevators"


class DecoderKind(StrEnum):
    GTFS_RT = "gtfs-rt"
    ELEVATOR_JSON = "elevator-json"


class ApiKeyKind(StrEnum):
    NONE = "none"
    SUBWAY = "subway"
    BUS = "bus"


@dataclass(frozen=True, slots=True)
class FeedSpec:
    id: str
    group: FeedGroup
    url: str
    decoder: DecoderKind
    api_key: ApiKeyKind = ApiKeyKind.NONE
    cadence_seconds: float = SUBWAY_CADENCE_SECONDS

    def __post_init__(self) -> None:
        if not _FEED_ID_PATTERN.fullmatch(self.id):
            raise ValueError(f"invalid feed id: {self.id!r}")
        if not self.url.startswith("https://"):
            raise ValueError(f"feed {self.id!r} must use an https url")
        if not math.isfinite(self.cadence_seconds) or self.cadence_seconds <= 0:
            raise ValueError(f"feed {self.id!r} must have a positive cadence")


def _subway(feed_id: str, path: str, *, cadence: float = SUBWAY_CADENCE_SECONDS) -> FeedSpec:
    return FeedSpec(
        id=feed_id,
        group=FeedGroup.SUBWAY,
        url=f"{_MTA_DATA_BASE}/nyct%2F{path}",
        decoder=DecoderKind.GTFS_RT,
        api_key=ApiKeyKind.SUBWAY,
        cadence_seconds=cadence,
    )


def _rail(feed_id: str, path: str) -> FeedSpec:
    return FeedSpec(
        id=feed_id,
        group=FeedGroup.RAIL,
        url=f"{_MTA_DATA_BASE}/{path}",
        decoder=DecoderKind.GTFS_RT,
        api_key=ApiKeyKind.SUBWAY,
        cadence_seconds=RAIL_CADENCE_SECONDS,
    )


def _bus(feed_id: str, path: str) -> FeedSpec:
    return FeedSpec(
        id=feed_id,
        group=FeedGroup.BUS,
        url=f"{_BUS_TIME_BASE}/{path}",
        decoder=DecoderKind.GTFS_RT,
        api_key=ApiKeyKind.BUS,
        cadence_seconds=BUS_CADENCE_SECONDS,
    )


FEEDS: tuple[FeedSpec, ...] = (
    _subway("subway-gtfs", "gtfs"),
    _subway("subway-ace", "gtfs-ace"),
    _subway("subway-bdfm", "gtfs-bdfm"),
    _subway("subway-nqrw", "gtfs-nqrw"),
    _subway("subway-l", "gtfs-l"),
    _subway("subway-si", "gtfs-si"),
    _rail("lirr", "lirr%2Fgtfs-lirr"),
    _rail("metro-north", "mnr%2Fgtfs-mnr"),
    _bus("bus-trip-updates", "tripUpdates"),
    _bus("bus-vehicle-positions", "vehiclePositions"),
    _bus("bus-alerts", "alerts"),
    FeedSpec(
        id="service-alerts",
        group=FeedGroup.ALERTS,
        url=f"{_MTA_DATA_BASE}/camsys%2Falerts",
        decoder=DecoderKind.GTFS_RT,
        api_key=ApiKeyKind.SUBWAY,
        cadence_seconds=ALERTS_CADENCE_SECONDS,
    ),
    FeedSpec(
        id="elevator-outages",
        group=FeedGroup.ELEVATORS,
        url=f"{_MTA_DATA_BASE}/camsys%2Felevator",
        decoder=DecoderKind.ELEVATOR_JSON,
        api_key=ApiKeyKind.SUBWAY,
        cadence_seconds=ELEVATOR_CADENCE_SECONDS,
    ),
)


def feeds_by_id() -> dict[str, FeedSpec]:
    return {feed.id: feed for feed in FEEDS}


def require_feed(feed_id: str) -> FeedSpec:
    try:
        return feeds_by_id()[feed_id]
    except KeyError:
        raise KeyError(f"unknown feed id: {feed_id!r}") from None


def resolve_cadences(overrides: Mapping[str, float]) -> dict[str, float]:
    """Return each feed's effective poll cadence, applying validated overrides."""
    cadences = {feed.id: feed.cadence_seconds for feed in FEEDS}
    for feed_id, seconds in overrides.items():
        if feed_id not in cadences:
            raise KeyError(f"cadence override targets unknown feed id: {feed_id!r}")
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError(f"cadence for {feed_id!r} must be a positive number")
        cadences[feed_id] = float(seconds)
    return cadences


_RENEW_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('pexpire', KEYS[1], ARGV[2])
end
return 0
"""

_RELEASE_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


def lease_key(feed_id: str) -> str:
    return f"lock:feed:{feed_id}"


class FeedLease:
    """Token-fenced Redis lease granting one worker the right to fetch a feed."""

    def __init__(
        self,
        client: Redis,
        feed_id: str,
        owner: str,
        ttl_seconds: float = DEFAULT_LEASE_TTL_SECONDS,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("lease ttl must be positive")
        self._client = client
        self.feed_id = feed_id
        self.key = lease_key(feed_id)
        self._owner = owner
        self._ttl_ms = max(1, int(ttl_seconds * 1000))
        self._token: str | None = None
        self._lost = asyncio.Event()

    @property
    def token(self) -> str | None:
        return self._token

    @property
    def held(self) -> bool:
        return self._token is not None

    @property
    def lost(self) -> bool:
        return self._lost.is_set()

    async def wait_lost(self) -> None:
        await self._lost.wait()

    async def acquire(self) -> bool:
        token = f"{self._owner}:{secrets.token_hex(8)}"
        acquired = await self._client.set(self.key, token, nx=True, px=self._ttl_ms)
        if not acquired:
            return False
        self._token = token
        self._lost.clear()
        return True

    async def renew(self) -> bool:
        token = self._token
        if token is None:
            return False
        renewed = await self._client.eval(_RENEW_SCRIPT, 1, self.key, token, self._ttl_ms)
        if not renewed:
            self._mark_lost()
            return False
        return True

    async def release(self) -> bool:
        token = self._token
        if token is None:
            return False
        released = await self._client.eval(_RELEASE_SCRIPT, 1, self.key, token)
        self._token = None
        return bool(released)

    def _mark_lost(self) -> None:
        self._token = None
        self._lost.set()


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


class FetchError(Exception):
    """Raised when a feed cannot be fetched for a reason outside HTTP errors."""


@dataclass
class _FeedState:
    spec: FeedSpec
    cadence_seconds: float
    lease: FeedLease
    breaker: CircuitBreaker
    next_fetch_at: float = float("-inf")
    last_renewed_at: float = 0.0
    last_acquire_attempt_at: float = float("-inf")


class Poller:
    """Runs one non-overlapping polling loop per feed under a Redis leader lease."""

    def __init__(
        self,
        *,
        client: httpx.AsyncClient,
        redis: Redis,
        settings: Settings,
        feeds: Sequence[FeedSpec] = FEEDS,
        queue_maxsize: int = 64,
        lease_ttl_seconds: float = DEFAULT_LEASE_TTL_SECONDS,
        lease_retry_seconds: float = DEFAULT_LEASE_RETRY_SECONDS,
        fetch_timeout_seconds: float = DEFAULT_FETCH_TIMEOUT_SECONDS,
        breaker_failure_threshold: int = DEFAULT_FAILURE_THRESHOLD,
        breaker_base_backoff_seconds: float = DEFAULT_BASE_BACKOFF_SECONDS,
        breaker_max_backoff_seconds: float = DEFAULT_MAX_BACKOFF_SECONDS,
        clock: Callable[[], float] = time.time,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        cadences = resolve_cadences(settings.cadence_overrides)
        self._client = client
        self._settings = settings
        self._queue = FetchQueue(queue_maxsize)
        self._lease_ttl_seconds = lease_ttl_seconds
        self._lease_retry_seconds = lease_retry_seconds
        self._fetch_timeout_seconds = fetch_timeout_seconds
        self._clock = clock
        self._sleeper = sleeper
        self._jitter = jitter
        self._breaker_failure_threshold = breaker_failure_threshold
        self._breaker_base_backoff_seconds = breaker_base_backoff_seconds
        self._breaker_max_backoff_seconds = breaker_max_backoff_seconds
        self._tasks: list[asyncio.Task[None]] = []
        self._states = {
            spec.id: _FeedState(
                spec=spec,
                cadence_seconds=cadences[spec.id],
                lease=FeedLease(
                    redis, spec.id, settings.worker_id, ttl_seconds=lease_ttl_seconds
                ),
                breaker=CircuitBreaker(
                    failure_threshold=breaker_failure_threshold,
                    base_backoff_seconds=breaker_base_backoff_seconds,
                    max_backoff_seconds=breaker_max_backoff_seconds,
                    clock=clock,
                ),
            )
            for spec in feeds
        }

    @property
    def queue(self) -> FetchQueue:
        return self._queue

    def cadence(self, feed_id: str) -> float:
        return self._states[feed_id].cadence_seconds

    def start(self) -> None:
        if self._tasks:
            raise RuntimeError("poller is already running")
        self._tasks = [
            asyncio.create_task(self._run_feed(state), name=f"poller:{state.spec.id}")
            for state in self._states.values()
        ]

    async def stop(self) -> None:
        tasks, self._tasks = self._tasks, []
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await asyncio.gather(
            *(state.lease.release() for state in self._states.values()),
            return_exceptions=True,
        )

    async def _run_feed(self, state: _FeedState) -> None:
        heartbeat = self._lease_ttl_seconds / 3
        while True:
            now = self._clock()
            await self._maintain_lease(state, now)
            if (
                state.lease.held
                and now >= state.next_fetch_at
                and state.breaker.allows(now)
            ):
                await self._attempt_fetch(state)
            delay = self._next_delay(state, self._clock(), heartbeat)
            await self._sleeper(delay)

    async def _maintain_lease(self, state: _FeedState, now: float) -> None:
        lease = state.lease
        if lease.held:
            if now - state.last_renewed_at < self._lease_ttl_seconds / 3:
                return
            if await lease.renew():
                state.last_renewed_at = now
            else:
                logger.warning("lost lease for feed %s", state.spec.id)
            return
        if now - state.last_acquire_attempt_at < self._lease_retry_seconds:
            return
        state.last_acquire_attempt_at = now
        if await lease.acquire():
            state.last_renewed_at = now
            logger.info("acquired lease for feed %s", state.spec.id)

    async def _attempt_fetch(self, state: _FeedState) -> None:
        token = state.lease.token
        if token is None:
            return
        try:
            payload = await self._fetch(state.spec)
        except (FetchError, httpx.HTTPError) as error:
            logger.warning("fetch failed for feed %s: %s", state.spec.id, error)
            state.breaker.record_failure(self._clock())
            state.next_fetch_at = self._clock() + state.cadence_seconds
            return
        state.breaker.record_success()
        received_at = self._clock()
        result = FetchResult(
            feed=state.spec,
            payload=payload,
            lease_token=token,
            received_at=received_at,
        )
        dropped = self._queue.put_nowait(result)
        if dropped is not None:
            logger.warning("dropped queued snapshot for feed %s", dropped.feed.id)
        jitter = self._jitter() * state.cadence_seconds * JITTER_FRACTION
        state.next_fetch_at = received_at + state.cadence_seconds + jitter

    async def _fetch(self, spec: FeedSpec) -> bytes:
        headers: dict[str, str] = {}
        params: dict[str, str] = {}
        match spec.api_key:
            case ApiKeyKind.SUBWAY:
                key = self._settings.mta_subway_api_key
                if key is None:
                    raise FetchError("MTA_SUBWAY_API_KEY is not configured")
                headers["x-api-key"] = key.get_secret_value()
            case ApiKeyKind.BUS:
                key = self._settings.mta_bus_api_key
                if key is None:
                    raise FetchError("MTA_BUS_API_KEY is not configured")
                params["key"] = key.get_secret_value()
            case ApiKeyKind.NONE:
                pass
        response = await self._client.get(
            spec.url,
            headers=headers,
            params=params,
            timeout=self._fetch_timeout_seconds,
        )
        response.raise_for_status()
        if not response.content:
            raise FetchError("feed returned an empty payload")
        return response.content

    def _next_delay(self, state: _FeedState, now: float, heartbeat: float) -> float:
        if state.lease.held:
            fetch_delay = state.next_fetch_at - now
            if state.breaker.state is BreakerState.OPEN and state.breaker.retry_at is not None:
                fetch_delay = max(fetch_delay, state.breaker.retry_at - now)
            candidates = [heartbeat, fetch_delay]
        else:
            retry = self._lease_retry_seconds - (now - state.last_acquire_attempt_at)
            candidates = [heartbeat, retry]
        return max(0.01, min(candidates))
