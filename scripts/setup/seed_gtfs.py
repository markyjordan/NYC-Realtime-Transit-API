#!/usr/bin/env python3
"""Download static NYC MTA GTFS archives locally."""

from __future__ import annotations

import argparse
import asyncio
import io
import sys
import zipfile
from collections.abc import Sequence
from pathlib import Path

import httpx
from api.modules.ingestion.gtfs_static import STATIC_SOURCES, StaticSource

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT_DIR = REPO_ROOT / ".cache" / "gtfs_static"


def _resolve_sources(source_ids: Sequence[str]) -> tuple[StaticSource, ...]:
    if not source_ids:
        return STATIC_SOURCES
    by_id = {source.id: source for source in STATIC_SOURCES}
    selected: list[StaticSource] = []
    for source_id in source_ids:
        if source_id not in by_id:
            raise KeyError(f"unknown static GTFS source: {source_id!r}")
        selected.append(by_id[source_id])
    return tuple(selected)


async def _download_source(
    client: httpx.AsyncClient,
    source: StaticSource,
    timeout: float,
) -> bytes:
    response = await client.get(source.url, timeout=timeout, follow_redirects=True)
    response.raise_for_status()
    if not response.content:
        raise RuntimeError(f"source {source.id!r} returned an empty archive")
    return response.content


def _extract_archive(payload: bytes, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        archive.extractall(destination)


async def _seed_sources(
    sources: Sequence[StaticSource],
    output_dir: Path,
    timeout: float,
    extract: bool,
) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)
    failures = 0
    async with httpx.AsyncClient() as client:
        for source in sources:
            archive_path = output_dir / f"{source.id}.zip"
            try:
                payload = await _download_source(client, source, timeout)
            except (RuntimeError, httpx.HTTPError) as error:
                print(f"error: {source.id}: {error}", file=sys.stderr)
                failures += 1
                continue
            archive_path.write_bytes(payload)
            if extract:
                try:
                    _extract_archive(payload, output_dir / source.id)
                except zipfile.BadZipFile as error:
                    print(f"error: {source.id}: invalid zip archive: {error}", file=sys.stderr)
                    failures += 1
                    continue
            print(f"{source.id} -> {archive_path} ({len(payload)} bytes)")
    return failures


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download static NYC MTA GTFS zip archives locally.",
    )
    parser.add_argument(
        "sources",
        nargs="*",
        help="Static source IDs to download. Defaults to all configured sources.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory for downloaded archives (default: {DEFAULT_OUTPUT_DIR}).",
    )
    parser.add_argument(
        "--extract",
        action="store_true",
        help="Extract each downloaded archive into a subdirectory named after its source ID.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=60.0,
        help="Per-archive HTTP timeout in seconds (default: 60.0).",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List available static GTFS source IDs and exit.",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.list:
        for source in STATIC_SOURCES:
            print(f"{source.id}\t{source.url}")
        return 0

    try:
        sources = _resolve_sources(args.sources)
    except KeyError as error:
        print(f"error: {error.args[0]}", file=sys.stderr)
        return 2

    failures = asyncio.run(_seed_sources(sources, args.output_dir, args.timeout, args.extract))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
