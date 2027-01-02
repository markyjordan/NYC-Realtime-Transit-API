import asyncio
import json
import logging
import signal
import sys
import time
from collections.abc import Awaitable, Callable, Sequence

import httpx
from redis.asyncio import Redis

from api.core.config import Settings
from api.modules.ingestion.archive import RawArchive
from api.modules.ingestion.catalog import FEEDS, FeedSpec
from api.modules.ingestion.parser import parse
from api.modules.ingestion.poller import (
    DEFAULT_FETCH_TIMEOUT_SECONDS,
    DEFAULT_LEASE_RETRY_SECONDS,
    DEFAULT_LEASE_TTL_SECONDS,
    FetchResult,
    Poller,
)
from api.modules.ingestion.static import StaticGtfsError, StaticScheduleStore
from api.modules.ingestion.writer import (
    DEFAULT_MAX_BATCH_SIZE,
    DEFAULT_MAX_BATCH_WAIT_SECONDS,
    DEFAULT_META_TTL_SECONDS,
    DEFAULT_SNAPSHOT_TTL_SECONDS,
    PublishItem,
    Writer,
)

logger = logging.getLogger(__name__)

DEFAULT_STATIC_REFRESH_SECONDS = 6 * 60 * 60
DEFAULT_QUEUE_MAXSIZE = 64


class JsonFormatter(logging.Formatter):
    """Render log records as one compact JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())


def build_archive(settings: Settings) -> RawArchive | None:
    if settings.archive_bucket is None:
        return None
    if settings.archive_access_key_id is None or settings.archive_secret_access_key is None:
        raise ValueError(
            "archive bucket requires archive access key id and secret access key"
        )
    return RawArchive(
        bucket=settings.archive_bucket,
        access_key_id=settings.archive_access_key_id,
        secret_access_key=settings.archive_secret_access_key.get_secret_value(),
        prefix=settings.archive_prefix,
        endpoint_url=settings.archive_endpoint_url,
        region=settings.archive_region,
    )


class Worker:
    """Wires polling, parsing, publishing, archiving and static refresh together."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient,
        redis: Redis,
        feeds: Sequence[FeedSpec] = FEEDS,
        archive: RawArchive | None = None,
        static_store: StaticScheduleStore | None = None,
        static_refresh_seconds: float = DEFAULT_STATIC_REFRESH_SECONDS,
        lease_ttl_seconds: float = DEFAULT_LEASE_TTL_SECONDS,
        lease_retry_seconds: float = DEFAULT_LEASE_RETRY_SECONDS,
        fetch_timeout_seconds: float = DEFAULT_FETCH_TIMEOUT_SECONDS,
        queue_maxsize: int = DEFAULT_QUEUE_MAXSIZE,
        snapshot_ttl_seconds: float = DEFAULT_SNAPSHOT_TTL_SECONDS,
        meta_ttl_seconds: float = DEFAULT_META_TTL_SECONDS,
        max_batch_size: int = DEFAULT_MAX_BATCH_SIZE,
        max_batch_wait_seconds: float = DEFAULT_MAX_BATCH_WAIT_SECONDS,
        clock: Callable[[], float] = time.time,
        sleeper: Callable[[float], Awaitable[object]] = asyncio.sleep,
    ) -> None:
        self._settings = settings
        self._sleeper = sleeper
        self._static_refresh_seconds = static_refresh_seconds
        self._static_store = static_store or StaticScheduleStore(client)
        archive = archive if archive is not None else build_archive(settings)
        self._archive = archive
        self._poller = Poller(
            client=client,
            redis=redis,
            settings=settings,
            feeds=feeds,
            queue_maxsize=queue_maxsize,
            lease_ttl_seconds=lease_ttl_seconds,
            lease_retry_seconds=lease_retry_seconds,
            fetch_timeout_seconds=fetch_timeout_seconds,
            clock=clock,
        )
        self._writer = Writer(
            redis,
            snapshot_ttl_seconds=snapshot_ttl_seconds,
            meta_ttl_seconds=meta_ttl_seconds,
            archive=archive,
            max_batch_size=max_batch_size,
            max_batch_wait_seconds=max_batch_wait_seconds,
            clock=clock,
        )
        self._writer_stop = asyncio.Event()
        self._writer_task: asyncio.Task[None] | None = None
        self._refresh_task: asyncio.Task[None] | None = None
        self._started = False

    @property
    def poller(self) -> Poller:
        return self._poller

    @property
    def writer(self) -> Writer:
        return self._writer

    @property
    def static_store(self) -> StaticScheduleStore:
        return self._static_store

    async def start(self) -> None:
        if self._started:
            raise RuntimeError("worker is already running")
        self._writer_stop.clear()
        self._started = True
        self._writer_task = asyncio.create_task(
            self._writer.run(
                self._poller.queue, self._prepare, stop=self._writer_stop
            ),
            name="writer",
        )
        self._refresh_task = asyncio.create_task(
            self._refresh_static(), name="static-refresh"
        )
        self._poller.start()

    async def stop(self) -> None:
        if not self._started:
            return
        self._started = False
        await self._poller.stop()
        self._writer_stop.set()
        if self._writer_task is not None:
            await asyncio.gather(self._writer_task, return_exceptions=True)
            self._writer_task = None
        await self._writer.flush_archives()
        if self._refresh_task is not None:
            self._refresh_task.cancel()
            await asyncio.gather(self._refresh_task, return_exceptions=True)
            self._refresh_task = None

    async def run(self, stop: asyncio.Event | None = None) -> None:
        await self.start()
        try:
            if stop is None:
                await asyncio.Event().wait()
            else:
                await stop.wait()
        finally:
            await self.stop()

    def _prepare(self, result: FetchResult) -> PublishItem:
        snapshot = parse(result.feed, result.payload, self._static_store.index)
        raw_key: str | None = None
        raw_payload: bytes | None = None
        if self._archive is not None:
            raw_key = self._archive.key_for(
                result.feed, snapshot.feed_timestamp, result.received_at
            )
            raw_payload = result.payload
        return PublishItem(
            snapshot=snapshot,
            lease_token=result.lease_token,
            received_at=result.received_at,
            raw_key=raw_key,
            raw_payload=raw_payload,
        )

    async def _refresh_static(self) -> None:
        while True:
            try:
                await self._static_store.refresh()
                logger.info("static gtfs index refreshed")
            except (httpx.HTTPError, StaticGtfsError, ValueError) as error:
                logger.warning("static gtfs refresh failed: %s", error)
            await self._sleeper(self._static_refresh_seconds)


async def run_worker(settings: Settings) -> None:
    configure_logging(settings.log_level)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    async with httpx.AsyncClient() as client:
        redis = Redis.from_url(settings.redis_url, decode_responses=True)
        try:
            worker = Worker(settings, client=client, redis=redis)
            await worker.run(stop)
        finally:
            await redis.aclose()


def main() -> None:
    asyncio.run(run_worker(Settings()))


if __name__ == "__main__":
    main()
