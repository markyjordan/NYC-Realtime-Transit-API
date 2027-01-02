import asyncio
import logging
from collections.abc import Awaitable, Callable

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from api.modules.ingestion.catalog import DecoderKind, FeedSpec

logger = logging.getLogger(__name__)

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
