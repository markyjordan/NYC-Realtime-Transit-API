import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

_FEED_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_MTA_DATA_BASE = "https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds"
_BUS_TIME_BASE = "https://gtfsrt.prod.obanyc.com"

SUBWAY_CADENCE_SECONDS = 15.0
RAIL_CADENCE_SECONDS = 15.0
BUS_CADENCE_SECONDS = 30.0
ALERTS_CADENCE_SECONDS = 60.0
ELEVATOR_CADENCE_SECONDS = 60.0


class FeedGroup(StrEnum):
    SUBWAY = "subway"
    RAIL = "rail"
    BUS = "bus"
    ALERTS = "alerts"
    ELEVATORS = "elevators"


class DecoderKind(StrEnum):
    GTFS_RT = "gtfs-rt"
    ELEVATOR_JSON = "elevator-json"


class ApiKeyKind(StrEnum):
    NONE = "none"
    SUBWAY = "subway"
    BUS = "bus"


@dataclass(frozen=True, slots=True)
class FeedSpec:
    id: str
    group: FeedGroup
    url: str
    decoder: DecoderKind
    api_key: ApiKeyKind = ApiKeyKind.NONE
    cadence_seconds: float = SUBWAY_CADENCE_SECONDS

    def __post_init__(self) -> None:
        if not _FEED_ID_PATTERN.fullmatch(self.id):
            raise ValueError(f"invalid feed id: {self.id!r}")
        if not self.url.startswith("https://"):
            raise ValueError(f"feed {self.id!r} must use an https url")
        if not math.isfinite(self.cadence_seconds) or self.cadence_seconds <= 0:
            raise ValueError(f"feed {self.id!r} must have a positive cadence")


def _subway(feed_id: str, path: str, *, cadence: float = SUBWAY_CADENCE_SECONDS) -> FeedSpec:
    return FeedSpec(
        id=feed_id,
        group=FeedGroup.SUBWAY,
        url=f"{_MTA_DATA_BASE}/nyct%2F{path}",
        decoder=DecoderKind.GTFS_RT,
        api_key=ApiKeyKind.SUBWAY,
        cadence_seconds=cadence,
    )


def _rail(feed_id: str, path: str) -> FeedSpec:
    return FeedSpec(
        id=feed_id,
        group=FeedGroup.RAIL,
        url=f"{_MTA_DATA_BASE}/{path}",
        decoder=DecoderKind.GTFS_RT,
        api_key=ApiKeyKind.SUBWAY,
        cadence_seconds=RAIL_CADENCE_SECONDS,
    )


def _bus(feed_id: str, path: str) -> FeedSpec:
    return FeedSpec(
        id=feed_id,
        group=FeedGroup.BUS,
        url=f"{_BUS_TIME_BASE}/{path}",
        decoder=DecoderKind.GTFS_RT,
        api_key=ApiKeyKind.BUS,
        cadence_seconds=BUS_CADENCE_SECONDS,
    )


FEEDS: tuple[FeedSpec, ...] = (
    _subway("subway-gtfs", "gtfs"),
    _subway("subway-ace", "gtfs-ace"),
    _subway("subway-bdfm", "gtfs-bdfm"),
    _subway("subway-nqrw", "gtfs-nqrw"),
    _subway("subway-l", "gtfs-l"),
    _subway("subway-si", "gtfs-si"),
    _rail("lirr", "lirr%2Fgtfs-lirr"),
    _rail("metro-north", "mnr%2Fgtfs-mnr"),
    _bus("bus-trip-updates", "tripUpdates"),
    _bus("bus-vehicle-positions", "vehiclePositions"),
    _bus("bus-alerts", "alerts"),
    FeedSpec(
        id="service-alerts",
        group=FeedGroup.ALERTS,
        url=f"{_MTA_DATA_BASE}/camsys%2Falerts",
        decoder=DecoderKind.GTFS_RT,
        api_key=ApiKeyKind.SUBWAY,
        cadence_seconds=ALERTS_CADENCE_SECONDS,
    ),
    FeedSpec(
        id="elevator-outages",
        group=FeedGroup.ELEVATORS,
        url=f"{_MTA_DATA_BASE}/camsys%2Felevator",
        decoder=DecoderKind.ELEVATOR_JSON,
        api_key=ApiKeyKind.SUBWAY,
        cadence_seconds=ELEVATOR_CADENCE_SECONDS,
    ),
)


def feeds_by_id() -> dict[str, FeedSpec]:
    return {feed.id: feed for feed in FEEDS}


def require_feed(feed_id: str) -> FeedSpec:
    try:
        return feeds_by_id()[feed_id]
    except KeyError:
        raise KeyError(f"unknown feed id: {feed_id!r}") from None


def resolve_cadences(overrides: Mapping[str, float]) -> dict[str, float]:
    """Return each feed's effective poll cadence, applying validated overrides."""
    cadences = {feed.id: feed.cadence_seconds for feed in FEEDS}
    for feed_id, seconds in overrides.items():
        if feed_id not in cadences:
            raise KeyError(f"cadence override targets unknown feed id: {feed_id!r}")
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError(f"cadence for {feed_id!r} must be a positive number")
        cadences[feed_id] = float(seconds)
    return cadences
