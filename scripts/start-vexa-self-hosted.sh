#!/usr/bin/env bash
set -euo pipefail

# Installs/runs the upstream Vexa self-hosted Docker Compose stack outside this repo.
# It never configures hosted Vexa credentials or enables paid transcription.
VEXA_DIR="${QUANTUM_VEXA_SOURCE_DIR:-$HOME/.local/share/quantum-ai/vexa}"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker CLI not found. Install Docker Desktop for Mac first: https://www.docker.com/products/docker-desktop/"
  exit 2
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon is not running. Start Docker Desktop, wait until it is ready, then rerun."
  exit 2
fi
if ! command -v git >/dev/null 2>&1 || ! command -v make >/dev/null 2>&1; then
  echo "Git and make are required. Install Xcode Command Line Tools with: xcode-select --install"
  exit 2
fi

mkdir -p "$(dirname "$VEXA_DIR")"
if [ -d "$VEXA_DIR/.git" ]; then
  echo "Using existing Vexa checkout: $VEXA_DIR"
  echo "Not pulling or overwriting it. Review/update it yourself when ready."
elif [ -e "$VEXA_DIR" ]; then
  echo "Refusing to use non-git path: $VEXA_DIR"
  exit 2
else
  git clone https://github.com/Vexa-ai/vexa.git "$VEXA_DIR"
fi

cd "$VEXA_DIR"
echo
echo "Starting upstream Vexa Docker Compose stack."
echo "IMPORTANT: make all can start the API/bot stack without a local STT unit."
echo "Do not add a Vexa hosted transcription token if the requirement is zero paid usage."
echo "Configure TRANSCRIPTION_SERVICE_URL to your own self-hosted STT endpoint before enabling transcription."
echo
make all
