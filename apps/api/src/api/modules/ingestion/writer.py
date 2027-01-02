import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from redis.asyncio import Redis

from api.modules.ingestion.parser import FeedDecodeError, ParsedSnapshot
from api.modules.ingestion.poller import (
    DecoderKind,
    FeedSpec,
    FetchQueue,
    FetchResult,
    lease_key,
)

logger = logging.getLogger(__name__)

DEFAULT_SNAPSHOT_TTL_SECONDS = 300.0
DEFAULT_META_TTL_SECONDS = 86_400.0
STREAM_KEY = "stream:snapshots"
DEFAULT_STREAM_MAXLEN = 100_000
DEFAULT_MAX_BATCH_SIZE = 64
DEFAULT_MAX_BATCH_WAIT_SECONDS = 0.05

_PUBLISH_SCRIPT = """
local owner = redis.call('GET', KEYS[1])
if not owner or owner ~= ARGV[1] then
    return 'lost-lease'
end
local current = redis.call('HGET', KEYS[3], 'timestamp')
local incoming = tonumber(ARGV[2])
if current then
    local stored = tonumber(current)
    if incoming < stored then
        return 'stale'
    end
    if incoming == stored then
        if redis.call('EXISTS', KEYS[2]) == 1 then
            redis.call('EXPIRE', KEYS[2], ARGV[7])
            redis.call('EXPIRE', KEYS[3], ARGV[8])
            return 'refreshed'
        end
        redis.call('SET', KEYS[2], ARGV[3], 'EX', ARGV[7])
        redis.call('EXPIRE', KEYS[3], ARGV[8])
        return 'refreshed'
    end
end
redis.call('SET', KEYS[2], ARGV[3], 'EX', ARGV[7])
redis.call('HSET', KEYS[3], 'timestamp', ARGV[2], 'etag', ARGV[4],
    'ingestedAt', ARGV[5], 'receivedAt', ARGV[6])
redis.call('EXPIRE', KEYS[3], ARGV[8])
redis.call('XADD', KEYS[4], 'MAXLEN', '~', ARGV[9], '*', 'event', ARGV[10])
return 'published'
"""


class PublishOutcome(StrEnum):
    PUBLISHED = "published"
    REFRESHED = "refreshed"
    STALE = "stale"
    LOST_LEASE = "lost-lease"


@dataclass(frozen=True, slots=True)
class PublishItem:
    snapshot: ParsedSnapshot
    lease_token: str
    received_at: float
    raw_key: str | None = None
    raw_payload: bytes | None = None


def snapshot_key(feed_id: str) -> str:
    return f"snap:{feed_id}"


def meta_key(feed_id: str) -> str:
    return f"meta:{feed_id}"


def snapshot_etag(body: str) -> str:
    return "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()


DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_RETRY_DELAY_SECONDS = 1.0


class RawArchive:
    """Best-effort store for raw MTA payloads in an S3-compatible bucket."""

    def __init__(
        self,
        *,
        bucket: str,
        access_key_id: str,
        secret_access_key: str,
        prefix: str,
        endpoint_url: str | None = None,
        region: str = "auto",
        client: object | None = None,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        retry_delay_seconds: float = DEFAULT_RETRY_DELAY_SECONDS,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if not bucket.strip():
            raise ValueError("archive bucket must not be empty")
        if not prefix.strip("/"):
            raise ValueError("archive prefix must not be empty")
        if max_attempts < 1:
            raise ValueError("archive max attempts must be at least 1")
        if retry_delay_seconds < 0:
            raise ValueError("archive retry delay must not be negative")
        self._bucket = bucket
        self._prefix = prefix.strip("/")
        self._max_attempts = max_attempts
        self._retry_delay_seconds = retry_delay_seconds
        self._sleeper = sleeper
        self._client = client or boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name=region,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                retries={"max_attempts": 1},
            ),
        )

    def key_for(
        self, feed: FeedSpec, feed_timestamp: int | None, received_at: float
    ) -> str:
        stamp = feed_timestamp if feed_timestamp is not None else int(received_at)
        suffix = "json" if feed.decoder is DecoderKind.ELEVATOR_JSON else "pb"
        return f"{self._prefix}/{feed.id}/{stamp}.{suffix}"

    async def put(self, key: str, payload: bytes) -> bool:
        content_type = (
            "application/json" if key.endswith(".json") else "application/x-protobuf"
        )
        for attempt in range(1, self._max_attempts + 1):
            try:
                await asyncio.to_thread(
                    self._client.put_object,  # type: ignore[union-attr]
                    Bucket=self._bucket,
                    Key=key,
                    Body=payload,
                    ContentType=content_type,
                )
            except (BotoCoreError, ClientError) as error:
                logger.warning(
                    "raw archive attempt %d/%d failed for %s: %s",
                    attempt,
                    self._max_attempts,
                    key,
                    error,
                )
                if attempt == self._max_attempts:
                    break
                await self._sleeper(self._retry_delay_seconds * attempt)
                continue
            return True
        return False


class Writer:
    """Publishes parsed snapshots into Redis behind lease and freshness guards."""

    def __init__(
        self,
        redis: Redis,
        *,
        snapshot_ttl_seconds: float = DEFAULT_SNAPSHOT_TTL_SECONDS,
        meta_ttl_seconds: float = DEFAULT_META_TTL_SECONDS,
        stream_key: str = STREAM_KEY,
        stream_maxlen: int = DEFAULT_STREAM_MAXLEN,
        archive: RawArchive | None = None,
        max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
        max_batch_wait_seconds: float = DEFAULT_MAX_BATCH_WAIT_SECONDS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if snapshot_ttl_seconds <= 0:
            raise ValueError("snapshot ttl must be positive")
        if meta_ttl_seconds <= 0:
            raise ValueError("meta ttl must be positive")
        if stream_maxlen < 1:
            raise ValueError("stream maxlen must be at least 1")
        if max_batch_size < 1:
            raise ValueError("batch size must be at least 1")
        if max_batch_wait_seconds < 0:
            raise ValueError("batch wait must not be negative")
        self._redis = redis
        self._snapshot_ttl_seconds = snapshot_ttl_seconds
        self._meta_ttl_seconds = meta_ttl_seconds
        self._stream_key = stream_key
        self._stream_maxlen = stream_maxlen
        self._archive = archive
        self._archive_tasks: set[asyncio.Task[None]] = set()
        self._max_batch_size = max_batch_size
        self._max_batch_wait_seconds = max_batch_wait_seconds
        self._clock = clock

    async def run(
        self,
        queue: FetchQueue,
        prepare: Callable[[FetchResult], PublishItem],
        *,
        stop: asyncio.Event | None = None,
    ) -> None:
        """Drain fetch results, preparing each batch and publishing it together.

        Without a stop event this runs forever. Once the event is set and the
        queue is empty, every queued item has been published and run returns.
        """
        while True:
            batch: list[PublishItem] = []
            result = await self._next_result(queue, stop)
            if result is None:
                return
            prepared = self._prepare(prepare, result)
            if prepared is not None:
                batch.append(prepared)
            while len(batch) < self._max_batch_size:
                try:
                    result = await asyncio.wait_for(
                        queue.get(), timeout=self._max_batch_wait_seconds
                    )
                except TimeoutError:
                    break
                prepared = self._prepare(prepare, result)
                if prepared is not None:
                    batch.append(prepared)
            if batch:
                outcomes = await self.publish_batch(batch)
                self._schedule_archives(batch, outcomes)

    async def _next_result(
        self, queue: FetchQueue, stop: asyncio.Event | None
    ) -> FetchResult | None:
        if stop is None:
            return await queue.get()
        while True:
            if queue.empty and stop.is_set():
                return None
            try:
                return await asyncio.wait_for(queue.get(), timeout=0.05)
            except TimeoutError:
                continue

    async def flush_archives(self) -> None:
        if self._archive_tasks:
            await asyncio.gather(*list(self._archive_tasks), return_exceptions=True)

    def _schedule_archives(
        self, batch: list[PublishItem], outcomes: list[PublishOutcome]
    ) -> None:
        if self._archive is None:
            return
        for item, outcome in zip(batch, outcomes, strict=True):
            if outcome is not PublishOutcome.PUBLISHED:
                continue
            if item.raw_key is None or item.raw_payload is None:
                continue
            task = asyncio.create_task(
                self._archive.put(item.raw_key, item.raw_payload),
                name=f"archive:{item.snapshot.feed}",
            )
            self._archive_tasks.add(task)
            task.add_done_callback(self._archive_done)

    def _archive_done(self, task: asyncio.Task[bool]) -> None:
        self._archive_tasks.discard(task)
        if task.cancelled():
            return
        error = task.exception()
        if error is not None:
            logger.error("raw archive task failed: %s", error)

    @staticmethod
    def _prepare(
        prepare: Callable[[FetchResult], PublishItem], result: FetchResult
    ) -> PublishItem | None:
        try:
            return prepare(result)
        except FeedDecodeError as error:
            logger.warning("skipping undecodable feed %s: %s", result.feed.id, error)
            return None

    async def publish(self, item: PublishItem) -> PublishOutcome:
        outcomes = await self.publish_batch([item])
        return outcomes[0]

    async def publish_batch(self, items: list[PublishItem]) -> list[PublishOutcome]:
        if not items:
            return []
        ingested_at = self._clock()
        pipe = self._redis.pipeline(transaction=False)
        for item in items:
            pipe.eval(*self._publish_args(item, ingested_at))
        raw_results = await pipe.execute()
        return [PublishOutcome(result) for result in raw_results]

    def _publish_args(self, item: PublishItem, ingested_at: float) -> tuple[object, ...]:
        snapshot = item.snapshot
        effective_timestamp = (
            snapshot.feed_timestamp
            if snapshot.feed_timestamp is not None
            else item.received_at
        )
        etag = snapshot_etag(snapshot.body)
        return (
            _PUBLISH_SCRIPT,
            4,
            lease_key(snapshot.feed),
            snapshot_key(snapshot.feed),
            meta_key(snapshot.feed),
            self._stream_key,
            item.lease_token,
            str(effective_timestamp),
            snapshot.body,
            etag,
            str(ingested_at),
            str(item.received_at),
            int(self._snapshot_ttl_seconds),
            int(self._meta_ttl_seconds),
            int(self._stream_maxlen),
            self._event_json(item, ingested_at, etag),
        )

    @staticmethod
    def _event_json(item: PublishItem, ingested_at: float, etag: str) -> str:
        event = {
            "type": "snapshot",
            "feed": item.snapshot.feed,
            "feedTimestamp": item.snapshot.feed_timestamp,
            "receivedAt": item.received_at,
            "ingestedAt": ingested_at,
            "etag": etag,
            "rawKey": item.raw_key,
        }
        return json.dumps(event, sort_keys=True, separators=(",", ":"))
