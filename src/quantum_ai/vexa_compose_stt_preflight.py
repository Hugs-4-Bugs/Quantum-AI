"""Read-only verification of spawned-bot STT network configuration; live bot reachability is not inferred."""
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
        extra_network = str(runtime_env.get("DOCKER_EXTRA_NETWORK", "")).strip()
        runtime_image = str(runtime_service.get("image", "")).strip()
        expected_runtime_image = values.get("RUNTIME_IMAGE", "").strip()
        expected_extra_network = values.get("DOCKER_EXTRA_NETWORK", "").strip()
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
        raise VexaComposeSTTPreflightError("Vexa runtime is not attached to the declared primary bot network.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", extra_network):
        raise VexaComposeSTTPreflightError("DOCKER_EXTRA_NETWORK must name an explicit valid Docker network.")
    if not expected_extra_network or extra_network != expected_extra_network:
        raise VexaComposeSTTPreflightError("Rendered DOCKER_EXTRA_NETWORK differs from the explicit Compose .env value.")
    if extra_network == network_name:
        raise VexaComposeSTTPreflightError("DOCKER_EXTRA_NETWORK must differ from the Vexa primary network.")
    if not expected_runtime_image or runtime_image != expected_runtime_image or not runtime_image.startswith("quantum-ai/vexa-runtime:"):
        raise VexaComposeSTTPreflightError("Compose runtime does not select the provisioned Quantum-AI patched runtime image.")
    if extra_network not in networks:
        raise VexaComposeSTTPreflightError(
            "Whisper container is not attached to DOCKER_EXTRA_NETWORK. "
            "No network change was made; inspect the network and apply an explicit reversible attachment."
        )
    return {
        "endpoint": endpoint,
        "container": stt_container,
        "primary_network": network_name,
        "extra_network": extra_network,
        "runtime_image": runtime_image,
        "runtime_to_whisper_health_status": "not_checked",
        "spawned_bot_network_configured": "true",
        "spawned_bot_live_connectivity": "not_proven",
    }
