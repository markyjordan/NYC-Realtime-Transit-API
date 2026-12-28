#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

root="$(repo_root)"
"$root/scripts/setup/clean-web.sh"
rm -rf \
  "$root/apps/api/.pytest_cache" \
  "$root/apps/api/.ruff_cache"
log "Cleaned all build artifacts and caches"
