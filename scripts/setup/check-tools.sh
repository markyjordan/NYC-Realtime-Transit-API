#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"
cd "$(repo_root)"

missing=0
for tool in just bun uv terraform gh; do
  if command -v "$tool" >/dev/null 2>&1; then
    printf 'ok       %s (%s)\n' "$tool" "$(command -v "$tool")"
  else
    printf 'missing  %s\n' "$tool" >&2
    missing=1
  fi
done

if (( missing )); then
  die "install the missing tools and re-run 'just check-tools'"
fi
