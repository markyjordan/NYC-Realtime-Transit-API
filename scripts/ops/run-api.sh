#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

if [[ "${1:-}" == "--" ]]; then
  shift
fi

(($#)) || die "usage: just run-api [--] <command> [args...]"

require_cmd uv
cd "$(repo_root)/apps/api"
exec uv run "$@"
