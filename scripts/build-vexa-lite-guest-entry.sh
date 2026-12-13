#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PATCHER="$ROOT/scripts/patch-vexa-google-guest-entry.py"
VEXA_TAG="v0.12.28"
BASE_IMAGE="vexaai/vexa-lite@sha256:9eebb534fdab4079baf11af678968ac8d9679e20ce48db206bcf5a62b85eb538"
SOURCE_DIR="${QUANTUM_VEXA_SOURCE_DIR:-$HOME/.local/share/quantum-ai/vexa}"
BUILD_DIR="${QUANTUM_VEXA_GUEST_ENTRY_BUILD_DIR:-$HOME/.local/share/quantum-ai/vexa-guest-entry-v0.12.28}"
IMAGE_TAG="vexa-lite:quantum-ai-guest-entry"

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

ACTIVE_IMAGE_ID="$(docker inspect vexa-lite --format '{{.Image}}' 2>/dev/null || true)"
if [[ -z "$ACTIVE_IMAGE_ID" ]]; then
  echo "ERROR: running container 'vexa-lite' was not found." >&2
  exit 2
fi

BASE_IMAGE_ID="$(docker image inspect "$BASE_IMAGE" --format '{{.Id}}' 2>/dev/null || true)"
if [[ -z "$BASE_IMAGE_ID" ]]; then
  echo "ERROR: exact Vexa v0.12.28 base image is not present locally:" >&2
  echo "  $BASE_IMAGE" >&2
  echo "The build will not pull or substitute a different image. Inspect the running container first." >&2
  exit 2
fi

if [[ "$ACTIVE_IMAGE_ID" != "$BASE_IMAGE_ID" ]]; then
  echo "ERROR: running vexa-lite image does not match the pinned Vexa v0.12.28 base." >&2
  echo "  running image ID: $ACTIVE_IMAGE_ID" >&2
  echo "  pinned image ID:  $BASE_IMAGE_ID" >&2
  echo "Refusing to build an overlay against a different base image." >&2
  exit 2
fi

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

# Copy only the existing deployment config into the isolated build checkout.
# The running container, its config, volumes and secret store are not changed.
if [[ -f "$SOURCE_DIR/.env" ]]; then
  cp -p "$SOURCE_DIR/.env" "$BUILD_DIR/.env"
  chmod 600 "$BUILD_DIR/.env"
  echo "Copied the existing Vexa .env with owner-only permissions."
else
  echo "WARNING: no .env found at $SOURCE_DIR/.env."
  echo "The image can be built, but do not activate it until the existing config is supplied."
fi

python3 "$PATCHER" --vexa-dir "$BUILD_DIR"
python3 -m py_compile "$PATCHER"

cd "$BUILD_DIR"
echo
echo "Installing only the @vexa/join workspace dependency graph..."
corepack pnpm install --filter '@vexa/join...' --no-frozen-lockfile

echo
echo "Running the complete @vexa/join test suite..."
corepack pnpm --filter @vexa/join test
corepack pnpm --filter @vexa/join build
if [[ ! -s "core/meetings/modules/join/dist/index.js" ]]; then
  echo "ERROR: @vexa/join build did not produce dist/index.js." >&2
  exit 2
fi
git diff --check

echo
echo "Preparing a minimal Docker build context (Dockerfile + compiled join module only)..."
OVERLAY_CONTEXT="$BUILD_DIR/.quantum-ai-overlay-context"
mkdir -p "$OVERLAY_CONTEXT/core/meetings/modules/join"
cp -R core/meetings/modules/join/dist "$OVERLAY_CONTEXT/core/meetings/modules/join/"
cp deploy/lite/Dockerfile.quantum-ai-guest-entry "$OVERLAY_CONTEXT/Dockerfile"

echo
echo "Building a thin overlay on the exact image already running on this Mac:"
echo "  base:  $BASE_IMAGE"
echo "  image: $IMAGE_TAG"
echo "  context: compiled @vexa/join only (no .env, source tree or .git)"
docker build -f "$OVERLAY_CONTEXT/Dockerfile" -t "$IMAGE_TAG" "$OVERLAY_CONTEXT"

echo
echo "BUILD COMPLETE. The running vexa-lite container was NOT replaced or restarted."
echo "No optional non-Google-Meet model cache is downloaded by this overlay build."
echo "Existing Postgres/storage containers and volumes were NOT modified."
echo
echo "Before activation, verify the copied .env and sidecar names/ports against:"
echo "  docker inspect vexa-lite --format '{{.Image}}'  # image ID only; no environment values"
echo "  docker ps --format 'table {{.Names}}\\t{{.Image}}\\t{{.Ports}}'"
echo
echo "After verifying that the existing sidecars match vexa-lite-postgres and"
echo "vexa-lite-storage, activate with:"
echo "  TAG=quantum-ai-guest-entry make -C \"$BUILD_DIR/deploy/lite\" up"
echo
echo "Activation replaces only the vexa-lite application container and reuses"
echo "the existing named Postgres/storage sidecars when their names match."
echo "Do not run 'make down', 'docker volume prune', or delete any volumes."
