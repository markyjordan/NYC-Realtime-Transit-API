import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from google.protobuf.message import DecodeError
from google.transit import gtfs_realtime_pb2 as rt

from api.modules.ingestion.catalog import DecoderKind, FeedSpec
from api.modules.ingestion.gtfs_static import RouteInfo, StaticIndex, StopInfo, TripInfo

SCHEMA_VERSION = 1


class FeedDecodeError(ValueError):
    """Raised when an MTA feed payload cannot be decoded into a snapshot."""


@dataclass(frozen=True, slots=True)
class ParsedSnapshot:
    feed: str
    feed_timestamp: int | None
    etag: str
    body: str


def _enum_name(enum_wrapper: Any, value: int) -> str:
    return str(enum_wrapper.Name(value)).lower()


def _text(translated: rt.TranslatedString) -> list[dict[str, str]]:
    return [
        {"language": item.language, "text": item.text} if item.language else {"text": item.text}
        for item in translated.translation
    ]


def _trip_descriptor(trip: rt.TripDescriptor) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, field in (
        ("tripId", "trip_id"),
        ("routeId", "route_id"),
        ("startTime", "start_time"),
        ("startDate", "start_date"),
    ):
        if trip.HasField(field):
            result[key] = getattr(trip, field)
    if trip.HasField("direction_id"):
        result["directionId"] = trip.direction_id
    if trip.HasField("schedule_relationship"):
        result["scheduleRelationship"] = _enum_name(
            rt.TripDescriptor.ScheduleRelationship, trip.schedule_relationship
        )
    return result


def _stop_time_event(event: rt.TripUpdate.StopTimeEvent) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, field in (("delay", "delay"), ("time", "time"), ("uncertainty", "uncertainty")):
        if event.HasField(field):
            result[key] = getattr(event, field)
    return result


def _stop_time_update(update: rt.TripUpdate.StopTimeUpdate) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if update.HasField("stop_sequence"):
        result["stopSequence"] = update.stop_sequence
    if update.HasField("stop_id"):
        result["stopId"] = update.stop_id
    if update.HasField("arrival"):
        result["arrival"] = _stop_time_event(update.arrival)
    if update.HasField("departure"):
        result["departure"] = _stop_time_event(update.departure)
    if update.HasField("schedule_relationship"):
        result["scheduleRelationship"] = _enum_name(
            rt.TripUpdate.StopTimeUpdate.ScheduleRelationship, update.schedule_relationship
        )
    return result


def _trip_update(entity_id: str, update: rt.TripUpdate) -> dict[str, Any]:
    result: dict[str, Any] = {"id": entity_id}
    if update.HasField("trip"):
        result["trip"] = _trip_descriptor(update.trip)
    if update.HasField("vehicle"):
        result["vehicle"] = {"id": update.vehicle.id}
        if update.vehicle.HasField("label"):
            result["vehicle"]["label"] = update.vehicle.label
    if update.HasField("timestamp"):
        result["updatedAt"] = update.timestamp
    if update.HasField("delay"):
        result["delay"] = update.delay
    result["stops"] = [_stop_time_update(stop) for stop in update.stop_time_update]
    return result


def _vehicle(entity_id: str, vehicle: rt.VehiclePosition) -> dict[str, Any]:
    result: dict[str, Any] = {"id": entity_id}
    if vehicle.HasField("vehicle"):
        result["vehicle"] = {"id": vehicle.vehicle.id}
        if vehicle.vehicle.HasField("label"):
            result["vehicle"]["label"] = vehicle.vehicle.label
    if vehicle.HasField("trip"):
        result["trip"] = _trip_descriptor(vehicle.trip)
    if vehicle.HasField("position"):
        position: dict[str, float] = {
            "latitude": round(vehicle.position.latitude, 6),
            "longitude": round(vehicle.position.longitude, 6),
        }
        if vehicle.position.HasField("bearing"):
            position["bearing"] = round(vehicle.position.bearing, 1)
        if vehicle.position.HasField("speed"):
            position["speed"] = round(vehicle.position.speed, 1)
        result["position"] = position
    if vehicle.HasField("current_stop_sequence"):
        result["currentStopSequence"] = vehicle.current_stop_sequence
    if vehicle.HasField("stop_id"):
        result["stopId"] = vehicle.stop_id
    if vehicle.HasField("current_status"):
        result["currentStatus"] = _enum_name(
            rt.VehiclePosition.VehicleStopStatus, vehicle.current_status
        )
    if vehicle.HasField("timestamp"):
        result["updatedAt"] = vehicle.timestamp
    if vehicle.HasField("congestion_level"):
        result["congestionLevel"] = _enum_name(
            rt.VehiclePosition.CongestionLevel, vehicle.congestion_level
        )
    if vehicle.HasField("occupancy_status"):
        result["occupancyStatus"] = _enum_name(
            rt.VehiclePosition.OccupancyStatus, vehicle.occupancy_status
        )
    return result


def _informed_entity(selector: rt.EntitySelector) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if selector.HasField("agency_id"):
        result["agencyId"] = selector.agency_id
    if selector.HasField("route_id"):
        result["routeId"] = selector.route_id
    if selector.HasField("route_type"):
        result["routeType"] = selector.route_type
    if selector.HasField("direction_id"):
        result["directionId"] = selector.direction_id
    if selector.HasField("stop_id"):
        result["stopId"] = selector.stop_id
    if selector.HasField("trip"):
        result["trip"] = _trip_descriptor(selector.trip)
    return result


def _alert(entity_id: str, alert: rt.Alert) -> dict[str, Any]:
    result: dict[str, Any] = {"id": entity_id}
    for key, field, wrapper in (
        ("cause", "cause", rt.Alert.Cause),
        ("effect", "effect", rt.Alert.Effect),
        ("severity", "severity_level", rt.Alert.SeverityLevel),
    ):
        if alert.HasField(field):
            result[key] = _enum_name(wrapper, getattr(alert, field))
    for key, field in (
        ("headerText", "header_text"),
        ("descriptionText", "description_text"),
        ("ttsHeaderText", "tts_header_text"),
        ("ttsDescriptionText", "tts_description_text"),
        ("url", "url"),
    ):
        if alert.HasField(field):
            result[key] = _text(getattr(alert, field))
    result["activePeriods"] = [
        {
            **({"start": period.start} if period.HasField("start") else {}),
            **({"end": period.end} if period.HasField("end") else {}),
        }
        for period in alert.active_period
    ]
    result["informedEntities"] = [_informed_entity(selector) for selector in alert.informed_entity]
    return result


def decode_gtfs_rt(payload: bytes) -> tuple[int | None, dict[str, Any]]:
    message = rt.FeedMessage()
    try:
        message.ParseFromString(payload)
    except DecodeError as error:
        raise FeedDecodeError(f"invalid gtfs-realtime payload: {error}") from error
    if not message.HasField("header"):
        raise FeedDecodeError("gtfs-realtime payload has no feed header")

    trips: list[dict[str, Any]] = []
    vehicles: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []
    for entity in message.entity:
        if entity.HasField("trip_update"):
            trips.append(_trip_update(entity.id, entity.trip_update))
        if entity.HasField("vehicle"):
            vehicles.append(_vehicle(entity.id, entity.vehicle))
        if entity.HasField("alert"):
            alerts.append(_alert(entity.id, entity.alert))

    timestamp = message.header.timestamp if message.header.HasField("timestamp") else None
    return (timestamp or None), {"trips": trips, "vehicles": vehicles, "alerts": alerts}


def _json_timestamp(payload: object) -> int | None:
    if not isinstance(payload, dict):
        return None
    for key in ("timestamp", "lastUpdated", "updated"):
        value = payload.get(key)
        if isinstance(value, bool):
            continue
        if isinstance(value, int | float):
            return int(value)
        if isinstance(value, str) and value.strip():
            try:
                return int(float(value))
            except ValueError:
                try:
                    parsed = datetime.fromisoformat(value)
                except ValueError:
                    continue
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=UTC)
                return int(parsed.timestamp())
    return None


def decode_elevator_json(payload: bytes) -> tuple[int | None, dict[str, Any]]:
    try:
        decoded = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise FeedDecodeError(f"invalid elevator json payload: {error}") from error
    if not isinstance(decoded, dict | list):
        raise FeedDecodeError("elevator json payload must be an object or array")
    return _json_timestamp(decoded), {"payload": decoded}


def _route_doc(route: RouteInfo) -> dict[str, Any]:
    document: dict[str, Any] = {
        "id": route.route_id,
        "shortName": route.short_name,
        "longName": route.long_name,
    }
    if route.color is not None:
        document["color"] = route.color
    if route.text_color is not None:
        document["textColor"] = route.text_color
    return document


def _stop_doc(stop: StopInfo) -> dict[str, Any]:
    document: dict[str, Any] = {"id": stop.stop_id, "name": stop.name}
    if stop.parent_station is not None:
        document["parentStation"] = stop.parent_station
    return document


def _enrich_trip_descriptor(
    trip: dict[str, Any], index: StaticIndex
) -> None:
    static_trip: TripInfo | None = None
    trip_id = trip.get("tripId")
    if isinstance(trip_id, str):
        static_trip = index.trips.get(trip_id)
    if static_trip is not None:
        if "routeId" not in trip:
            trip["routeId"] = static_trip.route_id
        if "directionId" not in trip and static_trip.direction_id is not None:
            trip["directionId"] = static_trip.direction_id
        if static_trip.headsign:
            trip["headsign"] = static_trip.headsign
    route_id = trip.get("routeId")
    if isinstance(route_id, str) and route_id in index.routes:
        trip["route"] = _route_doc(index.routes[route_id])


def _attach_stop(document: dict[str, Any], index: StaticIndex) -> None:
    stop_id = document.get("stopId")
    if isinstance(stop_id, str) and stop_id in index.stops:
        document["stop"] = _stop_doc(index.stops[stop_id])


def _enrich_gtfs(data: dict[str, Any], index: StaticIndex) -> None:
    for trip_update in data["trips"]:
        trip = trip_update.get("trip")
        if isinstance(trip, dict):
            _enrich_trip_descriptor(trip, index)
        for stop_update in trip_update.get("stops", []):
            _attach_stop(stop_update, index)

    for vehicle in data["vehicles"]:
        trip = vehicle.get("trip")
        if isinstance(trip, dict):
            _enrich_trip_descriptor(trip, index)
        _attach_stop(vehicle, index)

    for alert in data["alerts"]:
        for selector in alert.get("informedEntities", []):
            trip = selector.get("trip")
            if isinstance(trip, dict):
                _enrich_trip_descriptor(trip, index)
            _attach_stop(selector, index)
            route_id = selector.get("routeId")
            if isinstance(route_id, str) and route_id in index.routes:
                selector["route"] = _route_doc(index.routes[route_id])


def _canonical_json(envelope: dict[str, Any]) -> str:
    return json.dumps(envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _assemble(feed: FeedSpec, feed_timestamp: int | None, data: dict[str, Any]) -> ParsedSnapshot:
    envelope = {
        "schemaVersion": SCHEMA_VERSION,
        "feed": feed.id,
        "feedTimestamp": feed_timestamp,
        "data": data,
    }
    body = _canonical_json(envelope)
    etag = "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest()
    return ParsedSnapshot(
        feed=feed.id, feed_timestamp=feed_timestamp, etag=etag, body=body
    )


def parse(
    feed: FeedSpec, payload: bytes, static_index: StaticIndex | None = None
) -> ParsedSnapshot:
    match feed.decoder:
        case DecoderKind.GTFS_RT:
            feed_timestamp, data = decode_gtfs_rt(payload)
            if static_index is not None:
                _enrich_gtfs(data, static_index)
        case DecoderKind.ELEVATOR_JSON:
            feed_timestamp, data = decode_elevator_json(payload)
        case _:
            raise FeedDecodeError(f"unsupported decoder for feed {feed.id!r}")
    return _assemble(feed, feed_timestamp, data)
