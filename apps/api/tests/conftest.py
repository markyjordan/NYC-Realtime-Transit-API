from collections.abc import AsyncIterator

import pytest
from fakeredis.aioredis import FakeRedis


@pytest.fixture
async def fake_redis() -> AsyncIterator[FakeRedis]:
    client = FakeRedis(decode_responses=True)
    try:
        yield client
    finally:
        await client.aclose()
