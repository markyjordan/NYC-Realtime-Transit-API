#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../shared/lib.sh"

target="$(repo_root)/tools/yaak"

if command -v open >/dev/null 2>&1; then
  exec open "$target"
fi

if command -v xdg-open >/dev/null 2>&1; then
  exec xdg-open "$target"
fi

die "no supported opener found (expected 'open' or 'xdg-open')"
