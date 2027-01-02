# Lint the developer web app.
lint-web:
    @./scripts/verify/lint-web.sh

# Lint the API.
lint-api:
    @./scripts/verify/lint-api.sh

# Lint all apps.
lint-all:
    @./scripts/verify/lint-all.sh

# Run API unit tests.
test-api-unit:
    @./scripts/verify/test-api-unit.sh

# Run API contract tests.
test-api-contract:
    @./scripts/verify/test-api-contract.sh

# Run API integration tests.
test-api-integration:
    @./scripts/verify/test-api-integration.sh

# Run all tests.
test-all:
    @./scripts/verify/test-all.sh

# Lint and build the developer web app.
verify-web:
    @./scripts/verify/verify-web.sh

# Run the full local verification gate.
verify-all:
    @./scripts/verify/verify-all.sh

# Run the verification gate used by CI.
verify-ci:
    @./scripts/verify/verify-ci.sh
