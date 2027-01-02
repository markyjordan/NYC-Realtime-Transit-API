import asyncio
import hashlib
import json
from collections.abc import Callable

import pytest
from redis.asyncio import Redis

from api.modules.ingestion.parser import FeedDecodeError, ParsedSnapshot
from api.modules.ingestion.poller import (
    FetchQueue,
    FetchResult,
    lease_key,
    require_feed,
)
from api.modules.ingestion.writer import (
    STREAM_KEY,
    PublishItem,
    PublishOutcome,
    Writer,
    meta_key,
    snapshot_etag,
    snapshot_key,
)

CLOCK = 5000.0


def make_snapshot(
    feed_id: str = "subway-gtfs",
    feed_timestamp: int | None = 100,
    *,
    label: str = "one",
) -> ParsedSnapshot:
    body = json.dumps(
        {
            "schemaVersion": 1,
            "feed": feed_id,
            "feedTimestamp": feed_timestamp,
            "data": {"label": label},
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return ParsedSnapshot(feed=feed_id, feed_timestamp=feed_timestamp, body=body)


async def grant_lease(redis_client: Redis, feed_id: str, token: str = "tok") -> None:
    await redis_client.set(lease_key(feed_id), token)


def item(
    snapshot: ParsedSnapshot,
    *,
    token: str = "tok",
    received_at: float = 4999.0,
) -> PublishItem:
    return PublishItem(snapshot=snapshot, lease_token=token, received_at=received_at)


def make_writer(redis_client: Redis, **kwargs: object) -> Writer:
    return Writer(redis_client, clock=lambda: CLOCK, **kwargs)  # type: ignore[arg-type]


async def stream_events(redis_client: Redis) -> list[dict[str, object]]:
    entries = await redis_client.xrange(STREAM_KEY)
    return [json.loads(fields["event"]) for _, fields in entries]


def test_snapshot_etag_hashes_utf8_body() -> None:
    body = '{"feed":"subway-gtfs","data":{"name":"Café"}}'

    assert snapshot_etag(body) == "sha256:" + hashlib.sha256(
        body.encode("utf-8")
    ).hexdigest()


def test_writer_validates_its_bounds() -> None:
    with pytest.raises(ValueError, match="snapshot ttl"):
        Writer(object(), snapshot_ttl_seconds=0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="meta ttl"):
        Writer(object(), meta_ttl_seconds=-1)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="stream maxlen"):
        Writer(object(), stream_maxlen=0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="batch size"):
        Writer(object(), max_batch_size=0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="batch wait"):
        Writer(object(), max_batch_wait_seconds=-0.1)  # type: ignore[arg-type]


async def test_publish_writes_snapshot_meta_and_one_stream_event(
    redis_client: Redis,
) -> None:
    await grant_lease(redis_client, "subway-gtfs")
    snapshot = make_snapshot()
    etag = snapshot_etag(snapshot.body)

    outcome = await make_writer(redis_client).publish(item(snapshot))

    assert outcome is PublishOutcome.PUBLISHED
    assert await redis_client.get(snapshot_key("subway-gtfs")) == snapshot.body
    assert await redis_client.hgetall(meta_key("subway-gtfs")) == {
        "timestamp": "100",
        "etag": etag,
        "ingestedAt": "5000.0",
        "receivedAt": "4999.0",
    }
    snapshot_ttl = await redis_client.ttl(snapshot_key("subway-gtfs"))
    meta_ttl = await redis_client.ttl(meta_key("subway-gtfs"))
    assert 0 < snapshot_ttl <= 300
    assert snapshot_ttl < meta_ttl <= 86_400
    assert await stream_events(redis_client) == [
        {
            "type": "snapshot",
            "feed": "subway-gtfs",
            "feedTimestamp": 100,
            "receivedAt": 4999.0,
            "ingestedAt": 5000.0,
            "etag": etag,
            "rawKey": None,
        }
    ]


async def test_newer_timestamp_publishes_and_older_is_stale(
    redis_client: Redis,
) -> None:
    await grant_lease(redis_client, "subway-gtfs")
    writer = make_writer(redis_client)
    newer = make_snapshot(feed_timestamp=200, label="newer")
    older = make_snapshot(feed_timestamp=150, label="older")

    assert await writer.publish(item(newer)) is PublishOutcome.PUBLISHED
    assert await writer.publish(item(older)) is PublishOutcome.STALE

    assert await redis_client.get(snapshot_key("subway-gtfs")) == newer.body
    assert (await redis_client.hgetall(meta_key("subway-gtfs")))["timestamp"] == "200"
    assert len(await stream_events(redis_client)) == 1


async def test_equal_timestamp_refreshes_ttls_without_rewriting_or_events(
    redis_client: Redis,
) -> None:
    await grant_lease(redis_client, "subway-gtfs")
    writer = make_writer(redis_client)
    first = make_snapshot(feed_timestamp=200, label="first")
    duplicate = make_snapshot(feed_timestamp=200, label="duplicate")
    await writer.publish(item(first))
    await redis_client.expire(snapshot_key("subway-gtfs"), 3)

    outcome = await writer.publish(item(duplicate))

    assert outcome is PublishOutcome.REFRESHED
    assert await redis_client.get(snapshot_key("subway-gtfs")) == first.body
    assert await redis_client.ttl(snapshot_key("subway-gtfs")) > 3
    assert len(await stream_events(redis_client)) == 1


async def test_equal_timestamp_restores_an_expired_snapshot_without_an_event(
    redis_client: Redis,
) -> None:
    await grant_lease(redis_client, "subway-gtfs")
    writer = make_writer(redis_client)
    snapshot = make_snapshot(feed_timestamp=200)
    await writer.publish(item(snapshot))
    await redis_client.delete(snapshot_key("subway-gtfs"))

    outcome = await writer.publish(item(snapshot))

    assert outcome is PublishOutcome.REFRESHED
    assert await redis_client.get(snapshot_key("subway-gtfs")) == snapshot.body
    assert len(await stream_events(redis_client)) == 1


async def test_missing_or_foreign_lease_writes_nothing(redis_client: Redis) -> None:
    await grant_lease(redis_client, "subway-gtfs", token="someone-else")
    writer = make_writer(redis_client)
    snapshot = make_snapshot()

    assert await writer.publish(item(snapshot)) is PublishOutcome.LOST_LEASE

    await redis_client.delete(lease_key("subway-gtfs"))
    assert await writer.publish(item(snapshot)) is PublishOutcome.LOST_LEASE

    assert await redis_client.get(snapshot_key("subway-gtfs")) is None
    assert await redis_client.exists(meta_key("subway-gtfs")) == 0
    assert await stream_events(redis_client) == []


async def test_untimestamped_feed_uses_received_time_as_watermark(
    redis_client: Redis,
) -> None:
    await grant_lease(redis_client, "elevator-outages")
    writer = make_writer(redis_client)
    first = make_snapshot("elevator-outages", None, label="first")
    later = make_snapshot("elevator-outages", None, label="later")

    assert (
        await writer.publish(item(first, received_at=100.0))
        is PublishOutcome.PUBLISHED
    )
    assert (
        await writer.publish(item(later, received_at=99.0)) is PublishOutcome.STALE
    )
    assert (
        await writer.publish(item(later, received_at=101.0))
        is PublishOutcome.PUBLISHED
    )

    assert (await redis_client.hgetall(meta_key("elevator-outages")))["timestamp"] == "101.0"
    events = await stream_events(redis_client)
    assert [event["feedTimestamp"] for event in events] == [None, None]


class CountingRedis:
    def __init__(self, client: Redis) -> None:
        self.client = client
        self.pipelines = 0
        self.executions = 0

    def pipeline(self, transaction: bool = True) -> object:
        self.pipelines += 1
        pipe = self.client.pipeline(transaction=transaction)
        original = pipe.execute

        async def execute(*args: object, **kwargs: object) -> object:
            self.executions += 1
            return await original(*args, **kwargs)

        pipe.execute = execute  # type: ignore[method-assign]
        return pipe

    def __getattr__(self, name: str) -> object:
        return getattr(self.client, name)


async def test_batch_sends_every_publish_in_one_pipeline(
    redis_client: Redis,
) -> None:
    await grant_lease(redis_client, "subway-gtfs", token="sub-token")
    await grant_lease(redis_client, "bus-trip-updates", token="bus-token")
    proxy = CountingRedis(redis_client)
    writer = make_writer(proxy)  # type: ignore[arg-type]

    outcomes = await writer.publish_batch(
        [
            item(make_snapshot("subway-gtfs", 100), token="sub-token"),
            item(make_snapshot("bus-trip-updates", 100), token="bus-token"),
            item(make_snapshot("subway-gtfs", 90), token="sub-token"),
            item(make_snapshot("bus-trip-updates", 100, label="wrong"), token="stale"),
        ]
    )

    assert outcomes == [
        PublishOutcome.PUBLISHED,
        PublishOutcome.PUBLISHED,
        PublishOutcome.STALE,
        PublishOutcome.LOST_LEASE,
    ]
    assert proxy.pipelines == 1
    assert proxy.executions == 1
    assert len(await stream_events(redis_client)) == 2


async def test_empty_batch_does_not_touch_redis(redis_client: Redis) -> None:
    proxy = CountingRedis(redis_client)

    assert await make_writer(proxy).publish_batch([]) == []  # type: ignore[arg-type]
    assert proxy.pipelines == 0


async def wait_for(predicate: Callable[[], object], *, timeout: float = 2.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        if await predicate():  # type: ignore[misc]
            return
        await asyncio.sleep(0.005)
    raise AssertionError("condition not met before timeout")


async def test_run_with_stop_already_set_drains_every_queued_item_first(
    redis_client: Redis,
) -> None:
    feeds = [
        require_feed(feed_id)
        for feed_id in ("subway-gtfs", "subway-ace", "subway-bdfm")
    ]
    for feed in feeds:
        await grant_lease(redis_client, feed.id)
    queue = FetchQueue()
    writer = make_writer(redis_client, max_batch_size=2, max_batch_wait_seconds=0.01)

    for timestamp, feed in enumerate(feeds, start=1):
        queue.put_nowait(
            FetchResult(
                feed=feed,
                payload=b"x",
                lease_token="tok",
                received_at=float(timestamp),
            )
        )

    def prepare(result: FetchResult) -> PublishItem:
        return item(
            make_snapshot(
                result.feed.id,
                feed_timestamp=int(result.received_at),
                label="x",
            ),
            received_at=result.received_at,
        )

    stop = asyncio.Event()
    stop.set()
    await asyncio.wait_for(writer.run(queue, prepare, stop=stop), timeout=2.0)

    assert queue.empty
    events = await stream_events(redis_client)
    assert [event["feed"] for event in events] == [feed.id for feed in feeds]
    assert [event["feedTimestamp"] for event in events] == [1, 2, 3]


async def test_run_drains_queue_publishes_batches_and_skips_bad_payloads(
    redis_client: Redis,
) -> None:
    feeds = [
        require_feed(feed_id)
        for feed_id in ("subway-gtfs", "subway-ace", "subway-bdfm", "service-alerts")
    ]
    for feed in feeds:
        await grant_lease(redis_client, feed.id)
    queue = FetchQueue(maxsize=10)
    writer = make_writer(
        redis_client, max_batch_size=3, max_batch_wait_seconds=0.01
    )

    for feed, payload in zip(feeds, (b"1", b"2", b"bad", b"3"), strict=True):
        queue.put_nowait(
            FetchResult(
                feed=feed, payload=payload, lease_token="tok", received_at=1.0
            )
        )

    def prepare(result: FetchResult) -> PublishItem:
        if result.payload == b"bad":
            raise FeedDecodeError("broken payload")
        timestamp = int(result.payload)
        snapshot = make_snapshot(
            result.feed.id, feed_timestamp=timestamp, label=result.payload.decode()
        )
        return PublishItem(
            snapshot=snapshot,
            lease_token=result.lease_token,
            received_at=result.received_at,
        )

    task = asyncio.create_task(writer.run(queue, prepare))
    try:
        async def three_events() -> bool:
            return len(await stream_events(redis_client)) == 3

        await wait_for(three_events)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    assert (await redis_client.hgetall(meta_key("service-alerts")))["timestamp"] == "3"
    events = await stream_events(redis_client)
    assert [event["feedTimestamp"] for event in events] == [1, 2, 3]
    assert [event["feed"] for event in events] == [
        "subway-gtfs",
        "subway-ace",
        "service-alerts",
    ]
