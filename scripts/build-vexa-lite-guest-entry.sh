#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PATCHER="$ROOT/scripts/patch-vexa-google-guest-entry.py"
VEXA_TAG="v0.12.28"
SOURCE_DIR="$(printenv QUANTUM_VEXA_SOURCE_DIR 2>/dev/null || true)"
BUILD_DIR="$(printenv QUANTUM_VEXA_GUEST_ENTRY_BUILD_DIR 2>/dev/null || true)"
IMAGE_TAG="vexa-lite:quantum-ai-guest-entry"

if [[ -z "$SOURCE_DIR" ]]; then
  SOURCE_DIR="$HOME/.local/share/quantum-ai/vexa"
fi
if [[ -z "$BUILD_DIR" ]]; then
  BUILD_DIR="$HOME/.local/share/quantum-ai/vexa-guest-entry-v0.12.28"
fi

for command in git docker python3 node corepack; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "ERROR: required command not found: $command" >&2
    exit 2
  fi
done

if ! docker info >/dev/null 2>&1; then
  echo "ERROR: Docker Desktop is not running." >&2
  exit 2
fi

node -e '
const parts = process.versions.node.split(".").map(Number);
if (parts[0] < 22 || (parts[0] === 22 && parts[1] < 13)) process.exit(1);
' || {
  echo "ERROR: Vexa v0.12.28 requires Node.js >=22.13." >&2
  exit 2
}

if [[ -e "$BUILD_DIR" ]]; then
  echo "ERROR: build directory already exists; refusing to overwrite it:" >&2
  echo "  $BUILD_DIR" >&2
  echo "Set QUANTUM_VEXA_GUEST_ENTRY_BUILD_DIR to a new path for a fresh build." >&2
  exit 2
fi

mkdir -p "$(dirname "$BUILD_DIR")"
echo "Creating isolated Vexa $VEXA_TAG checkout: $BUILD_DIR"
git clone --depth 1 --branch "$VEXA_TAG" --single-branch \
  https://github.com/Vexa-ai/vexa.git "$BUILD_DIR"

# Copy the current .env only as local build-checkout configuration. No running
# container, secret store, database or storage volume is changed by this step.
if [[ -f "$SOURCE_DIR/.env" ]]; then
  cp -p "$SOURCE_DIR/.env" "$BUILD_DIR/.env"
  chmod 600 "$BUILD_DIR/.env"
  echo "Copied the existing Vexa .env with owner-only permissions."
else
  echo "WARNING: no .env found at $SOURCE_DIR/.env."
  echo "The image can be built, but do not activate it until the existing config is supplied."
fi

python3 "$PATCHER" --vexa-dir "$BUILD_DIR"

cd "$BUILD_DIR"
echo
echo "Installing the Vexa join workspace dependency graph..."
corepack pnpm install --filter '@vexa/join...' --no-frozen-lockfile

echo
echo "Running the complete @vexa/join test suite..."
corepack pnpm --filter @vexa/join test
corepack pnpm --filter @vexa/join build

echo
echo "Building a separate local Vexa Lite image: $IMAGE_TAG"
docker build -f deploy/lite/Dockerfile.lite -t "$IMAGE_TAG" .

echo
echo "BUILD COMPLETE. The running vexa-lite container was NOT replaced or restarted."
echo "Existing Postgres/storage containers and volumes were NOT modified."
echo
echo "Before activation, verify the copied .env and confirm that existing sidecars"
echo "use the default names vexa-lite-postgres and vexa-lite-storage."
echo "Then, from this isolated build checkout, activate the image with:"
echo "  TAG=quantum-ai-guest-entry make -C \"$BUILD_DIR/deploy/lite\" up"
echo
echo "Activation replaces the vexa-lite application container. Do not run 'make down'"
echo "or any Docker volume-prune command as part of this patch."
