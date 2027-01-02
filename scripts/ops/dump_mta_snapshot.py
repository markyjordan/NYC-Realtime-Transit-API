#!/usr/bin/env python3
"""Capture live MTA realtime feed payloads into tests/fixtures/gtfs_rt/."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence
from pathlib import Path

import httpx
from api.core.config import Settings
from api.modules.ingestion.poller import (
    FEEDS,
    ApiKeyKind,
    DecoderKind,
    FeedSpec,
    require_feed,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = REPO_ROOT / "tests" / "fixtures" / "gtfs_rt"


def _extension(spec: FeedSpec) -> str:
    return ".json" if spec.decoder is DecoderKind.ELEVATOR_JSON else ".pb"


def _auth_for_feed(spec: FeedSpec, settings: Settings) -> tuple[dict[str, str], dict[str, str]]:
    headers: dict[str, str] = {}
    params: dict[str, str] = {}
    match spec.api_key:
        case ApiKeyKind.SUBWAY:
            key = settings.mta_subway_api_key
            if key is None:
                raise RuntimeError(f"MTA_SUBWAY_API_KEY is required for feed {spec.id!r}")
            headers["x-api-key"] = key.get_secret_value()
        case ApiKeyKind.BUS:
            key = settings.mta_bus_api_key
            if key is None:
                raise RuntimeError(f"MTA_BUS_API_KEY is required for feed {spec.id!r}")
            params["key"] = key.get_secret_value()
        case ApiKeyKind.NONE:
            pass
    return headers, params


async def _fetch_feed(
    client: httpx.AsyncClient,
    spec: FeedSpec,
    settings: Settings,
    timeout: float,
) -> bytes:
    headers, params = _auth_for_feed(spec, settings)
    response = await client.get(spec.url, headers=headers, params=params, timeout=timeout)
    response.raise_for_status()
    if not response.content:
        raise RuntimeError(f"feed {spec.id!r} returned an empty payload")
    return response.content


async def _dump_feeds(
    specs: Sequence[FeedSpec],
    output_dir: Path,
    settings: Settings,
    timeout: float,
) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    async with httpx.AsyncClient() as client:
        for spec in specs:
            target = output_dir / f"{spec.id}{_extension(spec)}"
            try:
                payload = await _fetch_feed(client, spec, settings, timeout)
            except (RuntimeError, httpx.HTTPError) as error:
                print(f"error: {spec.id}: {error}", file=sys.stderr)
                failures += 1
                continue
            target.write_bytes(payload)
            print(f"{spec.id} -> {target} ({len(payload)} bytes)")
    return failures


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture live MTA realtime feed payloads into fixture files.",
    )
    parser.add_argument(
        "feeds",
        nargs="*",
        help="Feed IDs to capture. Defaults to all feeds in the catalog.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory for captured payloads (default: {DEFAULT_OUTPUT_DIR}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="Per-feed HTTP timeout in seconds (default: 15.0).",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available feed IDs and exit.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.list:
        for spec in FEEDS:
            print(f"{spec.id}\t{spec.decoder.value}\t{spec.url}")
        return 0

    try:
        specs = tuple(require_feed(feed_id) for feed_id in args.feeds) if args.feeds else FEEDS
    except KeyError as error:
        print(f"error: {error.args[0]}", file=sys.stderr)
        return 2

    settings = Settings()
    failures = asyncio.run(_dump_feeds(specs, args.output_dir, settings, args.timeout))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
