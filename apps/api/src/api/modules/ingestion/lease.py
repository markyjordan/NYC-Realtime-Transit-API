import asyncio
import secrets

from redis.asyncio import Redis

DEFAULT_LEASE_TTL_SECONDS = 30.0

_RENEW_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('pexpire', KEYS[1], ARGV[2])
end
return 0
"""

_RELEASE_SCRIPT = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


def lease_key(feed_id: str) -> str:
    return f"lock:feed:{feed_id}"


class FeedLease:
    """Token-fenced Redis lease granting one worker the right to fetch a feed."""

    def __init__(
        self,
        client: Redis,
        feed_id: str,
        owner: str,
        ttl_seconds: float = DEFAULT_LEASE_TTL_SECONDS,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("lease ttl must be positive")
        self._client = client
        self.feed_id = feed_id
        self.key = lease_key(feed_id)
        self._owner = owner
        self._ttl_ms = max(1, int(ttl_seconds * 1000))
        self._token: str | None = None
        self._lost = asyncio.Event()

    @property
    def token(self) -> str | None:
        return self._token

    @property
    def held(self) -> bool:
        return self._token is not None

    @property
    def lost(self) -> bool:
        return self._lost.is_set()

    async def wait_lost(self) -> None:
        await self._lost.wait()

    async def acquire(self) -> bool:
        token = f"{self._owner}:{secrets.token_hex(8)}"
        acquired = await self._client.set(self.key, token, nx=True, px=self._ttl_ms)
        if not acquired:
            return False
        self._token = token
        self._lost.clear()
        return True

    async def renew(self) -> bool:
        token = self._token
        if token is None:
            return False
        renewed = await self._client.eval(_RENEW_SCRIPT, 1, self.key, token, self._ttl_ms)
        if not renewed:
            self._mark_lost()
            return False
        return True

    async def release(self) -> bool:
        token = self._token
        if token is None:
            return False
        released = await self._client.eval(_RELEASE_SCRIPT, 1, self.key, token)
        self._token = None
        return bool(released)

    def _mark_lost(self) -> None:
        self._token = None
        self._lost.set()
