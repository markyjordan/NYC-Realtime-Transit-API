import asyncio

import pytest
from redis.asyncio import Redis

from api.modules.ingestion.poller import FeedLease, lease_key


def make_lease(
    client: Redis, *, owner: str = "worker-a", ttl: float = 1.0
) -> FeedLease:
    return FeedLease(client, "subway-gtfs", owner, ttl_seconds=ttl)


def test_lease_rejects_non_positive_ttl(redis_client: Redis) -> None:
    with pytest.raises(ValueError, match="ttl must be positive"):
        make_lease(redis_client, ttl=0)


async def test_only_one_lease_holder_wins(redis_client: Redis) -> None:
    first = make_lease(redis_client, owner="worker-a")
    second = make_lease(redis_client, owner="worker-b")

    assert await first.acquire() is True
    assert await second.acquire() is False
    assert first.held is True
    assert second.held is False
    assert second.token is None


async def test_release_lets_the_next_worker_acquire(redis_client: Redis) -> None:
    first = make_lease(redis_client, owner="worker-a")
    second = make_lease(redis_client, owner="worker-b")
    await first.acquire()

    assert await first.release() is True
    assert first.held is False
    assert first.lost is False
    assert await second.acquire() is True
    assert second.token != first.token


async def test_each_acquisition_mints_a_fresh_token(redis_client: Redis) -> None:
    lease = make_lease(redis_client)

    await lease.acquire()
    first_token = lease.token
    await lease.release()
    await lease.acquire()

    assert first_token is not None
    assert lease.token != first_token


async def test_renew_extends_the_lock_past_its_original_ttl(redis_client: Redis) -> None:
    lease = make_lease(redis_client, ttl=0.3)
    await lease.acquire()
    token = lease.token

    await asyncio.sleep(0.2)
    assert await lease.renew() is True
    await asyncio.sleep(0.2)

    assert lease.held is True
    assert await redis_client.get(lease_key("subway-gtfs")) == token


async def test_renew_after_expiry_marks_the_lease_lost(redis_client: Redis) -> None:
    lease = make_lease(redis_client, ttl=0.1)
    await lease.acquire()
    token = lease.token

    await asyncio.sleep(0.2)
    assert await lease.renew() is False

    assert token is not None
    assert lease.held is False
    assert lease.lost is True
    assert lease.token is None
    assert await redis_client.get(lease_key("subway-gtfs")) is None


async def test_lost_lease_wakes_waiters(redis_client: Redis) -> None:
    lease = make_lease(redis_client, ttl=0.1)
    await lease.acquire()
    waiter = asyncio.create_task(lease.wait_lost())
    await asyncio.sleep(0.2)

    assert await lease.renew() is False
    await asyncio.wait_for(waiter, timeout=1.0)
    assert lease.lost is True


async def test_a_stale_worker_cannot_renew_release_or_steal_back(redis_client: Redis) -> None:
    stale = make_lease(redis_client, owner="worker-a", ttl=0.1)
    await stale.acquire()
    await asyncio.sleep(0.2)

    current = make_lease(redis_client, owner="worker-b", ttl=1.0)
    assert await current.acquire() is True

    assert await stale.renew() is False
    assert stale.lost is True
    assert await stale.release() is False
    assert await redis_client.get(lease_key("subway-gtfs")) == current.token
    assert await current.renew() is True


async def test_release_does_not_delete_another_holders_lock(redis_client: Redis) -> None:
    lease = make_lease(redis_client, owner="worker-a", ttl=0.1)
    await lease.acquire()
    await asyncio.sleep(0.2)
    current = make_lease(redis_client, owner="worker-b")
    await current.acquire()

    assert await lease.release() is False

    assert await redis_client.get(lease_key("subway-gtfs")) == current.token


async def test_acquire_after_loss_can_reclaim_and_clears_lost(redis_client: Redis) -> None:
    lease = make_lease(redis_client, ttl=0.1)
    await lease.acquire()
    await asyncio.sleep(0.2)
    assert await lease.renew() is False
    assert lease.lost is True

    assert await lease.acquire() is True
    assert lease.held is True
    assert lease.lost is False
