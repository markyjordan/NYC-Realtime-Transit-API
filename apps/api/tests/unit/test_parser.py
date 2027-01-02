import hashlib
import json
from pathlib import Path

import pytest
from google.transit import gtfs_realtime_pb2 as rt

from api.modules.ingestion.catalog import DecoderKind, FeedGroup, FeedSpec, require_feed
from api.modules.ingestion.parser import FeedDecodeError, parse

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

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
    assert snapshot.etag == expected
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


def test_changed_content_changes_the_etag() -> None:
    message = rt.FeedMessage()
    message.header.gtfs_realtime_version = "2.0"
    message.header.timestamp = 1700000000
    first = parse(require_feed("subway-gtfs"), message.SerializeToString())
    message.header.timestamp = 1700000001
    second = parse(require_feed("subway-gtfs"), message.SerializeToString())

    assert first.etag != second.etag
