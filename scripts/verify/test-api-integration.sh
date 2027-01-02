#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

root="$(repo_root)"
integration_dir="$root/tests/integration"

if ! find "$integration_dir" -type f -name 'test_*.py' -print -quit | grep -q .; then
  log "Skipping API integration tests: no test files yet"
  exit 0
fi

cd "$root/apps/api"
require_cmd uv
exec uv run pytest -c pyproject.toml "$integration_dir"
