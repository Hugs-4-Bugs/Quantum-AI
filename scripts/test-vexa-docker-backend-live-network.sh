#!/usr/bin/env bash
set -euo pipefail

# Run a disposable DockerBackend workload against the founder's existing local Whisper
# container. This does not start/recreate Compose services or change persistent networks.
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VEXA_DIR="$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"
if printenv QUANTUM_VEXA_COMPOSE_DIR >/dev/null 2>&1; then
  VEXA_DIR="$(printenv QUANTUM_VEXA_COMPOSE_DIR)"
fi
STT_CONTAINER="vexa-lite-whisper"
if printenv QUANTUM_STT_CONTAINER >/dev/null 2>&1; then
  STT_CONTAINER="$(printenv QUANTUM_STT_CONTAINER)"
fi
COMPOSE_DIR="$VEXA_DIR/deploy/compose"

if [ ! -f "$COMPOSE_DIR/docker-compose.yml" ] || [ ! -f "$COMPOSE_DIR/.env" ]; then
  echo "Pinned Vexa Compose checkout or configured .env is missing." >&2
  exit 2
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker Desktop is not running." >&2
  exit 2
fi

config="$(docker compose -f "$COMPOSE_DIR/docker-compose.yml" --project-directory "$COMPOSE_DIR" config --format json)"
values="$(printf '%s' "$config" | python3 -c '
import json, sys
config = json.load(sys.stdin)
runtime = config["services"]["runtime"]
env = runtime.get("environment", {})
if isinstance(env, list):
    env = dict(item.split("=", 1) for item in env if isinstance(item, str) and "=" in item)
print("\t".join(str(env.get(key, "")).strip() for key in (
    "image", "DOCKER_NETWORK", "DOCKER_EXTRA_NETWORK"
)))
')"
IFS=$'\t' read -r RUNTIME_IMAGE PRIMARY_NETWORK EXTRA_NETWORK <<< "$values"

if [ -z "$RUNTIME_IMAGE" ] || [ -z "$PRIMARY_NETWORK" ] || [ -z "$EXTRA_NETWORK" ]; then
  echo "Compose must select a built runtime image, primary network and extra STT network." >&2
  exit 2
fi
if [ "$PRIMARY_NETWORK" = "$EXTRA_NETWORK" ]; then
  echo "Primary and extra STT networks must be distinct." >&2
  exit 2
fi
case "$EXTRA_NETWORK" in
  quantum-ai-stt|quantum-ai-stt-*) ;;
  *)
    echo "Refusing non-dedicated STT network: $EXTRA_NETWORK" >&2
    exit 2
    ;;
esac

docker image inspect "$RUNTIME_IMAGE" >/dev/null
docker network inspect "$PRIMARY_NETWORK" >/dev/null
docker network inspect "$EXTRA_NETWORK" >/dev/null

whisper_inspect="$(docker inspect "$STT_CONTAINER")"
printf '%s' "$whisper_inspect" | python3 -c '
import json, sys
container = json.load(sys.stdin)[0]
if not container["State"]["Running"]:
    raise SystemExit("Existing local Whisper container is not running.")
networks = set(container["NetworkSettings"]["Networks"])
if "vexa-lite-net" not in networks:
    raise SystemExit("Existing Whisper container lost its original vexa-lite-net attachment.")
extra = sys.argv[1]
if extra not in networks:
    raise SystemExit("Existing Whisper container is not attached to the configured STT network: " + extra)
' "$EXTRA_NETWORK"

echo "Running a disposable spawned-workload HTTP health check against $STT_CONTAINER..."
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$REPO_ROOT/scripts/test-vexa-docker-backend-live-network.py:/tmp/test-live-network.py:ro" \
  -e DOCKER_NETWORK="$PRIMARY_NETWORK" \
  -e DOCKER_EXTRA_NETWORK="$EXTRA_NETWORK" \
  --entrypoint python "$RUNTIME_IMAGE" /tmp/test-live-network.py

echo "PASS: spawned workload reached the founder's existing local Whisper health endpoint."
echo "Only the uniquely named temporary test workload was created and removed."
echo "No Compose service was started, restarted, recreated or reconfigured."
