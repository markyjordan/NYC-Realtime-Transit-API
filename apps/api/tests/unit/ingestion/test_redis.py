from api.core.config import Settings
from api.core.redis import create_redis


async def test_create_redis_uses_settings_url_and_decodes_responses() -> None:
    settings = Settings(
        _env_file=None, redis_url="redis://redis.internal:6380/4"
    )

    client = create_redis(settings)
    try:
        assert client.connection_pool.connection_kwargs["host"] == "redis.internal"
        assert client.connection_pool.connection_kwargs["port"] == 6380
        assert client.connection_pool.connection_kwargs["db"] == 4
        assert client.connection_pool.connection_kwargs["decode_responses"] is True
    finally:
        await client.aclose()
