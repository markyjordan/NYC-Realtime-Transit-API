#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

require_cmd bun
cd "$(repo_root)/apps/developer"
log "Installing developer web dependencies"
exec bun install
