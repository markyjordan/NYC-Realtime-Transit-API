import pytest

from api.modules.ingestion.catalog import (
    FEEDS,
    ApiKeyKind,
    DecoderKind,
    FeedGroup,
    FeedSpec,
    feeds_by_id,
    require_feed,
    resolve_cadences,
)


def test_catalog_covers_every_mta_feed_group() -> None:
    groups = [feed.group for feed in FEEDS]

    assert groups.count(FeedGroup.SUBWAY) == 6
    assert groups.count(FeedGroup.RAIL) == 2
    assert groups.count(FeedGroup.BUS) == 3
    assert groups.count(FeedGroup.ALERTS) == 1
    assert groups.count(FeedGroup.ELEVATORS) == 1


def test_feed_ids_are_unique() -> None:
    ids = [feed.id for feed in FEEDS]

    assert len(ids) == len(set(ids))


def test_every_feed_is_https_and_keyed() -> None:
    for feed in FEEDS:
        assert feed.url.startswith("https://")
        assert feed.api_key is not ApiKeyKind.NONE


def test_bus_feeds_use_the_bus_key_and_everything_else_the_subway_key() -> None:
    for feed in FEEDS:
        expected = ApiKeyKind.BUS if feed.group is FeedGroup.BUS else ApiKeyKind.SUBWAY
        assert feed.api_key is expected


def test_elevator_feed_is_the_only_json_decoder() -> None:
    json_feeds = [feed.id for feed in FEEDS if feed.decoder is DecoderKind.ELEVATOR_JSON]

    assert json_feeds == ["elevator-outages"]


def test_catalog_urls_carry_no_credentials() -> None:
    for feed in FEEDS:
        assert "key" not in feed.url.lower()
        assert "token" not in feed.url.lower()


def test_require_feed_returns_the_declared_spec() -> None:
    assert require_feed("subway-l") == feeds_by_id()["subway-l"]


def test_require_feed_rejects_unknown_ids() -> None:
    with pytest.raises(KeyError, match="unknown feed id"):
        require_feed("subway-z")


def test_resolve_cadences_uses_group_defaults() -> None:
    cadences = resolve_cadences({})

    assert cadences["subway-gtfs"] == 15.0
    assert cadences["lirr"] == 15.0
    assert cadences["bus-trip-updates"] == 30.0
    assert cadences["service-alerts"] == 60.0
    assert cadences["elevator-outages"] == 60.0


def test_resolve_cadences_applies_only_given_overrides() -> None:
    cadences = resolve_cadences({"subway-gtfs": 5})

    assert cadences["subway-gtfs"] == 5.0
    assert cadences["subway-ace"] == 15.0


def test_resolve_cadences_rejects_unknown_feed() -> None:
    with pytest.raises(KeyError, match="unknown feed id"):
        resolve_cadences({"ghost-feed": 5})


@pytest.mark.parametrize("seconds", [0, -1, float("nan"), float("inf")])
def test_resolve_cadences_rejects_non_positive_or_non_finite_values(seconds: float) -> None:
    with pytest.raises(ValueError, match="positive number"):
        resolve_cadences({"subway-gtfs": seconds})


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"id": "Subway GTFS"}, "invalid feed id"),
        ({"url": "http://example.test/feed"}, "https url"),
        ({"cadence_seconds": 0}, "positive cadence"),
    ],
)
def test_feed_spec_validates_its_invariants(kwargs: dict[str, object], message: str) -> None:
    defaults: dict[str, object] = {
        "id": "example-feed",
        "group": FeedGroup.SUBWAY,
        "url": "https://example.test/feed",
        "decoder": DecoderKind.GTFS_RT,
    }
    with pytest.raises(ValueError, match=message):
        FeedSpec(**(defaults | kwargs))  # type: ignore[arg-type]
