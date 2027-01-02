import os
from collections.abc import AsyncIterator

import pytest
from redis.asyncio import Redis
from redis.exceptions import RedisError

DEFAULT_REDIS_URL = "redis://localhost:6379/15"

_REDIS_HINT = "start the backing services with `docker compose up -d redis`"


@pytest.fixture
async def redis_client() -> AsyncIterator[Redis]:
    url = os.environ.get("TEST_REDIS_URL", DEFAULT_REDIS_URL)
    client = Redis.from_url(url, decode_responses=True)
    try:
        await client.ping()
    except RedisError as error:
        await client.aclose()
        pytest.skip(
            f"redis integration service unavailable at {url}: {error}; {_REDIS_HINT}"
        )
    await client.flushdb()
    try:
        yield client
    finally:
        await client.flushdb()
        await client.aclose()
