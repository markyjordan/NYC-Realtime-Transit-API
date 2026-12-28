#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

require_cmd uv
cd "$(repo_root)/apps/api"

if [[ -f src/api/__main__.py ]]; then
  exec uv run python -m api
fi

if grep -Eq '^def main\(' src/api/__init__.py 2>/dev/null; then
  exec uv run api
fi

die "apps/api has no runnable entrypoint yet; add one or use 'just run-api -- <command>'"
