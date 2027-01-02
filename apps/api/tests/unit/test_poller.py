import asyncio
from collections.abc import Awaitable, Callable

import httpx
import pytest
from redis.asyncio import Redis

from api.core.config import Settings
from api.modules.ingestion.catalog import FeedSpec, require_feed
from api.modules.ingestion.lease import lease_key
from api.modules.ingestion.poller import (
    BreakerState,
    CircuitBreaker,
    FetchQueue,
    FetchResult,
    Poller,
)


def result(feed_id: str, token: str = "token") -> FetchResult:
    return FetchResult(
        feed=require_feed(feed_id),
        payload=b"payload",
        lease_token=token,
        received_at=1000.0,
    )


def test_breaker_rejects_invalid_configuration() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        CircuitBreaker(failure_threshold=0)
    with pytest.raises(ValueError, match="base backoff"):
        CircuitBreaker(base_backoff_seconds=0)
    with pytest.raises(ValueError, match="max backoff"):
        CircuitBreaker(base_backoff_seconds=30, max_backoff_seconds=10)


def test_breaker_opens_after_the_threshold_and_half_opens_at_retry_time() -> None:
    breaker = CircuitBreaker(
        failure_threshold=3,
        base_backoff_seconds=30,
        max_backoff_seconds=300,
        clock=lambda: 100.0,
    )

    assert breaker.allows(0.0) is True
    breaker.record_failure(0.0)
    breaker.record_failure(1.0)
    assert breaker.state is BreakerState.CLOSED
    assert breaker.allows(2.0) is True

    breaker.record_failure(2.0)
    assert breaker.state is BreakerState.OPEN
    assert breaker.failures == 3
    assert breaker.retry_at == 32.0
    assert breaker.allows(31.9) is False

    assert breaker.allows(32.0) is True
    assert breaker.state is BreakerState.HALF_OPEN
    assert breaker.allows(32.0) is False


def test_failed_probe_doubles_backoff_up_to_the_cap() -> None:
    breaker = CircuitBreaker(
        failure_threshold=1,
        base_backoff_seconds=30,
        max_backoff_seconds=70,
        clock=lambda: 0.0,
    )
    breaker.record_failure(0.0)
    assert breaker.retry_at == 30.0

    assert breaker.allows(30.0) is True
    breaker.record_failure(30.0)
    assert breaker.state is BreakerState.OPEN
    assert breaker.retry_at == 90.0

    assert breaker.allows(90.0) is True
    breaker.record_failure(90.0)
    assert breaker.retry_at == 160.0

    assert breaker.allows(160.0) is True
    breaker.record_failure(160.0)
    assert breaker.retry_at == 230.0


def test_successful_probe_closes_and_resets_backoff() -> None:
    breaker = CircuitBreaker(
        failure_threshold=1,
        base_backoff_seconds=30,
        max_backoff_seconds=300,
        clock=lambda: 0.0,
    )
    breaker.record_failure(0.0)
    assert breaker.allows(30.0) is True

    breaker.record_success()

    assert breaker.state is BreakerState.CLOSED
    assert breaker.failures == 0
    assert breaker.retry_at is None
    breaker.record_failure(40.0)
    assert breaker.retry_at == 70.0


async def test_queue_rejects_non_positive_capacity() -> None:
    with pytest.raises(ValueError, match="at least 1"):
        FetchQueue(maxsize=0)


async def test_queue_get_waits_for_a_result() -> None:
    queue = FetchQueue()
    waiter = asyncio.create_task(queue.get())
    await asyncio.sleep(0)
    assert not waiter.done()

    queue.put_nowait(result("subway-gtfs"))

    assert (await waiter).feed.id == "subway-gtfs"
    assert queue.empty


def test_queue_replaces_pending_result_for_the_same_feed() -> None:
    queue = FetchQueue(maxsize=2)
    old_subway = result("subway-gtfs", "old")
    bus = result("bus-trip-updates")
    queue.put_nowait(old_subway)
    queue.put_nowait(bus)

    dropped = queue.put_nowait(result("subway-gtfs", "new"))

    assert dropped is old_subway
    assert len(queue) == 2
    assert [item.lease_token for item in queue.drain_nowait()] == ["token", "new"]


def test_queue_overflow_drops_the_oldest_item() -> None:
    queue = FetchQueue(maxsize=2)
    first = result("subway-gtfs")
    second = result("subway-bdfm")
    queue.put_nowait(first)
    queue.put_nowait(second)

    dropped = queue.put_nowait(result("bus-alerts"))

    assert dropped is first
    assert [item.feed.id for item in queue.drain_nowait()] == [
        "subway-bdfm",
        "bus-alerts",
    ]


def test_queue_returns_none_when_there_is_room() -> None:
    queue = FetchQueue(maxsize=2)

    assert queue.put_nowait(result("subway-gtfs")) is None


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.time = start

    def __call__(self) -> float:
        return self.time

    def advance(self, seconds: float) -> None:
        self.time += seconds


def fake_sleeper(clock: FakeClock) -> Callable[[float], Awaitable[None]]:
    async def sleep(delay: float) -> None:
        clock.advance(delay)
        await asyncio.sleep(0)

    return sleep


def make_poller(
    redis_client: Redis,
    clock: FakeClock,
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    feeds: list[FeedSpec] | None = None,
    overrides: dict[str, float] | None = None,
    worker_id: str = "worker-a",
    jitter: float = 0.0,
    lease_ttl: float = 30.0,
    **kwargs: object,
) -> Poller:
    settings = Settings(
        _env_file=None,
        worker_id=worker_id,
        mta_subway_api_key="subway-key",
        mta_bus_api_key="bus-key",
        cadence_overrides=overrides or {"subway-gtfs": 10, "bus-trip-updates": 20},
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return Poller(
        client=client,
        redis=redis_client,
        settings=settings,
        feeds=feeds or [require_feed("subway-gtfs")],
        lease_ttl_seconds=lease_ttl,
        clock=clock,
        sleeper=fake_sleeper(clock),
        jitter=lambda: jitter,
        **kwargs,  # type: ignore[arg-type]
    )


async def next_result(poller: Poller) -> FetchResult:
    return await asyncio.wait_for(poller.queue.get(), timeout=2.0)


async def test_poller_fetches_with_the_right_key_and_holds_a_lease(
    redis_client: Redis,
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"feed-bytes")

    clock = FakeClock()
    poller = make_poller(
        redis_client,
        clock,
        handler,
        feeds=[require_feed("subway-gtfs"), require_feed("bus-trip-updates")],
    )
    collected: list[FetchResult] = []
    poller.start()
    try:
        for _ in range(10):
            collected.append(await next_result(poller))
            if {item.feed.id for item in collected} == {
                "subway-gtfs",
                "bus-trip-updates",
            }:
                break
    finally:
        await poller.stop()

    by_id = {item.feed.id: item for item in collected}
    assert set(by_id) == {"subway-gtfs", "bus-trip-updates"}
    assert by_id["subway-gtfs"].payload == b"feed-bytes"
    subway = by_id["subway-gtfs"]
    bus = by_id["bus-trip-updates"]
    assert subway.lease_token != bus.lease_token

    subway_request = next(r for r in seen if "nyct" in r.url.path)
    bus_request = next(r for r in seen if r.url.host == "gtfsrt.prod.obanyc.com")
    assert subway_request.headers["x-api-key"] == "subway-key"
    assert "key" not in subway_request.url.params
    assert bus_request.url.params["key"] == "bus-key"
    assert "x-api-key" not in bus_request.headers
    assert subway_request.extensions["timeout"]["read"] == 5.0

    assert await redis_client.get(lease_key("subway-gtfs")) is None
    assert await redis_client.get(lease_key("bus-trip-updates")) is None


async def test_poller_respects_cadence_and_jitter_without_overlap(
    redis_client: Redis,
) -> None:
    request_times: list[float] = []
    clock = FakeClock(1000.0)

    def handler(request: httpx.Request) -> httpx.Response:
        request_times.append(clock())
        return httpx.Response(200, content=b"feed-bytes")

    poller = make_poller(
        redis_client,
        clock,
        handler,
        feeds=[require_feed("subway-gtfs")],
        overrides={"subway-gtfs": 10},
        jitter=0.5,
    )
    poller.start()
    try:
        for _ in range(3):
            await next_result(poller)
    finally:
        await poller.stop()

    assert request_times[:3] == [1000.0, 1010.5, 1021.0]
    assert poller.cadence("subway-gtfs") == 10.0


async def test_standby_waits_until_the_leader_stops_then_takes_over(
    redis_client: Redis,
) -> None:
    clock = FakeClock(1000.0)
    tokens: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"feed-bytes")

    leader = make_poller(
        redis_client,
        clock,
        handler,
        worker_id="leader",
        feeds=[require_feed("subway-gtfs")],
    )
    standby = make_poller(
        redis_client,
        clock,
        handler,
        worker_id="standby",
        feeds=[require_feed("subway-gtfs")],
    )
    leader.start()
    try:
        first = await next_result(leader)
        tokens.append(first.lease_token)
        assert await redis_client.get(lease_key("subway-gtfs")) == first.lease_token

        standby.start()
        for _ in range(5):
            await asyncio.sleep(0)
        assert standby.queue.empty

        await leader.stop()
        second = await next_result(standby)
        tokens.append(second.lease_token)
        assert second.lease_token != first.lease_token
        assert await redis_client.get(lease_key("subway-gtfs")) == second.lease_token
    finally:
        await standby.stop()
        await leader.stop()


async def test_open_breaker_backs_off_while_still_renewing_the_lease(
    redis_client: Redis,
) -> None:
    request_times: list[float] = []
    clock = FakeClock(1000.0)

    def handler(request: httpx.Request) -> httpx.Response:
        request_times.append(clock())
        if clock() < 1039:
            return httpx.Response(503)
        return httpx.Response(200, content=b"feed-bytes")

    poller = make_poller(
        redis_client,
        clock,
        handler,
        feeds=[require_feed("subway-gtfs")],
        overrides={"subway-gtfs": 10},
        lease_ttl=3.0,
        breaker_failure_threshold=2,
        breaker_base_backoff_seconds=30.0,
        breaker_max_backoff_seconds=300.0,
    )
    poller.start()
    try:
        first_ok = await next_result(poller)
        second_ok = await next_result(poller)
    finally:
        await poller.stop()

    assert first_ok.lease_token
    assert second_ok.lease_token
    assert request_times[:4] == [1000.0, 1010.0, 1040.0, 1050.0]
    assert await redis_client.get(lease_key("subway-gtfs")) is None


async def test_missing_api_key_fails_without_sending_a_request(
    redis_client: Redis,
) -> None:
    seen: list[httpx.Request] = []
    clock = FakeClock()

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"feed-bytes")

    settings = Settings(
        _env_file=None,
        worker_id="worker-a",
        cadence_overrides={"subway-gtfs": 10},
    )
    poller = Poller(
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        redis=redis_client,
        settings=settings,
        feeds=[require_feed("subway-gtfs")],
        clock=clock,
        sleeper=fake_sleeper(clock),
        jitter=lambda: 0.0,
    )
    poller.start()
    try:
        for _ in range(10):
            await asyncio.sleep(0)
    finally:
        await poller.stop()

    assert seen == []
    assert poller.queue.empty
