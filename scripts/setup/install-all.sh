#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

root="$(repo_root)"
"$root/scripts/setup/install-web.sh"
"$root/scripts/setup/install-api.sh"
