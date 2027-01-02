import asyncio
import hashlib
import json

import pytest
from botocore.exceptions import ClientError
from redis.asyncio import Redis

from api.modules.ingestion.archive import RawArchive
from api.modules.ingestion.catalog import require_feed
from api.modules.ingestion.lease import lease_key
from api.modules.ingestion.parser import ParsedSnapshot
from api.modules.ingestion.poller import FetchQueue, FetchResult
from api.modules.ingestion.writer import STREAM_KEY, PublishItem, Writer

CLOCK = 5000.0


class FakeS3:
    def __init__(self, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.calls: list[dict[str, object]] = []
        self.objects: dict[str, tuple[bytes, str]] = {}

    def put_object(
        self, *, Bucket: str, Key: str, Body: bytes, ContentType: str
    ) -> None:
        self.calls.append({"bucket": Bucket, "key": Key, "content_type": ContentType})
        if self.fail_times > 0:
            self.fail_times -= 1
            raise ClientError(
                {"Error": {"Code": "InternalError", "Message": "boom"}}, "PutObject"
            )
        self.objects[Key] = (Body, ContentType)


def make_archive(
    client: FakeS3, *, delays: list[float] | None = None, **kwargs: object
) -> RawArchive:
    async def sleeper(delay: float) -> None:
        if delays is not None:
            delays.append(delay)

    options: dict[str, object] = {
        "bucket": "raw-test",
        "access_key_id": "key",
        "secret_access_key": "secret",
        "prefix": "raw/test",
        "client": client,
        "sleeper": sleeper,
    }
    options.update(kwargs)
    return RawArchive(**options)  # type: ignore[arg-type]


def test_archive_validates_configuration() -> None:
    with pytest.raises(ValueError, match="bucket"):
        make_archive(FakeS3(), bucket=" ")
    with pytest.raises(ValueError, match="prefix"):
        make_archive(FakeS3(), prefix="/")
    with pytest.raises(ValueError, match="max attempts"):
        make_archive(FakeS3(), max_attempts=0)
    with pytest.raises(ValueError, match="retry delay"):
        make_archive(FakeS3(), retry_delay_seconds=-1)


def test_key_for_is_deterministic_per_feed_timestamp_and_decoder() -> None:
    archive = make_archive(FakeS3())

    assert (
        archive.key_for(require_feed("subway-gtfs"), 1700000000, 99.0)
        == "raw/test/subway-gtfs/1700000000.pb"
    )
    assert (
        archive.key_for(require_feed("bus-alerts"), 1700000001, 99.0)
        == "raw/test/bus-alerts/1700000001.pb"
    )
    assert (
        archive.key_for(require_feed("elevator-outages"), 1700000002, 99.0)
        == "raw/test/elevator-outages/1700000002.json"
    )
    assert (
        archive.key_for(require_feed("elevator-outages"), None, 123.9)
        == "raw/test/elevator-outages/123.json"
    )


async def test_successful_upload_uses_content_type_from_extension() -> None:
    fake = FakeS3()
    archive = make_archive(fake)
    delays: list[float] = []

    assert await archive.put("raw/test/subway-gtfs/1.pb", b"protobuf") is True
    assert await archive.put("raw/test/elevator-outages/1.json", b"{}") is True

    assert delays == []
    assert fake.objects == {
        "raw/test/subway-gtfs/1.pb": (b"protobuf", "application/x-protobuf"),
        "raw/test/elevator-outages/1.json": (b"{}", "application/json"),
    }


async def test_retries_with_linearly_growing_delay_then_succeeds() -> None:
    fake = FakeS3(fail_times=2)
    delays: list[float] = []
    archive = make_archive(
        fake, delays=delays, max_attempts=3, retry_delay_seconds=0.5
    )

    assert await archive.put("key.pb", b"payload") is True

    assert len(fake.calls) == 3
    assert delays == [0.5, 1.0]
    assert fake.objects == {"key.pb": (b"payload", "application/x-protobuf")}


async def test_exhausted_retries_return_false_without_raising() -> None:
    fake = FakeS3(fail_times=10)
    delays: list[float] = []
    archive = make_archive(fake, delays=delays, max_attempts=3)

    assert await archive.put("key.pb", b"payload") is False

    assert len(fake.calls) == 3
    assert delays == [1.0, 2.0]
    assert fake.objects == {}


def make_snapshot(feed_id: str, feed_timestamp: int) -> ParsedSnapshot:
    body = json.dumps(
        {"schemaVersion": 1, "feed": feed_id, "feedTimestamp": feed_timestamp},
        sort_keys=True,
        separators=(",", ":"),
    )
    return ParsedSnapshot(
        feed=feed_id,
        feed_timestamp=feed_timestamp,
        etag="sha256:" + hashlib.sha256(body.encode()).hexdigest(),
        body=body,
    )


async def wait_for(predicate: object, *, timeout: float = 2.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if await predicate():  # type: ignore[operator,misc]
            return
        await asyncio.sleep(0.005)
    raise AssertionError("condition not met before timeout")


async def test_writer_archives_only_published_snapshots_after_publishing(
    redis_client: Redis,
) -> None:
    feed = require_feed("subway-gtfs")
    fake = FakeS3()
    archive = make_archive(fake)
    await redis_client.set(lease_key(feed.id), "tok")
    queue = FetchQueue()
    writer = Writer(redis_client, clock=lambda: CLOCK, archive=archive)
    payload = b"raw-protobuf"

    def prepare(result: FetchResult) -> PublishItem:
        return PublishItem(
            snapshot=make_snapshot(feed.id, 100),
            lease_token=result.lease_token,
            received_at=result.received_at,
            raw_key=archive.key_for(feed, 100, result.received_at),
            raw_payload=result.payload,
        )

    task = asyncio.create_task(writer.run(queue, prepare))
    try:
        queue.put_nowait(
            FetchResult(
                feed=feed, payload=payload, lease_token="tok", received_at=1.0
            )
        )

        async def one_event() -> bool:
            return await redis_client.xlen(STREAM_KEY) == 1

        await wait_for(one_event)
        await writer.flush_archives()
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    key = "raw/test/subway-gtfs/100.pb"
    assert fake.objects == {key: (payload, "application/x-protobuf")}
    _, fields = (await redis_client.xrange(STREAM_KEY))[0]
    assert json.loads(fields["event"])["rawKey"] == key
    assert await redis_client.get("snap:subway-gtfs") is not None


async def test_archive_failure_leaves_publish_and_event_intact(
    redis_client: Redis,
) -> None:
    feed = require_feed("subway-gtfs")
    fake = FakeS3(fail_times=10)
    archive = make_archive(fake)
    await redis_client.set(lease_key(feed.id), "tok")
    queue = FetchQueue()
    writer = Writer(redis_client, clock=lambda: CLOCK, archive=archive)

    def prepare(result: FetchResult) -> PublishItem:
        return PublishItem(
            snapshot=make_snapshot(feed.id, 100),
            lease_token=result.lease_token,
            received_at=result.received_at,
            raw_key="raw/test/subway-gtfs/100.pb",
            raw_payload=result.payload,
        )

    task = asyncio.create_task(writer.run(queue, prepare))
    try:
        queue.put_nowait(
            FetchResult(feed=feed, payload=b"raw", lease_token="tok", received_at=1.0)
        )

        async def one_event() -> bool:
            return await redis_client.xlen(STREAM_KEY) == 1

        await wait_for(one_event)
        await writer.flush_archives()
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert len(fake.calls) == 3
    assert fake.objects == {}
    assert await redis_client.get("snap:subway-gtfs") is not None
    assert await redis_client.xlen(STREAM_KEY) == 1


async def test_stale_snapshot_is_never_archived(redis_client: Redis) -> None:
    feed = require_feed("subway-gtfs")
    fake = FakeS3()
    archive = make_archive(fake)
    await redis_client.set(lease_key(feed.id), "tok")
    queue = FetchQueue()

    def prepare(result: FetchResult) -> PublishItem:
        timestamp = int(result.payload)
        return PublishItem(
            snapshot=make_snapshot(feed.id, timestamp),
            lease_token=result.lease_token,
            received_at=result.received_at,
            raw_key=archive.key_for(feed, timestamp, result.received_at),
            raw_payload=result.payload,
        )

    writer = Writer(redis_client, clock=lambda: CLOCK, archive=archive)
    task = asyncio.create_task(writer.run(queue, prepare))
    try:
        queue.put_nowait(
            FetchResult(feed=feed, payload=b"200", lease_token="tok", received_at=1.0)
        )

        async def one_event() -> bool:
            return await redis_client.xlen(STREAM_KEY) == 1

        await wait_for(one_event)

        queue.put_nowait(
            FetchResult(feed=feed, payload=b"100", lease_token="tok", received_at=1.0)
        )
        async def queue_empty() -> bool:
            return queue.empty

        await wait_for(queue_empty)
        await asyncio.sleep(0.02)
        await writer.flush_archives()
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert [call["key"] for call in fake.calls] == ["raw/test/subway-gtfs/200.pb"]
