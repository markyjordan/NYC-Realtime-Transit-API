import io
import zipfile

import httpx
import pytest

from api.modules.ingestion.gtfs_static import (
    STATIC_SOURCES,
    StaticGtfsError,
    StaticScheduleStore,
    StaticSource,
    build_index,
)

ROUTES_CSV = """\
route_id,route_short_name,route_long_name,route_color,route_text_color,route_type
A,A,8 Avenue Express,0039A6,FFFFFF,1
Q10,Q10,Limited,GGGGGG,not-a-color,bad
"""

TRIPS_CSV = """\
route_id,service_id,trip_id,trip_headsign,direction_id
A,WEEKDAY,A-001,Inwood-207 St,0
Q10,WEEKDAY,Q10-001,,north
"""

STOPS_CSV = """\
stop_id,stop_name,stop_lat,stop_lon,parent_station,location_type
A32,34 St-Penn Station,40.752, -73.993,,1
A32N,34 St-Penn Station,40.752,-73.993,A32,
NOGEO,Some Stop,,,,
"""


def gtfs_zip(
    *,
    routes: str = ROUTES_CSV,
    trips: str = TRIPS_CSV,
    stops: str = STOPS_CSV,
    missing: set[str] | None = None,
) -> bytes:
    files = {
        "routes.txt": routes,
        "trips.txt": trips,
        "stops.txt": stops,
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            if name not in (missing or set()):
                archive.writestr(name, content)
    return buffer.getvalue()


def test_index_reads_routes_trips_and_stops() -> None:
    index = build_index([gtfs_zip()])

    route = index.routes["A"]
    assert route.short_name == "A"
    assert route.long_name == "8 Avenue Express"
    assert route.color == "0039A6"
    assert route.text_color == "FFFFFF"
    assert route.route_type == 1

    trip = index.trips["A-001"]
    assert trip.route_id == "A"
    assert trip.direction_id == 0
    assert trip.headsign == "Inwood-207 St"

    stop = index.stops["A32N"]
    assert stop.name == "34 St-Penn Station"
    assert stop.parent_station == "A32"
    assert stop.latitude == pytest.approx(40.752)
    assert stop.longitude == pytest.approx(-73.993)
    assert stop.location_type is None


def test_malformed_optional_values_become_absent() -> None:
    index = build_index([gtfs_zip()])

    route = index.routes["Q10"]
    assert route.color is None
    assert route.text_color is None
    assert route.route_type is None

    trip = index.trips["Q10-001"]
    assert trip.headsign == ""
    assert trip.direction_id is None

    stop = index.stops["NOGEO"]
    assert stop.parent_station is None
    assert stop.latitude is None
    assert stop.longitude is None


def test_utf8_bom_headers_are_accepted() -> None:
    index = build_index([gtfs_zip(routes="\ufeff" + ROUTES_CSV)])

    assert "A" in index.routes


def test_rows_without_ids_are_skipped() -> None:
    index = build_index(
        [
            gtfs_zip(
                routes="route_id,route_short_name\n,A\n",
                trips="route_id,trip_id\nA,\n,A-001\n",
                stops="stop_id,stop_name\n,Unnamed\n",
            )
        ]
    )

    assert index.routes == {}
    assert index.trips == {}
    assert index.stops == {}


def test_later_archives_win_duplicate_ids() -> None:
    first = gtfs_zip(routes="route_id,route_short_name\nA,First\n")
    second = gtfs_zip(
        routes="route_id,route_short_name\nA,Second\nB,Only\n",
        trips="route_id,trip_id,trip_headsign\nB,B-1,B line\n",
    )

    index = build_index([first, second])

    assert set(index.routes) == {"A", "B"}
    assert index.routes["A"].short_name == "Second"
    assert index.trips["B-1"].route_id == "B"


def test_archive_missing_a_core_file_is_rejected() -> None:
    with pytest.raises(StaticGtfsError, match="missing stops.txt"):
        build_index([gtfs_zip(missing={"stops.txt"})])


def test_non_zip_payload_is_rejected() -> None:
    with pytest.raises(StaticGtfsError, match="invalid static gtfs archive"):
        build_index([b"not a zip"])


def make_store(handler: httpx.MockTransport) -> StaticScheduleStore:
    client = httpx.AsyncClient(transport=handler)
    sources = [
        StaticSource(id="one", url="https://static.test/one.zip"),
        StaticSource(id="two", url="https://static.test/two.zip"),
    ]
    return StaticScheduleStore(client, sources=sources)


async def test_refresh_builds_index_from_all_sources() -> None:
    requested: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append(str(request.url))
        name = request.url.path.rsplit("/", 1)[-1]
        return httpx.Response(200, content=gtfs_zip(routes=f"route_id,route_short_name\n{name[0].upper()},{name}\n"))

    store = make_store(httpx.MockTransport(handler))
    assert store.index is None

    await store.refresh()

    assert sorted(requested) == [
        "https://static.test/one.zip",
        "https://static.test/two.zip",
    ]
    assert store.index is not None
    assert set(store.index.routes) == {"O", "T"}


async def test_failed_download_keeps_last_good_index() -> None:
    healthy = True

    def handler(request: httpx.Request) -> httpx.Response:
        if not healthy:
            return httpx.Response(503)
        return httpx.Response(200, content=gtfs_zip())

    store = make_store(httpx.MockTransport(handler))
    await store.refresh()
    previous = store.index
    assert previous is not None

    healthy = False
    with pytest.raises(httpx.HTTPStatusError):
        await store.refresh()

    assert store.index is previous


async def test_malformed_archive_keeps_last_good_index() -> None:
    healthy = True

    def handler(request: httpx.Request) -> httpx.Response:
        if not healthy:
            return httpx.Response(200, content=b"garbage")
        return httpx.Response(200, content=gtfs_zip())

    store = make_store(httpx.MockTransport(handler))
    await store.refresh()
    previous = store.index

    healthy = False
    with pytest.raises(StaticGtfsError):
        await store.refresh()

    assert store.index is previous


def test_declared_sources_are_unique_and_https() -> None:
    ids = [source.id for source in STATIC_SOURCES]
    urls = [source.url for source in STATIC_SOURCES]

    assert len(ids) == len(set(ids))
    assert all(url.startswith("https://") for url in urls)
    assert "https://rrgtfsfeeds.s3.amazonaws.com/gtfs_supplemented.zip" in urls
    assert len(STATIC_SOURCES) == 9
