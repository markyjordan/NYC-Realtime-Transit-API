import hashlib
import json
from pathlib import Path

import pytest
from google.transit import gtfs_realtime_pb2 as rt

from api.modules.ingestion.gtfs_static import RouteInfo, StaticIndex, StopInfo, TripInfo
from api.modules.ingestion.parser import FeedDecodeError, parse
from api.modules.ingestion.poller import DecoderKind, FeedGroup, FeedSpec, require_feed
from api.modules.ingestion.writer import snapshot_etag

FIXTURES = Path(__file__).resolve().parents[5] / "tests" / "fixtures" / "gtfs_rt"

GOLDEN_CASES = [
    ("subway-gtfs", "gtfs_subway.pb", "gtfs_subway.snapshot.json"),
    ("bus-vehicle-positions", "gtfs_bus_vehicles.pb", "gtfs_bus_vehicles.snapshot.json"),
    ("service-alerts", "gtfs_alerts.pb", "gtfs_alerts.snapshot.json"),
    ("elevator-outages", "elevators.json", "elevators.snapshot.json"),
]


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


@pytest.mark.parametrize(("feed_id", "payload_name", "golden_name"), GOLDEN_CASES)
def test_recorded_feed_matches_its_golden_snapshot(
    feed_id: str, payload_name: str, golden_name: str
) -> None:
    snapshot = parse(require_feed(feed_id), fixture(payload_name))

    assert snapshot.body == (FIXTURES / golden_name).read_text(encoding="utf-8")


@pytest.mark.parametrize(("feed_id", "payload_name", "golden_name"), GOLDEN_CASES)
def test_golden_etag_is_the_hash_of_the_body(
    feed_id: str, payload_name: str, golden_name: str
) -> None:
    snapshot = parse(require_feed(feed_id), fixture(payload_name))

    expected = "sha256:" + hashlib.sha256(snapshot.body.encode("utf-8")).hexdigest()
    assert snapshot_etag(snapshot.body) == expected
    assert snapshot.feed == feed_id


@pytest.mark.parametrize(("feed_id", "payload_name", "golden_name"), GOLDEN_CASES)
def test_parsing_the_same_payload_twice_is_byte_identical(
    feed_id: str, payload_name: str, golden_name: str
) -> None:
    first = parse(require_feed(feed_id), fixture(payload_name))
    second = parse(require_feed(feed_id), fixture(payload_name))

    assert first == second


def test_subway_snapshot_keeps_header_timestamp_and_envelope_shape() -> None:
    snapshot = parse(require_feed("subway-gtfs"), fixture("gtfs_subway.pb"))
    envelope = json.loads(snapshot.body)

    assert snapshot.feed_timestamp == 1700000100
    assert envelope["schemaVersion"] == 1
    assert envelope["feed"] == "subway-gtfs"
    assert envelope["feedTimestamp"] == 1700000100
    assert set(envelope["data"]) == {"trips", "vehicles", "alerts"}


def test_missing_header_timestamp_becomes_null() -> None:
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"

    snapshot = parse(require_feed("subway-gtfs"), message.SerializeToString())

    assert snapshot.feed_timestamp is None
    assert json.loads(snapshot.body)["feedTimestamp"] is None


def test_feed_without_entities_has_empty_categories() -> None:
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    message.header.timestamp = 1700000500

    snapshot = parse(require_feed("subway-gtfs"), message.SerializeToString())

    assert json.loads(snapshot.body)["data"] == {"trips": [], "vehicles": [], "alerts": []}


def test_malformed_protobuf_is_rejected() -> None:
    with pytest.raises(FeedDecodeError, match="invalid gtfs-realtime payload"):
        parse(require_feed("subway-gtfs"), b"\xff\xff\xff\xff\xff\xff")


def test_empty_payload_has_no_header_and_is_rejected() -> None:
    with pytest.raises(FeedDecodeError, match="no feed header"):
        parse(require_feed("subway-gtfs"), b"")


def test_unknown_decoder_is_rejected() -> None:
    feed = FeedSpec(
        id="example-feed",
        group=FeedGroup.SUBWAY,
        url="https://example.test/feed",
        decoder=DecoderKind.GTFS_RT,
    )
    object.__setattr__(feed, "decoder", "unknown")

    with pytest.raises(FeedDecodeError, match="unsupported decoder"):
        parse(feed, b"{}")


@pytest.mark.parametrize("payload", [b"{not json", b"\xff\xfe", b"42", b'"text"', b"null"])
def test_malformed_or_scalar_elevator_json_is_rejected(payload: bytes) -> None:
    with pytest.raises(FeedDecodeError, match="elevator json payload"):
        parse(require_feed("elevator-outages"), payload)


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({"timestamp": 1700000000}, 1700000000),
        ({"timestamp": "1700000000"}, 1700000000),
        ({"timestamp": "2023-11-14T22:30:00Z"}, 1700001000),
        ({"lastUpdated": "2023-11-14T22:30:00"}, 1700001000),
        ({"updated": 1700000000.9}, 1700000000),
        ({"timestamp": "not a date", "updated": 1700000000}, 1700000000),
        ({"timestamp": True, "updated": 1700000000}, 1700000000),
        ({"elevators": []}, None),
        ([{"timestamp": 1700000000}], None),
    ],
)
def test_elevator_timestamp_extraction(payload: object, expected: int | None) -> None:
    snapshot = parse(
        require_feed("elevator-outages"), json.dumps(payload).encode("utf-8")
    )

    assert snapshot.feed_timestamp == expected
    assert json.loads(snapshot.body)["data"] == {"payload": payload}


STATIC_INDEX = StaticIndex(
    routes={
        "A": RouteInfo("A", "A", "8 Avenue Express", "0039A6", "FFFFFF", 1),
        "M10": RouteInfo("M10", "M10", "Harlem", None, None, 3),
        "1": RouteInfo("1", "1", "Broadway-7 Avenue Local", "EE352E", "FFFFFF", 1),
    },
    trips={
        "A-20231114-001": TripInfo("A-20231114-001", "A", 0, "Inwood-207 St"),
        "M10-001": TripInfo("M10-001", "M10", 1, "Harlem 147 St"),
        "1-001": TripInfo("1-001", "1", 0, "South Ferry"),
    },
    stops={
        "A32N": StopInfo("A32N", "34 St-Penn Station", "A32", 40.752, -73.993, 0),
        "A40N": StopInfo("A40N", "42 St-Port Authority", "A40", 40.757, -73.99, 0),
        "S31N": StopInfo("S31N", "St George", None, 40.643, -74.073, 0),
        "405234": StopInfo("405234", "5 Av/59 St", None, 40.764, -73.974, 0),
        "127N": StopInfo("127N", "Times Sq-42 St", "127", 40.755, -73.987, 0),
    },
)


def test_subway_trips_gain_route_and_station_details() -> None:
    snapshot = parse(
        require_feed("subway-gtfs"), fixture("gtfs_subway.pb"), STATIC_INDEX
    )
    data = json.loads(snapshot.body)["data"]

    first = data["trips"][0]
    assert first["trip"]["route"] == {
        "id": "A",
        "shortName": "A",
        "longName": "8 Avenue Express",
        "color": "0039A6",
        "textColor": "FFFFFF",
    }
    assert first["trip"]["headsign"] == "Inwood-207 St"
    assert first["stops"][0]["stop"] == {
        "id": "A32N",
        "name": "34 St-Penn Station",
        "parentStation": "A32",
    }
    assert first["stops"][1]["stop"]["name"] == "42 St-Port Authority"


def test_unknown_route_is_left_without_a_route_document() -> None:
    snapshot = parse(
        require_feed("subway-gtfs"), fixture("gtfs_subway.pb"), STATIC_INDEX
    )
    data = json.loads(snapshot.body)["data"]

    second = data["trips"][1]
    assert second["trip"]["routeId"] == "SI"
    assert "route" not in second["trip"]
    assert second["stops"][0]["stopId"] == "S31N"
    assert "stop" in second["stops"][0]


def test_static_trip_fills_absent_route_direction_and_headsign() -> None:
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    message.header.timestamp = 1700000000
    entity = message.entity.add()
    entity.id = "bare"
    entity.trip_update.trip.trip_id = "A-20231114-001"

    snapshot = parse(require_feed("subway-gtfs"), message.SerializeToString(), STATIC_INDEX)
    trip = json.loads(snapshot.body)["data"]["trips"][0]["trip"]

    assert trip["routeId"] == "A"
    assert trip["directionId"] == 0
    assert trip["headsign"] == "Inwood-207 St"
    assert trip["route"]["id"] == "A"


def test_route_without_colours_omits_them() -> None:
    snapshot = parse(
        require_feed("bus-vehicle-positions"),
        fixture("gtfs_bus_vehicles.pb"),
        STATIC_INDEX,
    )
    vehicle = json.loads(snapshot.body)["data"]["vehicles"][0]

    assert vehicle["trip"]["headsign"] == "Harlem 147 St"
    assert vehicle["trip"]["route"] == {"id": "M10", "shortName": "M10", "longName": "Harlem"}
    assert vehicle["stop"] == {"id": "405234", "name": "5 Av/59 St"}


def test_alert_selectors_resolve_routes_stops_and_trips() -> None:
    snapshot = parse(
        require_feed("service-alerts"), fixture("gtfs_alerts.pb"), STATIC_INDEX
    )
    selector = json.loads(snapshot.body)["data"]["alerts"][0]["informedEntities"][0]

    assert selector["route"]["longName"] == "Broadway-7 Avenue Local"
    assert selector["stop"] == {
        "id": "127N",
        "name": "Times Sq-42 St",
        "parentStation": "127",
    }
    assert selector["trip"]["routeId"] == "1"
    assert selector["trip"]["headsign"] == "South Ferry"
    assert selector["trip"]["route"]["id"] == "1"


def test_enrichment_changes_the_body_and_its_etag() -> None:
    raw = parse(require_feed("subway-gtfs"), fixture("gtfs_subway.pb"))
    enriched = parse(
        require_feed("subway-gtfs"), fixture("gtfs_subway.pb"), STATIC_INDEX
    )

    assert enriched.body != raw.body
    assert snapshot_etag(enriched.body) == "sha256:" + hashlib.sha256(
        enriched.body.encode("utf-8")
    ).hexdigest()
    assert snapshot_etag(enriched.body) != snapshot_etag(raw.body)


def test_empty_index_leaves_snapshot_byte_identical() -> None:
    raw = parse(require_feed("subway-gtfs"), fixture("gtfs_subway.pb"))
    with_empty_index = parse(
        require_feed("subway-gtfs"), fixture("gtfs_subway.pb"), StaticIndex()
    )

    assert with_empty_index == raw


def test_elevator_feed_is_unaffected_by_static_index() -> None:
    raw = parse(require_feed("elevator-outages"), fixture("elevators.json"))
    enriched = parse(
        require_feed("elevator-outages"), fixture("elevators.json"), STATIC_INDEX
    )

    assert enriched == raw


def test_changed_content_changes_the_etag() -> None:
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    message.header.timestamp = 1700000000
    first = parse(require_feed("subway-gtfs"), message.SerializeToString())
    message.header.timestamp = 1700000001
    second = parse(require_feed("subway-gtfs"), message.SerializeToString())

    assert snapshot_etag(first.body) != snapshot_etag(second.body)
