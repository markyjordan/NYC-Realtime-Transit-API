#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

env="$(require_tf_env "${1:-}")"
require_cmd terraform
dir="$(require_tf_config "$env")"

if [[ "$env" == "prod" ]]; then
  printf 'You are about to apply Terraform changes to prod.\n'
  read -r -p "Type 'prod' to continue: " confirmation
  [[ "$confirmation" == "prod" ]] || die "aborted"
fi

log "Applying Terraform for $env"
terraform -chdir="$dir" init -input=false
exec terraform -chdir="$dir" apply
