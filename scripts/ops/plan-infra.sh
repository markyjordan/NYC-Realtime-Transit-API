#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

env="$(require_tf_env "${1:-}")"
require_cmd terraform
dir="$(require_tf_config "$env")"

log "Planning Terraform for $env"
terraform -chdir="$dir" init -input=false
exec terraform -chdir="$dir" plan
