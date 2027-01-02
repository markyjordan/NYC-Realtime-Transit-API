import asyncio
import json
import logging
from pathlib import Path

import httpx
import pytest
from redis.asyncio import Redis

from api.core.config import Settings
from api.core.logging import JsonFormatter, configure_logging
from api.modules.ingestion.archive import RawArchive
from api.modules.ingestion.catalog import require_feed
from api.modules.ingestion.lease import lease_key
from api.modules.ingestion.parser import parse
from api.modules.ingestion.static import StaticScheduleStore
from api.modules.ingestion.writer import STREAM_KEY, meta_key, snapshot_key
from api.worker import Worker, build_archive

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

FEED_FIXTURES = {
    "subway-gtfs": ("gtfs_subway.pb", "gtfs_subway.snapshot.json"),
    "bus-vehicle-positions": ("gtfs_bus_vehicles.pb", "gtfs_bus_vehicles.snapshot.json"),
    "service-alerts": ("gtfs_alerts.pb", "gtfs_alerts.snapshot.json"),
    "elevator-outages": ("elevators.json", "elevators.snapshot.json"),
}


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_build_archive_is_optional_and_requires_credentials() -> None:
    assert build_archive(Settings(_env_file=None)) is None

    with pytest.raises(ValueError, match="access key"):
        build_archive(
            Settings(_env_file=None, archive_bucket="raw-bucket")
        )
    with pytest.raises(ValueError, match="access key"):
        build_archive(
            Settings(
                _env_file=None,
                archive_bucket="raw-bucket",
                archive_access_key_id="access",
            )
        )

    archive = build_archive(
        Settings(
            _env_file=None,
            archive_bucket="raw-bucket",
            archive_endpoint_url="https://r2.example.com",
            archive_access_key_id="access",
            archive_secret_access_key="secret",
            archive_region="auto",
            archive_prefix="/raw/prod/",
        )
    )

    assert isinstance(archive, RawArchive)
    assert archive.key_for(require_feed("subway-gtfs"), 100, 1.0) == "raw/prod/subway-gtfs/100.pb"


def test_json_formatter_emits_sorted_compact_json() -> None:
    record = logging.LogRecord(
        name="api.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    record.created = 1_700_000_000.0

    rendered = JsonFormatter().format(record)
    payload = json.loads(rendered)

    assert payload["message"] == "hello world"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "api.test"
    assert "time" in payload
    assert "\n" not in rendered


def test_configure_logging_replaces_handlers_and_sets_level() -> None:
    root = logging.getLogger()
    original_handlers = list(root.handlers)
    original_level = root.level
    try:
        configure_logging("debug")
        assert root.level == logging.DEBUG
        assert len(root.handlers) == 1
        assert isinstance(root.handlers[0].formatter, JsonFormatter)
    finally:
        root.handlers = original_handlers
        root.setLevel(original_level)


def fake_mta_handler(requests: list[httpx.Request]) -> httpx.Response | None:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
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

    return handler


async def wait_for(predicate: object, *, timeout: float = 3.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if await predicate():  # type: ignore[operator,misc]
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not met before timeout")


async def test_worker_end_to_end_publishes_decodes_and_releases_leases(
    redis_client: Redis,
) -> None:
    feeds = [require_feed(feed_id) for feed_id in FEED_FIXTURES]
    requests: list[httpx.Request] = []
    overrides = {feed.id: 60.0 for feed in feeds}
    settings = Settings(
        _env_file=None,
        worker_id="e2e-worker",
        mta_subway_api_key="subway-key",
        mta_bus_api_key="bus-key",
        cadence_overrides=overrides,
    )
    client = httpx.AsyncClient(transport=httpx.MockTransport(fake_mta_handler(requests)))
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
        return len(keys) == len(feeds) and await redis_client.xlen(STREAM_KEY) == len(feeds)

    stop = asyncio.Event()
    task = asyncio.create_task(worker.run(stop))
    try:
        await wait_for(all_snapshots_present)
    finally:
        stop.set()
        await asyncio.wait_for(task, timeout=3.0)
        await client.aclose()

    assert static_store.index is not None
    for feed_id, (payload_name, snapshot_name) in FEED_FIXTURES.items():
        feed = require_feed(feed_id)
        expected = parse(feed, fixture(payload_name), static_store.index)
        assert await redis_client.get(snapshot_key(feed_id)) == expected.body
        assert expected.body == fixture(snapshot_name).decode().strip()
        meta = await redis_client.hgetall(meta_key(feed_id))
        assert meta["etag"] == expected.etag
        assert 0 < await redis_client.ttl(snapshot_key(feed_id)) <= 300
        assert await redis_client.get(lease_key(feed_id)) is None

    events = [
        json.loads(fields["event"])
        for _, fields in await redis_client.xrange(STREAM_KEY)
    ]
    assert {event["feed"] for event in events} == set(FEED_FIXTURES)
    assert all(event["rawKey"] is None for event in events)

    by_feed = {feed.id: feed for feed in feeds}
    subway_request = next(r for r in requests if r.url.path.endswith("/gtfs"))
    bus_request = next(r for r in requests if r.url.path.endswith("/vehiclePositions"))
    assert subway_request.headers["x-api-key"] == "subway-key"
    assert bus_request.url.params["key"] == "bus-key"
    assert len(requests) == len(FEED_FIXTURES)
    assert set(by_feed) == set(FEED_FIXTURES)

