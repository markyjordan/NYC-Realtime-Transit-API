#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

root="$(repo_root)"
"$root/scripts/verify/test-api-unit.sh"
"$root/scripts/verify/test-api-contract.sh"
