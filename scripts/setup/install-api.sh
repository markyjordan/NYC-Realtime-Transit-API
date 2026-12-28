#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

require_cmd uv
cd "$(repo_root)/apps/api"
log "Installing API dependencies"
exec uv sync
