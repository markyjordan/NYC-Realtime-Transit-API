#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

exec "$(repo_root)/scripts/verify/verify-all.sh"
