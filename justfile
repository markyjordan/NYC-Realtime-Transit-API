set shell := ["bash", "-euo", "pipefail", "-c"]
set positional-arguments

import 'scripts/just/setup.just'
import 'scripts/just/verify.just'
import 'scripts/just/build.just'
import 'scripts/just/release.just'
import 'scripts/just/ops.just'

# List available recipes.
list-recipes:
    @just --list
