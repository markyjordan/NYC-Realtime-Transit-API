import asyncio
import csv
import io
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType

import httpx

_STATIC_BASE = "https://rrgtfsfeeds.s3.amazonaws.com"


class StaticGtfsError(ValueError):
    """Raised when a static GTFS archive cannot be read or is incomplete."""


@dataclass(frozen=True, slots=True)
class StaticSource:
    id: str
    url: str


STATIC_SOURCES: tuple[StaticSource, ...] = (
    StaticSource(id="subway", url=f"{_STATIC_BASE}/gtfs_supplemented.zip"),
    StaticSource(id="lirr", url=f"{_STATIC_BASE}/gtfslirr.zip"),
    StaticSource(id="metro-north", url=f"{_STATIC_BASE}/gtfsmnr.zip"),
    StaticSource(id="bus-bronx", url=f"{_STATIC_BASE}/gtfs_bx.zip"),
    StaticSource(id="bus-brooklyn", url=f"{_STATIC_BASE}/gtfs_b.zip"),
    StaticSource(id="bus-manhattan", url=f"{_STATIC_BASE}/gtfs_m.zip"),
    StaticSource(id="bus-queens", url=f"{_STATIC_BASE}/gtfs_q.zip"),
    StaticSource(id="bus-staten-island", url=f"{_STATIC_BASE}/gtfs_si.zip"),
    StaticSource(id="bus-mta", url=f"{_STATIC_BASE}/gtfs_busco.zip"),
)


@dataclass(frozen=True, slots=True)
class RouteInfo:
    route_id: str
    short_name: str
    long_name: str
    color: str | None
    text_color: str | None
    route_type: int | None


@dataclass(frozen=True, slots=True)
class TripInfo:
    trip_id: str
    route_id: str
    direction_id: int | None
    headsign: str


@dataclass(frozen=True, slots=True)
class StopInfo:
    stop_id: str
    name: str
    parent_station: str | None
    latitude: float | None
    longitude: float | None
    location_type: int | None


@dataclass(frozen=True, slots=True)
class StaticIndex:
    routes: Mapping[str, RouteInfo] = field(default_factory=dict)
    trips: Mapping[str, TripInfo] = field(default_factory=dict)
    stops: Mapping[str, StopInfo] = field(default_factory=dict)


def _rows(archive: zipfile.ZipFile, filename: str) -> list[dict[str, str]]:
    try:
        raw = archive.open(filename)
    except KeyError:
        raise StaticGtfsError(f"static gtfs archive is missing {filename}") from None
    with raw, io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _optional_int(value: str | None) -> int | None:
    if value is None or not value.strip():
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _optional_float(value: str | None) -> float | None:
    if value is None or not value.strip():
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _optional_text(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    return value.strip()


def _hex_color(value: str | None) -> str | None:
    if value is None or len(value.strip()) != 6:
        return None
    try:
        int(value.strip(), 16)
    except ValueError:
        return None
    return value.strip().upper()


def _parse_archive(payload: bytes) -> StaticIndex:
    try:
        archive = zipfile.ZipFile(io.BytesIO(payload))
    except zipfile.BadZipFile as error:
        raise StaticGtfsError(f"invalid static gtfs archive: {error}") from error

    with archive:
        route_rows = _rows(archive, "routes.txt")
        trip_rows = _rows(archive, "trips.txt")
        stop_rows = _rows(archive, "stops.txt")

    routes: dict[str, RouteInfo] = {}
    for row in route_rows:
        route_id = _optional_text(row.get("route_id"))
        if route_id is None:
            continue
        routes[route_id] = RouteInfo(
            route_id=route_id,
            short_name=(row.get("route_short_name") or "").strip(),
            long_name=(row.get("route_long_name") or "").strip(),
            color=_hex_color(row.get("route_color")),
            text_color=_hex_color(row.get("route_text_color")),
            route_type=_optional_int(row.get("route_type")),
        )

    trips: dict[str, TripInfo] = {}
    for row in trip_rows:
        trip_id = _optional_text(row.get("trip_id"))
        route_id = _optional_text(row.get("route_id"))
        if trip_id is None or route_id is None:
            continue
        trips[trip_id] = TripInfo(
            trip_id=trip_id,
            route_id=route_id,
            direction_id=_optional_int(row.get("direction_id")),
            headsign=_optional_text(row.get("trip_headsign")) or "",
        )

    stops: dict[str, StopInfo] = {}
    for row in stop_rows:
        stop_id = _optional_text(row.get("stop_id"))
        if stop_id is None:
            continue
        stops[stop_id] = StopInfo(
            stop_id=stop_id,
            name=_optional_text(row.get("stop_name")) or "",
            parent_station=_optional_text(row.get("parent_station")),
            latitude=_optional_float(row.get("stop_lat")),
            longitude=_optional_float(row.get("stop_lon")),
            location_type=_optional_int(row.get("location_type")),
        )

    return StaticIndex(
        routes=MappingProxyType(routes),
        trips=MappingProxyType(trips),
        stops=MappingProxyType(stops),
    )


def build_index(archives: Sequence[bytes]) -> StaticIndex:
    """Merge static GTFS archives into one index; later archives win on duplicate ids."""
    routes: dict[str, RouteInfo] = {}
    trips: dict[str, TripInfo] = {}
    stops: dict[str, StopInfo] = {}
    for payload in archives:
        index = _parse_archive(payload)
        routes.update(index.routes)
        trips.update(index.trips)
        stops.update(index.stops)
    return StaticIndex(
        routes=MappingProxyType(routes),
        trips=MappingProxyType(trips),
        stops=MappingProxyType(stops),
    )


class StaticScheduleStore:
    """Holds the latest merged static index and swaps it only after a full refresh."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        sources: Sequence[StaticSource] = STATIC_SOURCES,
    ) -> None:
        self._client = client
        self._sources = tuple(sources)
        self._index: StaticIndex | None = None

    @property
    def index(self) -> StaticIndex | None:
        return self._index

    async def refresh(self) -> None:
        payloads = await asyncio.gather(*(self._download(source) for source in self._sources))
        self._index = build_index(payloads)

    async def _download(self, source: StaticSource) -> bytes:
        response = await self._client.get(source.url)
        response.raise_for_status()
        return response.content
