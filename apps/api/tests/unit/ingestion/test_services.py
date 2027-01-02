from typing import Any

from redis.asyncio import Redis


async def test_redis_test_service_answers_ping(redis_client: Redis) -> None:
    assert await redis_client.ping() is True


def test_minio_test_bucket_accepts_objects(s3_client: Any, s3_bucket: str) -> None:
    key = "smoke/services-test.txt"
    s3_client.put_object(Bucket=s3_bucket, Key=key, Body=b"ok")
    try:
        response = s3_client.get_object(Bucket=s3_bucket, Key=key)
        assert response["Body"].read() == b"ok"
    finally:
        s3_client.delete_object(Bucket=s3_bucket, Key=key)
