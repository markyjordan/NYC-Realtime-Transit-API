#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

root="$(repo_root)"
rm -rf \
  "$root/apps/developer/dist" \
  "$root/apps/developer/.vite" \
  "$root/apps/developer/node_modules/.vite" \
  "$root/apps/developer/node_modules/.tmp"
log "Cleaned developer web build artifacts and caches"
