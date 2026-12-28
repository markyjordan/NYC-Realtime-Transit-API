#!/usr/bin/env bash
# Shared helpers for repository scripts.

repo_root() {
  local script_dir
  script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
  (cd -- "${script_dir}/../.." && pwd)
}

log() {
  printf '==> %s\n' "$*"
}

die() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

require_cmd() {
  local name="$1"
  command -v "$name" >/dev/null 2>&1 || die "required command not found: $name"
}

require_tf_env() {
  local env="${1:-}"
  case "$env" in
    dev|staging|prod) printf '%s\n' "$env" ;;
    *) die "invalid environment '${env}': expected dev, staging, or prod" ;;
  esac
}

require_tf_config() {
  local env="$1"
  local dir
  dir="$(repo_root)/infra/terraform/envs/$env"
  [[ -d "$dir" ]] || die "missing Terraform environment directory: infra/terraform/envs/$env"
  find "$dir" -maxdepth 1 -name '*.tf' -print -quit | grep -q . ||
    die "no Terraform configuration in infra/terraform/envs/$env yet"
  printf '%s\n' "$dir"
}
