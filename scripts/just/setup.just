# Check that required local tools are available.
check-tools:
    @./scripts/setup/check-tools.sh

# Install developer web dependencies.
install-web:
    @./scripts/setup/install-web.sh

# Install API dependencies.
install-api:
    @./scripts/setup/install-api.sh

# Install all app dependencies.
install-all:
    @./scripts/setup/install-all.sh

# Remove developer web build artifacts and caches.
clean-web:
    @./scripts/setup/clean-web.sh

# Remove all build artifacts and caches.
clean-all:
    @./scripts/setup/clean-all.sh
