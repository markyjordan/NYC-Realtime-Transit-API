import math
import os
import socket

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_worker_id() -> str:
    return f"{socket.gethostname()}-{os.getpid()}"


class Settings(BaseSettings):
    """Runtime configuration shared by the API and the ingestion worker."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    worker_id: str = Field(default_factory=_default_worker_id, min_length=1)
    log_level: str = "INFO"
    mta_subway_api_key: SecretStr | None = None
    mta_bus_api_key: SecretStr | None = None
    cadence_overrides: dict[str, float] = Field(default_factory=dict)
    redis_url: str = "redis://localhost:6379/0"
    archive_bucket: str | None = None
    archive_endpoint_url: str | None = None
    archive_access_key_id: str | None = None
    archive_secret_access_key: SecretStr | None = None
    archive_region: str = "auto"
    archive_prefix: str = "raw/dev"

    @field_validator(
        "mta_subway_api_key",
        "mta_bus_api_key",
        "archive_bucket",
        "archive_endpoint_url",
        "archive_access_key_id",
        "archive_secret_access_key",
        mode="before",
    )
    @classmethod
    def _empty_secret_is_unset(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("redis_url")
    @classmethod
    def _redis_scheme(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://", "unix://")):
            raise ValueError("redis url must use redis://, rediss:// or unix://")
        return value

    @field_validator("archive_prefix")
    @classmethod
    def _archive_prefix(cls, value: str) -> str:
        trimmed = value.strip().strip("/")
        if not trimmed:
            raise ValueError("archive prefix must not be empty")
        return trimmed

    @field_validator("log_level")
    @classmethod
    def _known_log_level(cls, value: str) -> str:
        level = value.upper()
        if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"unknown log level: {value!r}")
        return level

    @field_validator("cadence_overrides")
    @classmethod
    def _positive_cadences(cls, value: dict[str, float]) -> dict[str, float]:
        for feed_id, seconds in value.items():
            if not feed_id.strip():
                raise ValueError("cadence override feed ids must not be empty")
            if not math.isfinite(seconds) or seconds <= 0:
                raise ValueError(f"cadence for {feed_id!r} must be a positive number")
        return value
