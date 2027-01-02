import pytest
from pydantic import ValidationError

from api.config import Settings


def make_settings() -> Settings:
    return Settings(_env_file=None)


def test_defaults_need_no_secrets() -> None:
    settings = make_settings()

    assert settings.worker_id
    assert settings.log_level == "INFO"
    assert settings.mta_subway_api_key is None
    assert settings.mta_bus_api_key is None
    assert settings.cadence_overrides == {}


def test_environment_supplies_keys_and_cadence_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MTA_SUBWAY_API_KEY", "subway-secret")
    monkeypatch.setenv("MTA_BUS_API_KEY", "bus-secret")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setenv("CADENCE_OVERRIDES", '{"subway-gtfs": 5}')

    settings = make_settings()

    assert settings.mta_subway_api_key is not None
    assert settings.mta_subway_api_key.get_secret_value() == "subway-secret"
    assert settings.mta_bus_api_key is not None
    assert settings.mta_bus_api_key.get_secret_value() == "bus-secret"
    assert settings.log_level == "DEBUG"
    assert settings.cadence_overrides == {"subway-gtfs": 5.0}


def test_secrets_do_not_appear_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MTA_SUBWAY_API_KEY", "subway-secret")

    assert "subway-secret" not in repr(make_settings())


@pytest.mark.parametrize("raw", ["", "   "])
@pytest.mark.parametrize("variable", ["MTA_SUBWAY_API_KEY", "MTA_BUS_API_KEY"])
def test_blank_keys_are_treated_as_unset(
    monkeypatch: pytest.MonkeyPatch, variable: str, raw: str
) -> None:
    monkeypatch.setenv(variable, raw)

    settings = make_settings()

    assert settings.mta_subway_api_key is None
    assert settings.mta_bus_api_key is None


def test_unknown_log_level_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOG_LEVEL", "loud")

    with pytest.raises(ValidationError, match="unknown log level"):
        make_settings()


@pytest.mark.parametrize("raw", ['{"subway-gtfs": 0}', '{"subway-gtfs": -5}'])
def test_non_positive_cadence_override_is_rejected(monkeypatch: pytest.MonkeyPatch, raw: str) -> None:
    monkeypatch.setenv("CADENCE_OVERRIDES", raw)

    with pytest.raises(ValidationError, match="positive number"):
        make_settings()


def test_blank_cadence_override_feed_id_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CADENCE_OVERRIDES", '{" ": 5}')

    with pytest.raises(ValidationError, match="must not be empty"):
        make_settings()
