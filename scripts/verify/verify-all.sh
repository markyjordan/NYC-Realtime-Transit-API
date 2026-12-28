#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

root="$(repo_root)"
"$root/scripts/verify/lint-all.sh"
"$root/scripts/verify/test-all.sh"
"$root/scripts/build/build-web.sh"
