import asyncio
import json
from pathlib import Path

import httpx
from redis.asyncio import Redis

from api.core.config import Settings
from api.modules.ingestion.gtfs_static import StaticScheduleStore
from api.modules.ingestion.parser import parse
from api.modules.ingestion.poller import FeedLease, lease_key, require_feed
from api.modules.ingestion.writer import (
    STREAM_KEY,
    meta_key,
    snapshot_etag,
    snapshot_key,
)
from api.worker import Worker

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "gtfs_rt"

FEED_FIXTURES = {
    "subway-gtfs": ("gtfs_subway.pb", "gtfs_subway.snapshot.json"),
    "bus-vehicle-positions": (
        "gtfs_bus_vehicles.pb",
        "gtfs_bus_vehicles.snapshot.json",
    ),
    "service-alerts": ("gtfs_alerts.pb", "gtfs_alerts.snapshot.json"),
    "elevator-outages": ("elevators.json", "elevators.snapshot.json"),
}


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def fake_mta_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.endswith("/gtfs"):
        return httpx.Response(200, content=fixture("gtfs_subway.pb"))
    if path.endswith("/vehiclePositions"):
        return httpx.Response(200, content=fixture("gtfs_bus_vehicles.pb"))
    if path.endswith("/alerts"):
        return httpx.Response(200, content=fixture("gtfs_alerts.pb"))
    if path.endswith("/elevator"):
        return httpx.Response(200, content=fixture("elevators.json"))
    return httpx.Response(404)


async def wait_for(predicate: object, *, timeout: float = 5.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if await predicate():  # type: ignore[operator,misc]
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not met before timeout")


async def test_worker_publishes_recorded_feeds_to_redis(redis_client: Redis) -> None:
    feeds = [require_feed(feed_id) for feed_id in FEED_FIXTURES]
    settings = Settings(
        _env_file=None,
        worker_id="integration-worker",
        mta_subway_api_key="subway-key",
        mta_bus_api_key="bus-key",
        cadence_overrides={feed.id: 60.0 for feed in feeds},
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(fake_mta_handler))
    static_store = StaticScheduleStore(client, sources=())
    worker = Worker(
        settings,
        client=client,
        redis=redis_client,
        feeds=feeds,
        static_store=static_store,
        static_refresh_seconds=3600.0,
    )

    async def all_snapshots_present() -> bool:
        keys = await redis_client.keys("snap:*")
        return len(keys) == len(feeds) and await redis_client.xlen(STREAM_KEY) == len(
            feeds
        )

    stop = asyncio.Event()
    task = asyncio.create_task(worker.run(stop))
    try:
        await wait_for(all_snapshots_present)
    finally:
        stop.set()
        await asyncio.wait_for(task, timeout=5.0)
        await client.aclose()

    for feed_id, (payload_name, snapshot_name) in FEED_FIXTURES.items():
        feed = require_feed(feed_id)
        expected = parse(feed, fixture(payload_name), static_store.index)
        assert await redis_client.get(snapshot_key(feed_id)) == expected.body
        assert expected.body == fixture(snapshot_name).decode().strip()
        meta = await redis_client.hgetall(meta_key(feed_id))
        assert meta["etag"] == snapshot_etag(expected.body)
        assert 0 < await redis_client.ttl(snapshot_key(feed_id)) <= 300

    events = [
        json.loads(fields["event"])
        for _, fields in await redis_client.xrange(STREAM_KEY)
    ]
    assert {event["feed"] for event in events} == set(FEED_FIXTURES)
    assert all(event["rawKey"] is None for event in events)


async def test_worker_shutdown_releases_redis_leases(redis_client: Redis) -> None:
    feed = require_feed("subway-gtfs")
    settings = Settings(
        _env_file=None,
        worker_id="integration-worker",
        mta_subway_api_key="subway-key",
        cadence_overrides={feed.id: 60.0},
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(fake_mta_handler))
    static_store = StaticScheduleStore(client, sources=())
    worker = Worker(
        settings,
        client=client,
        redis=redis_client,
        feeds=[feed],
        static_store=static_store,
        static_refresh_seconds=3600.0,
        lease_ttl_seconds=2.0,
        lease_retry_seconds=0.1,
    )

    async def lease_is_held() -> bool:
        return bool(await redis_client.get(lease_key(feed.id)))

    stop = asyncio.Event()
    task = asyncio.create_task(worker.run(stop))
    try:
        await wait_for(lease_is_held)
        assert 0 < await redis_client.pttl(lease_key(feed.id)) <= 2000
    finally:
        stop.set()
        await asyncio.wait_for(task, timeout=5.0)
        await client.aclose()

    assert await redis_client.get(lease_key(feed.id)) is None
    next_worker = FeedLease(redis_client, feed.id, "next-worker", ttl_seconds=1.0)
    assert await next_worker.acquire() is True
