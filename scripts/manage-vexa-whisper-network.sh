#!/usr/bin/env bash
set -euo pipefail

# Reversible network attachment only. Does not restart/recreate the Whisper container
# or touch its volumes. Explicit approval is required for both directions.
VEXA_DIR="$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"
if printenv QUANTUM_VEXA_COMPOSE_DIR >/dev/null 2>&1; then
  VEXA_DIR="$(printenv QUANTUM_VEXA_COMPOSE_DIR)"
fi
STT_CONTAINER="vexa-lite-whisper"
if printenv QUANTUM_STT_CONTAINER >/dev/null 2>&1; then
  STT_CONTAINER="$(printenv QUANTUM_STT_CONTAINER)"
fi
MODE="attach"
if [ "$#" -gt 0 ] && [ "$1" = "--rollback" ]; then MODE="rollback"; fi

case "$STT_CONTAINER" in
  *[!a-zA-Z0-9_.-]*|"")
    echo "Invalid Whisper container name." >&2
    exit 2
    ;;
esac

COMPOSE_DIR="$VEXA_DIR/deploy/compose"
if [ ! -f "$COMPOSE_DIR/docker-compose.yml" ] || [ ! -f "$COMPOSE_DIR/.env" ]; then
  echo "Pinned Vexa Compose checkout or .env is missing." >&2
  exit 2
fi
actual="$(git -C "$VEXA_DIR" describe --tags --exact-match HEAD 2>/dev/null || true)"
if [ "$actual" != "v0.12.28" ]; then
  echo "Refusing unpinned Vexa checkout; expected v0.12.28." >&2
  exit 2
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker Desktop is not running." >&2
  exit 2
fi

network="$(docker compose -f "$COMPOSE_DIR/docker-compose.yml" --project-directory "$COMPOSE_DIR" config --format json | python3 -c 'import json,sys; c=json.load(sys.stdin); e=c["services"]["runtime"].get("environment",{}); e=dict(x.split("=",1) for x in e if isinstance(x,str) and "=" in x) if isinstance(e,list) else e; print(e.get("DOCKER_EXTRA_NETWORK",""))')"
primary="$(docker compose -f "$COMPOSE_DIR/docker-compose.yml" --project-directory "$COMPOSE_DIR" config --format json | python3 -c 'import json,sys; c=json.load(sys.stdin); e=c["services"]["runtime"].get("environment",{}); e=dict(x.split("=",1) for x in e if isinstance(x,str) and "=" in x) if isinstance(e,list) else e; print(e.get("DOCKER_NETWORK",""))')"
case "$network" in
  quantum-ai-stt|quantum-ai-stt-*) ;;
  *)
    echo "Refusing non-dedicated STT network; expected quantum-ai-stt or a quantum-ai-stt-* network." >&2
    exit 2
    ;;
esac
if [ -z "$primary" ] || [ "$network" = "$primary" ]; then
  echo "DOCKER_EXTRA_NETWORK must be explicit and distinct from DOCKER_NETWORK." >&2
  exit 2
fi
docker network inspect "$network" >/dev/null

inspect="$(docker inspect "$STT_CONTAINER" 2>/dev/null)" || {
  echo "Existing Whisper container was not found: $STT_CONTAINER" >&2
  exit 2
}
state="$(printf '%s' "$inspect" | python3 -c 'import json,sys; print("running" if json.load(sys.stdin)[0]["State"]["Running"] else "stopped")')"
if [ "$state" != "running" ]; then
  echo "Existing Whisper container must already be running; no restart was attempted." >&2
  exit 2
fi
networks="$(printf '%s' "$inspect" | python3 -c 'import json,sys; print(" ".join(json.load(sys.stdin)[0]["NetworkSettings"]["Networks"].keys()))')"
case " $networks " in
  *" vexa-lite-net "*) ;;
  *)
    echo "Refusing: the existing Whisper container is not attached to its original vexa-lite-net network." >&2
    exit 2
    ;;
esac

case "$MODE" in
  attach)
    if [ "$(printenv QUANTUM_APPROVE_STT_NETWORK_CONNECT 2>/dev/null || true)" != "YES" ]; then
      echo "No change made. To approve this reversible network attachment, set QUANTUM_APPROVE_STT_NETWORK_CONNECT=YES and rerun."
      echo "Target dedicated STT network: $network"
      exit 3
    fi
    case " $networks " in
      *" $network "*) echo "PASS: Whisper is already attached to $network"; exit 0 ;;
    esac
    docker network connect "$network" "$STT_CONTAINER"
    ;;
  rollback)
    if [ "$(printenv QUANTUM_APPROVE_STT_NETWORK_DISCONNECT 2>/dev/null || true)" != "YES" ]; then
      echo "No change made. To approve rollback, set QUANTUM_APPROVE_STT_NETWORK_DISCONNECT=YES and rerun --rollback."
      exit 3
    fi
    case " $networks " in
      *" $network "*) docker network disconnect "$network" "$STT_CONTAINER" ;;
      *) echo "PASS: Whisper is not attached to $network"; exit 0 ;;
    esac
    ;;
esac

after="$(docker inspect "$STT_CONTAINER" | python3 -c 'import json,sys; print(" ".join(json.load(sys.stdin)[0]["NetworkSettings"]["Networks"].keys()))')"
case "$MODE" in
  attach)
    case " $after " in *" $network "*) echo "PASS: Whisper attached to dedicated STT network $network; original vexa-lite-net preserved" ;; *) echo "FAIL: network attachment could not be verified" >&2; exit 2 ;; esac
    ;;
  rollback)
    case " $after " in *" $network "*) echo "FAIL: rollback did not detach $network" >&2; exit 2 ;; *) echo "PASS: detached dedicated STT network $network; original vexa-lite-net preserved" ;; esac
    ;;
esac
