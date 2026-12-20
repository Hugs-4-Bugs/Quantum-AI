#!/usr/bin/env bash
set -Eeuo pipefail

readonly REPO_URL="https://github.com/Vexa-ai/vexa-desktop.git"
readonly PINNED_COMMIT="1dfc9dad32ea5b5148a56df1f0eb0f04bd64d9f3"
readonly DEST="\${HOME}/.local/share/quantum-ai/vexa-desktop"

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

[[ "$(uname -s)" == "Darwin" ]] || fail "This builder is macOS-only."
for tool in git node npm cargo rustc xcode-select; do
  command -v "$tool" >/dev/null 2>&1 || fail "Missing prerequisite: $tool"
done
xcode-select -p >/dev/null 2>&1 || fail "Xcode Command Line Tools are not configured."

node_major="$(node -p 'Number(process.versions.node.split(".")[0])')"
(( node_major >= 18 )) || fail "Node.js 18 or newer is required."
rustc --version
node --version
npm --version

mkdir -p "$(dirname "$DEST")"

if [[ -e "$DEST" || -L "$DEST" ]]; then
  [[ -d "$DEST" && ! -L "$DEST" ]] || fail "Destination exists but is not a regular directory. Preserve it."
  git -C "$DEST" rev-parse --is-inside-work-tree >/dev/null 2>&1 ||
    fail "Destination exists and is not a Git checkout. Preserve it."
  remote="$(git -C "$DEST" remote get-url origin 2>/dev/null || true)"
  [[ "$remote" == "$REPO_URL" ]] || fail "Existing checkout has a different origin. Preserve it."
  head="$(git -C "$DEST" rev-parse HEAD)"
  [[ "$head" == "$PINNED_COMMIT" ]] ||
    fail "Existing checkout is not the pinned commit ($head). No changes made."
  [[ -z "$(git -C "$DEST" status --porcelain)" ]] ||
    fail "Existing checkout is dirty. Preserve local modifications; no build performed."
else
  git clone --no-checkout "$REPO_URL" "$DEST"
  git -C "$DEST" checkout --detach "$PINNED_COMMIT"
fi

actual="$(git -C "$DEST" rev-parse HEAD)"
[[ "$actual" == "$PINNED_COMMIT" ]] || fail "Pinned source verification failed."

printf '\nPinned Vexa Desktop source: %s\n' "$actual"
printf 'Source directory: %s\n' "$DEST"
printf '\nInstalling locked npm dependencies...\n'
cd "$DEST"
npm ci

printf '\nBuilding macOS Vexa Desktop app with ScreenCaptureKit enabled...\n'
npm run mac:build

printf '\nBuild outputs:\n'
find "$DEST/src-tauri/target/release/bundle" -maxdepth 4 \
  \( -name '*.dmg' -o -name '*.app' \) -print 2>/dev/null || true

printf '\nBuild finished. Review the generated app before launching it.\n'
printf 'The script did not open a meeting, request permissions, or start recording.\n'
