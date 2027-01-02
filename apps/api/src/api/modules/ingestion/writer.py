import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from redis.asyncio import Redis

from api.modules.ingestion.lease import lease_key
from api.modules.ingestion.parser import ParsedSnapshot

DEFAULT_SNAPSHOT_TTL_SECONDS = 300.0
DEFAULT_META_TTL_SECONDS = 86_400.0
STREAM_KEY = "stream:snapshots"
DEFAULT_STREAM_MAXLEN = 100_000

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


def snapshot_key(feed_id: str) -> str:
    return f"snap:{feed_id}"


def meta_key(feed_id: str) -> str:
    return f"meta:{feed_id}"


class Writer:
    """Publishes parsed snapshots into Redis behind lease and freshness guards."""

    def __init__(
        self,
        redis: Redis,
        *,
        snapshot_ttl_seconds: float = DEFAULT_SNAPSHOT_TTL_SECONDS,
        meta_ttl_seconds: float = DEFAULT_META_TTL_SECONDS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if snapshot_ttl_seconds <= 0:
            raise ValueError("snapshot ttl must be positive")
        if meta_ttl_seconds <= 0:
            raise ValueError("meta ttl must be positive")
        self._redis = redis
        self._snapshot_ttl_seconds = snapshot_ttl_seconds
        self._meta_ttl_seconds = meta_ttl_seconds
        self._clock = clock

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
        return (
            _PUBLISH_SCRIPT,
            3,
            lease_key(snapshot.feed),
            snapshot_key(snapshot.feed),
            meta_key(snapshot.feed),
            item.lease_token,
            str(effective_timestamp),
            snapshot.body,
            snapshot.etag,
            str(ingested_at),
            str(item.received_at),
            int(self._snapshot_ttl_seconds),
            int(self._meta_ttl_seconds),
        )
