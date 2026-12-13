"""Read-only proof that Vexa Compose runtime can reach the existing local Whisper service."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from .vexa_compose_preflight import VexaComposePreflightError, parse_env_file


class VexaComposeSTTPreflightError(RuntimeError):
    pass


def verify_compose_stt_route(
    vexa_dir: str | Path,
    stt_container: str = "vexa-lite-whisper",
    runner=subprocess.run,
) -> dict[str, str]:
    root = Path(vexa_dir).expanduser().resolve()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", stt_container):
        raise VexaComposeSTTPreflightError("Invalid local Whisper container name.")
    compose_dir = root / "deploy" / "compose"
    if not (compose_dir / "docker-compose.yml").is_file():
        raise VexaComposeSTTPreflightError("Supported Vexa Compose checkout is missing.")
    try:
        tag = runner(
            ["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
            text=True, capture_output=True, check=False, timeout=10,
        )
    except FileNotFoundError:
        raise VexaComposeSTTPreflightError("Git is not installed.") from None
    except subprocess.TimeoutExpired:
        raise VexaComposeSTTPreflightError("Vexa source revision check timed out.") from None
    if tag.returncode != 0 or tag.stdout.strip() != "v0.12.28":
        raise VexaComposeSTTPreflightError("Vexa Compose must be pinned exactly to v0.12.28.")
    try:
        values = parse_env_file(compose_dir / ".env")
    except VexaComposePreflightError as exc:
        raise VexaComposeSTTPreflightError(str(exc)) from None
    endpoint = values.get("TRANSCRIPTION_SERVICE_URL", "").strip()
    if not endpoint:
        raise VexaComposeSTTPreflightError("TRANSCRIPTION_SERVICE_URL is not configured.")
    parsed = urlsplit(endpoint)
    if parsed.scheme != "http" or parsed.hostname != "vexa-lite-whisper":
        raise VexaComposeSTTPreflightError("STT endpoint must resolve to the existing local Whisper service; hosted endpoints are prohibited.")
    if parsed.port != 8000:
        raise VexaComposeSTTPreflightError("Local Whisper endpoint must use the verified container port 8000.")

    try:
        inspect = runner(
            ["docker", "inspect", stt_container],
            text=True, capture_output=True, check=False, timeout=15,
        )
    except FileNotFoundError:
        raise VexaComposeSTTPreflightError("Docker is not installed.") from None
    except subprocess.TimeoutExpired:
        raise VexaComposeSTTPreflightError("Docker inspect timed out.") from None
    if inspect.returncode != 0:
        raise VexaComposeSTTPreflightError("Existing local Whisper container could not be inspected.")
    try:
        containers = json.loads(inspect.stdout)
        networks = containers[0]["NetworkSettings"]["Networks"]
    except (json.JSONDecodeError, IndexError, KeyError, TypeError):
        raise VexaComposeSTTPreflightError("Docker returned invalid Whisper network metadata.") from None

    try:
        rendered = runner(
            ["docker", "compose", "config", "--format", "json"],
            cwd=str(compose_dir), text=True, capture_output=True, check=False, timeout=25,
        )
    except FileNotFoundError:
        raise VexaComposeSTTPreflightError("Docker Compose is not installed.") from None
    except subprocess.TimeoutExpired:
        raise VexaComposeSTTPreflightError("Docker Compose config timed out.") from None
    if rendered.returncode != 0:
        raise VexaComposeSTTPreflightError("Docker Compose config validation failed.")
    try:
        config = json.loads(rendered.stdout)
        runtime_service = config["services"]["runtime"]
        runtime_env = runtime_service.get("environment", {})
        if isinstance(runtime_env, list):
            runtime_env = dict(item.split("=", 1) for item in runtime_env if isinstance(item, str) and "=" in item)
        network_name = str(runtime_env.get("DOCKER_NETWORK", "")).strip()
        runtime_networks = runtime_service.get("networks", {})
        if isinstance(runtime_networks, list):
            runtime_network_names = set(runtime_networks)
        else:
            runtime_network_names = set(runtime_networks)
        declared_network = config.get("networks", {}).get("vexa", {})
        declared_name = declared_network.get("name") if isinstance(declared_network, dict) else None
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
        raise VexaComposeSTTPreflightError("Rendered Vexa runtime network configuration is invalid.") from None
    if not network_name:
        raise VexaComposeSTTPreflightError("Vexa runtime DOCKER_NETWORK is not configured.")
    if "vexa" not in runtime_network_names or declared_name != network_name:
        raise VexaComposeSTTPreflightError("Vexa runtime is not attached to the declared bot network.")
    if network_name not in networks:
        raise VexaComposeSTTPreflightError(
            "Whisper container is not attached to the Vexa Compose bot network. "
            "No network change was made; review the reversible attachment plan first."
        )

    probe = (
        "import sys,urllib.request; "
        "u=sys.argv[1].rstrip('/')+'/health'; "
        "r=urllib.request.urlopen(u,timeout=5); "
        "print(r.status); "
        "sys.exit(0 if r.status==200 else 1)"
    )
    try:
        health = runner(
            ["docker", "compose", "exec", "-T", "runtime", "python", "-c", probe, endpoint],
            cwd=str(compose_dir), text=True, capture_output=True, check=False, timeout=15,
        )
    except FileNotFoundError:
        raise VexaComposeSTTPreflightError("Docker Compose is not installed.") from None
    except subprocess.TimeoutExpired:
        raise VexaComposeSTTPreflightError("Runtime-to-Whisper health probe timed out.") from None
    if health.returncode != 0 or health.stdout.strip().splitlines()[-1:] != ["200"]:
        raise VexaComposeSTTPreflightError("Vexa runtime cannot reach the local Whisper health endpoint.")
    return {
        "endpoint": endpoint,
        "container": stt_container,
        "network": network_name,
        "health_status": "200",
    }
