# NYC Realtime Transit API (API app)

This package contains the MTA ingestion worker. The worker polls 13 realtime feeds (subway, LIRR, Metro-North, buses, service alerts, and station elevators), normalizes each payload, enriches GTFS-RT records with static schedules, and publishes canonical snapshots to Redis.

## Package layout

- `src/api/core/config.py` defines `Settings` from the environment and `.env`.
- `src/api/core/logging.py` configures structured JSON logging.
- `src/api/core/redis.py` provides `create_redis(settings)` for async Redis clients.
- `src/api/modules/ingestion/poller.py` holds the 13-feed catalog, Redis leader leases, circuit breakers, and polling loops.
- `src/api/modules/ingestion/gtfs_static.py` downloads and merges static NYC GTFS archives into an immutable index.
- `src/api/modules/ingestion/parser.py` decodes GTFS-RT Protobuf and elevator JSON payloads and joins them with the static index.
- `src/api/modules/ingestion/writer.py` computes snapshot ETags, pipelines guarded Redis writes, and runs best-effort raw payload archiving.
- `src/api/worker.py` wires the poller, parser, static store, and writer into the `worker` CLI entrypoint.
- `proto/` reserves space for `.proto` sources and `proto/generated/` stubs. Decoding currently uses `gtfs-realtime-bindings`.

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

The process logs one JSON object per line, acquires a per-feed Redis lease so only one worker polls each feed, and releases those leases while draining the publish queue on SIGINT or SIGTERM.

## Configuration

Settings load from the environment and an optional `.env` file. See `.env.example` at the repository root for a starter template.

| Variable | Default | Purpose |
| --- | --- | --- |
| `WORKER_ID` | `<hostname>-<pid>` | Lease owner prefix. Must be unique per worker. |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`. |
| `MTA_SUBWAY_API_KEY` | unset | Sent as `x-api-key` for subway, rail, alerts, and elevator feeds. |
| `MTA_BUS_API_KEY` | unset | Sent as the `key` query parameter for Bus Time feeds. |
| `CADENCE_OVERRIDES` | `{}` | JSON map of feed id to polling cadence in seconds. |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis used for leases, snapshots, metadata, and the snapshot stream. |
| `ARCHIVE_BUCKET` | unset | Optional S3-compatible bucket for raw payloads. Blank disables archiving. |
| `ARCHIVE_ENDPOINT_URL` | unset | Custom S3 endpoint, such as Cloudflare R2. Omit for AWS S3. |
| `ARCHIVE_ACCESS_KEY_ID` | unset | Required when `ARCHIVE_BUCKET` is set. |
| `ARCHIVE_SECRET_ACCESS_KEY` | unset | Required when `ARCHIVE_BUCKET` is set. |
| `ARCHIVE_REGION` | `auto` | Signing region for the archive client. |
| `ARCHIVE_PREFIX` | `raw/dev` | Key prefix. Surrounding spaces and slashes are trimmed. |

## Redis outputs

- `lock:feed:<feed>` stores a short-lived lease with a worker-scoped token.
- `snap:<feed>` stores the newest canonical snapshot JSON with a 300-second TTL.
- `meta:<feed>` stores a hash with `timestamp`, `etag`, `ingestedAt`, and `receivedAt` with a 24-hour TTL.
- `stream:snapshots` records a bounded stream entry when a strictly newer snapshot is published.

Publishing runs a Lua script that checks both the lease token and the feed timestamp watermark, so a stale or demoted worker cannot overwrite a newer snapshot. Raw payloads upload after publishing on a bounded-retry background task under `<prefix>/<feed>/<timestamp>.<pb|json>`.

## Tooling scripts

Run both scripts through the `apps/api` `uv` environment from the repository root:

```bash
# List catalog feeds or capture live payloads into tests/fixtures/gtfs_rt/
uv run --project apps/api python scripts/ops/dump_mta_snapshot.py --list
uv run --project apps/api python scripts/ops/dump_mta_snapshot.py subway-gtfs

# List static sources or download NYC GTFS zip archives into .cache/gtfs_static/
uv run --project apps/api python scripts/setup/seed_gtfs.py --list
uv run --project apps/api python scripts/setup/seed_gtfs.py subway --extract
```

## Local dependencies

Only Redis is required to run the worker or the root integration suite:

```bash
docker compose up -d redis
```

The optional MinIO service (`docker compose up -d minio minio-init`) provides a local S3-compatible target when testing raw payload archiving.

## Checks

```bash
./scripts/verify/lint-api.sh
./scripts/verify/test-api-unit.sh
./scripts/verify/test-api-integration.sh
```

Unit tests under `apps/api/tests/unit/ingestion/` run completely in-process with `fakeredis[lua]` and fake S3 clients using fixtures from `tests/fixtures/`.

Integration tests under `tests/integration/` connect to `TEST_REDIS_URL` (default `redis://localhost:6379/15`) and skip with a `docker compose` hint when Redis is unavailable.
