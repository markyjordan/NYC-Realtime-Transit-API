# NYC Realtime Transit API — API app

This package contains the MTA ingestion worker (Step 1) that polls the 13
realtime feeds (subway, LIRR, Metro-North, buses, service alerts and station
elevators), normalizes them, optionally enriches GTFS-RT with the static
schedule, and publishes canonical snapshots to Redis.

## Run the worker

```bash
just run-worker
# or
./scripts/ops/run-worker.sh
# or from apps/api
uv run worker
# or as a module
uv run python -m api.worker
```

The process logs one JSON object per line, acquires a per-feed Redis lease so
only one worker polls each feed, and releases those leases and drains the
publish queue on SIGINT/SIGTERM.

## Configuration

Settings are read from the environment (and an optional `apps/api/.env`).

| Variable | Default | Purpose |
| --- | --- | --- |
| `WORKER_ID` | `<hostname>-<pid>` | Lease owner prefix; must be unique per worker. |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL`. |
| `MTA_SUBWAY_API_KEY` | unset | Sent as `x-api-key` for subway, rail, alerts and elevator feeds. |
| `MTA_BUS_API_KEY` | unset | Sent as the `key` query parameter for Bus Time feeds. |
| `CADENCE_OVERRIDES` | `{}` | JSON map of feed id to polling cadence in seconds. |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis used for leases, snapshots, metadata and the snapshot stream. |
| `ARCHIVE_BUCKET` | unset | Optional S3-compatible bucket for raw payloads; blank disables archiving. |
| `ARCHIVE_ENDPOINT_URL` | unset | Custom endpoint (for example Cloudflare R2); omit for AWS S3. |
| `ARCHIVE_ACCESS_KEY_ID` | unset | Required when `ARCHIVE_BUCKET` is set. |
| `ARCHIVE_SECRET_ACCESS_KEY` | unset | Required when `ARCHIVE_BUCKET` is set. |
| `ARCHIVE_REGION` | `auto` | Signing region for the archive client. |
| `ARCHIVE_PREFIX` | `raw/dev` | Key prefix; surrounding spaces and slashes are trimmed. |

## What it writes to Redis

- `lock:feed:<feed>` — short-lived lease with a worker-scoped token.
- `snap:<feed>` — newest canonical snapshot JSON (TTL 300s).
- `meta:<feed>` — hash with `timestamp`, `etag`, `ingestedAt` and `receivedAt` (TTL 24h).
- `stream:snapshots` — bounded stream appended only when a strictly newer snapshot is published.

Publishing is guarded by a Lua script that checks both the lease token and the
feed timestamp watermark, so a stale or demoted worker cannot overwrite a
newer snapshot. Raw payloads are archived after publishing on a best-effort,
bounded-retry background task under `<prefix>/<feed>/<timestamp>.<pb|json>`.

## Local dependencies

Only Redis is required to run the worker. For local development, start it with
`docker compose up -d redis`. The optional MinIO service (`docker compose up -d minio minio-init`)
is used by the archive tests.

## Checks

```bash
./scripts/verify/lint-api.sh
./scripts/verify/test-api-unit.sh
```

The Redis/MinIO-backed tests read `TEST_REDIS_URL`, `TEST_S3_ENDPOINT_URL` and
`TEST_S3_BUCKET` (and use `redis://localhost:6379/15` and
`http://localhost:9000` / `nyc-transit-test` by default); they skip with a
compose hint when those services are unavailable.
