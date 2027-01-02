# Start the developer web dev server.
run-web-dev *args:
    @./scripts/ops/run-web-dev.sh "$@"

# Start the developer web preview server.
run-web-preview *args:
    @./scripts/ops/run-web-preview.sh "$@"

# Start the API dev server.
run-api-dev:
    @./scripts/ops/run-api-dev.sh

# Run a command inside the apps/api uv environment.
run-api *args:
    @./scripts/ops/run-api.sh "$@"

# Start the ingestion worker.
run-worker:
    @./scripts/ops/run-worker.sh

# Format Terraform files.
fmt-infra:
    @./scripts/ops/fmt-infra.sh

# Validate Terraform for an environment (dev, staging, prod).
validate-infra env:
    @./scripts/ops/validate-infra.sh "$1"

# Plan Terraform changes for an environment (dev, staging, prod).
plan-infra env:
    @./scripts/ops/plan-infra.sh "$1"

# Apply Terraform changes for an environment (dev, staging, prod).
apply-infra env:
    @./scripts/ops/apply-infra.sh "$1"

# Open the Yaak API collection folder.
open-tools-yaak:
    @./scripts/tools/open-yaak.sh
