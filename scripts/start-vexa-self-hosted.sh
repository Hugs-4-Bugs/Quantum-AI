#!/usr/bin/env bash
set -euo pipefail

# Deprecated compatibility entrypoint. The previous version cloned an unpinned
# upstream checkout and immediately started a deployment. Authenticated Vexa now
# requires the pinned Compose surface and explicit storage/identity gates.
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "The automatic Vexa start script is retired for safety."
echo "It will only prepare a separate pinned v0.12.28 Compose checkout."
exec "$SCRIPT_DIR/prepare-vexa-authenticated-compose.sh"
