#!/usr/bin/env bash
set -euo pipefail

# Prepare a separate, pinned upstream Vexa Compose checkout.
# This script does NOT start Docker, create .env, provision credentials, migrate data,
# stop the existing Lite stack, or modify any existing Vexa checkout.
VEXA_DIR="$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"
if printenv QUANTUM_VEXA_COMPOSE_DIR >/dev/null 2>&1; then
  VEXA_DIR="$(printenv QUANTUM_VEXA_COMPOSE_DIR)"
fi
TAG="v0.12.28"
PINNED_SHA="f1a62fbbdfd2c98cb162582d82c31fe8102acc89"

if ! command -v git >/dev/null 2>&1; then
  echo "Git is required. Install Xcode Command Line Tools first."
  exit 2
fi

mkdir -p "$(dirname "$VEXA_DIR")"
if [ -d "$VEXA_DIR/.git" ]; then
  actual="$(git -C "$VEXA_DIR" describe --tags --exact-match HEAD 2>/dev/null || true)"
  if [ "$actual" != "$TAG" ]; then
    if [ -z "$actual" ]; then actual="untagged"; fi
    echo "Refusing existing checkout at $VEXA_DIR: expected exact tag $TAG, found $actual."
    echo "No pull, reset, checkout, or overwrite was performed."
    exit 2
  fi
  echo "Using existing pinned Vexa checkout: $VEXA_DIR"
elif [ -e "$VEXA_DIR" ]; then
  echo "Refusing non-Git path: $VEXA_DIR"
  exit 2
else
  git clone --depth 1 --branch "$TAG" https://github.com/Vexa-ai/vexa.git "$VEXA_DIR"
fi

actual="$(git -C "$VEXA_DIR" describe --tags --exact-match HEAD 2>/dev/null || true)"
actual_sha="$(git -C "$VEXA_DIR" rev-parse HEAD 2>/dev/null || true)"
if [ "$actual" != "$TAG" ] || [ "$actual_sha" != "$PINNED_SHA" ]; then
  echo "Pinned Vexa revision check failed. Expected $TAG at $PINNED_SHA; found $actual at $actual_sha."
  exit 2
fi

if ! grep -q 'SURFACE ?= compose' "$VEXA_DIR/Makefile"; then
  echo "Pinned checkout does not expose the expected Compose default. Refusing."
  exit 2
fi

echo
echo "PASS: prepared separate Vexa $TAG Compose source at:"
echo "$VEXA_DIR"
echo
echo "NOT STARTED: no Docker containers, networks, volumes, .env files or credentials were changed."
echo "Next code milestone: configure BOT_AUTHENTICATED and dedicated prefix-scoped BOT_S3 credentials,"
echo "validate storage-init policy, then provision the Google profile through the human make login flow."
echo "Do not use the old Lite guest-entry overlay."
