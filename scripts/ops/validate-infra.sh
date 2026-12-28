#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

env="$(require_tf_env "${1:-}")"
require_cmd terraform
dir="$(require_tf_config "$env")"

log "Validating Terraform for $env"
terraform -chdir="$dir" init -backend=false -input=false
exec terraform -chdir="$dir" validate
