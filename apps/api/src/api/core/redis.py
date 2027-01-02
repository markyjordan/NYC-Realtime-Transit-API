from redis.asyncio import Redis

from api.core.config import Settings


def create_redis(settings: Settings) -> Redis:
    """Build the shared async Redis client from runtime settings."""
    return Redis.from_url(settings.redis_url, decode_responses=True)
