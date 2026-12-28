#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

require_cmd uv
cd "$(repo_root)/apps/api"
exec uv run --no-project --with ruff ruff check .
