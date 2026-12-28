#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

root="$(repo_root)"
cd "$root/apps/api"

if ! find tests/contract -type f -name 'test_*.py' -print -quit | grep -q .; then
  log "Skipping API contract tests: no test files yet"
  exit 0
fi

require_cmd uv
exec uv run --with pytest pytest tests/contract
