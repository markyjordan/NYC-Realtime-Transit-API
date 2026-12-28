#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

if [[ "${1:-}" == "--" ]]; then
  shift
fi

require_cmd bun
cd "$(repo_root)/apps/developer"
if (($#)); then
  exec bun run dev -- "$@"
fi
exec bun run dev
