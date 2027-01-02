import os
from collections.abc import AsyncIterator, Iterator
from typing import Any

import boto3
import pytest
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fakeredis.aioredis import FakeRedis
from redis.asyncio import Redis
from redis.exceptions import RedisError

DEFAULT_REDIS_URL = "redis://localhost:6379/15"
DEFAULT_S3_ENDPOINT = "http://localhost:9000"
DEFAULT_S3_BUCKET = "nyc-transit-test"

_REDIS_HINT = "start the backing services with `docker compose up -d redis`"


@pytest.fixture
async def fake_redis() -> AsyncIterator[FakeRedis]:
    client = FakeRedis(decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()


@pytest.fixture
async def redis_client() -> AsyncIterator[Redis]:
    url = os.environ.get("TEST_REDIS_URL", DEFAULT_REDIS_URL)
    client = Redis.from_url(url, decode_responses=True)
    try:
        await client.ping()
    except RedisError as error:
        await client.aclose()
        pytest.skip(f"redis test service unavailable at {url}: {error}; {_REDIS_HINT}")
    await client.flushdb()
    try:
        yield client
    finally:
        await client.flushdb()
        await client.aclose()


@pytest.fixture
def s3_client() -> Iterator[Any]:
    endpoint = os.environ.get("TEST_S3_ENDPOINT_URL", DEFAULT_S3_ENDPOINT)
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.environ.get("TEST_S3_ACCESS_KEY", "test"),
        aws_secret_access_key=os.environ.get("TEST_S3_SECRET_KEY", "testtest"),
        region_name="us-east-1",
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )
    try:
        client.list_buckets()
    except (BotoCoreError, ClientError) as error:
        client.close()
        pytest.skip(
            f"minio test service unavailable at {endpoint}: {error}; "
            "start it with `docker compose up -d minio minio-init`"
        )
    try:
        yield client
    finally:
        client.close()


@pytest.fixture
def s3_bucket(s3_client: Any) -> str:
    bucket = os.environ.get("TEST_S3_BUCKET", DEFAULT_S3_BUCKET)
    try:
        s3_client.head_bucket(Bucket=bucket)
    except ClientError:
        s3_client.create_bucket(Bucket=bucket)
    return bucket
