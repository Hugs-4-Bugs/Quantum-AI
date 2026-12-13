"""Fail-closed verification of the local Vexa -> self-hosted STT route.

This is a diagnostic only: it never starts, stops, recreates, or mutates Docker
containers, and it never reads or prints service credentials.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlparse


class VexaSTTPreflightError(RuntimeError):
    """The configured transcription path cannot be proven local and healthy."""


@dataclass(frozen=True, slots=True)
class LocalSTTStatus:
    vexa_container: str
    stt_container: str
    endpoint: str
    docker_network: str
    health_status: int


_CONTAINER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_HOST_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}$")


def _run(
    runner: Callable[..., subprocess.CompletedProcess[str]],
    args: list[str],
    *,
    timeout: float = 8.0,
) -> str:
    try:
        result = runner(
            args,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError:
        raise VexaSTTPreflightError("Docker CLI is not installed or is not on PATH.") from None
    except subprocess.TimeoutExpired:
        raise VexaSTTPreflightError("Docker preflight command timed out.") from None
    except OSError as exc:
        raise VexaSTTPreflightError(
            "Could not execute Docker preflight ({0}).".format(type(exc).__name__)
        ) from None

    if result.returncode != 0:
        # Do not include arbitrary stderr: container tooling can include sensitive
        # environment/configuration detail in diagnostic output.
        raise VexaSTTPreflightError(
            "Docker preflight failed for command '{0}' (exit {1}).".format(
                args[1] if len(args) > 1 else "docker", result.returncode
            )
        )
    return result.stdout.strip()


def _networks(
    runner: Callable[..., subprocess.CompletedProcess[str]],
    container: str,
) -> dict[str, str]:
    raw = _run(
        runner,
        ["docker", "inspect", container, "--format", "{{json .NetworkSettings.Networks}}"],
    )
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        raise VexaSTTPreflightError(
            "Docker returned invalid network metadata for container '{0}'.".format(container)
        ) from None
    if not isinstance(value, dict):
        raise VexaSTTPreflightError(
            "Docker returned invalid network metadata for container '{0}'.".format(container)
        )
    result: dict[str, str] = {}
    for name, metadata in value.items():
        if isinstance(name, str) and isinstance(metadata, dict):
            ip = metadata.get("IPAddress")
            if isinstance(ip, str) and ip:
                result[name] = ip
    return result



def verify_compose_stt(
    vexa_dir: str,
    *,
    stt_container: str | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> LocalSTTStatus:
    """Verify pinned Compose meeting-api can resolve and reach the existing local Whisper service.

    This is read-only. It expects the founder to have explicitly attached the existing Whisper
    container to the Vexa bot network; it never changes Docker networks or restarts containers.
    """
    from pathlib import Path

    command = runner or subprocess.run
    root = Path(vexa_dir).expanduser().resolve()
    compose_dir = root / "deploy" / "compose"
    if not (compose_dir / "docker-compose.yml").is_file():
        raise VexaSTTPreflightError("Pinned Vexa Compose checkout is missing.")
    try:
        tag = command(
            ["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
            check=False, capture_output=True, text=True, timeout=8,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        raise VexaSTTPreflightError("Could not verify pinned Vexa Compose source.") from None
    if tag.returncode or tag.stdout.strip() != "v0.12.28":
        raise VexaSTTPreflightError("Vexa Compose must be pinned exactly to v0.12.28.")

    stt_name = (stt_container or os.environ.get("QUANTUM_STT_CONTAINER", "vexa-lite-whisper")).strip()
    if not _CONTAINER_RE.fullmatch(stt_name):
        raise VexaSTTPreflightError("Docker STT container name contains unsupported characters.")

    config_raw = _run(command, ["docker", "compose", "-f", str(compose_dir / "docker-compose.yml"),
                                "--project-directory", str(compose_dir), "config", "--format", "json"])
    try:
        config = json.loads(config_raw)
        runtime_env = config["services"]["runtime"].get("environment", {})
        if isinstance(runtime_env, list):
            runtime_env = dict(item.split("=", 1) for item in runtime_env if isinstance(item, str) and "=" in item)
        expected_network = str(runtime_env.get("DOCKER_NETWORK", "")).strip()
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
        raise VexaSTTPreflightError("Could not resolve the Vexa bot network from Compose config.") from None
    if not expected_network or not _CONTAINER_RE.fullmatch(expected_network):
        raise VexaSTTPreflightError("Vexa Compose bot network is not configured.")

    meeting_api_id = _run(command, ["docker", "compose", "-f", str(compose_dir / "docker-compose.yml"),
                                    "--project-directory", str(compose_dir), "ps", "-q", "meeting-api"])
    if not meeting_api_id or any(ch.isspace() for ch in meeting_api_id):
        raise VexaSTTPreflightError("Running Vexa meeting-api container could not be resolved.")

    endpoint = _run(command, ["docker", "exec", meeting_api_id, "sh", "-lc",
                              'printf "%s" "\${TRANSCRIPTION_SERVICE_URL:-}"'])
    try:
        parsed = urlparse(endpoint)
        port = parsed.port
    except ValueError:
        raise VexaSTTPreflightError("Vexa Compose STT endpoint is malformed.") from None
    host = parsed.hostname or ""
    if (parsed.scheme != "http" or not host or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path not in ("", "/")
            or (port is not None and not 1 <= port <= 65535)):
        raise VexaSTTPreflightError("Vexa Compose STT endpoint must be a private HTTP service.")

    meeting_networks = _networks(command, meeting_api_id)
    stt_networks = _networks(command, stt_name)
    if expected_network not in meeting_networks or expected_network not in stt_networks:
        raise VexaSTTPreflightError(
            "Whisper is not attached to the Vexa bot network; use the approved reversible network helper."
        )
    expected_ip = stt_networks[expected_network]
    dns_script = "import socket; print(' '.join(sorted({x[4][0] for x in socket.getaddrinfo(" + repr(host) + ", None)})))"
    dns_output = _run(command, ["docker", "exec", meeting_api_id, "python3", "-c", dns_script])
    resolved = set(dns_output.split())
    if expected_ip not in resolved:
        raise VexaSTTPreflightError("Vexa Compose STT hostname does not resolve to the existing Whisper container.")

    health_url = endpoint.rstrip("/") + "/health"
    health_script = (
        "import urllib.request; r=urllib.request.urlopen(" + repr(health_url) +
        ", timeout=5); print(r.status); r.close()"
    )
    health = _run(command, ["docker", "exec", meeting_api_id, "python3", "-c", health_script], timeout=10)
    if health.strip() != "200":
        raise VexaSTTPreflightError("Local Whisper health endpoint did not return HTTP 200.")

    return LocalSTTStatus(
        vexa_container="meeting-api",
        stt_container=stt_name,
        endpoint=endpoint,
        docker_network=expected_network,
        health_status=200,
    )


def verify_local_stt(
    *,
    vexa_container: str | None = None,
    stt_container: str | None = None,
    runner: Callable[..., subprocess.CompletedProcess[str]] | None = None,
) -> LocalSTTStatus:
    """Verify effective STT URL, shared Docker network, DNS target and /health.

    Container names default to the Vexa Lite service names used by the
    self-hosted setup. Optional overrides are read from environment variables.
    This function is read-only and fails closed on every unverified condition.
    """
    command = runner or subprocess.run
    vexa_name = (vexa_container or os.environ.get("QUANTUM_VEXA_CONTAINER", "vexa-lite")).strip()
    stt_name = (stt_container or os.environ.get("QUANTUM_STT_CONTAINER", "vexa-lite-whisper")).strip()
    for name in (vexa_name, stt_name):
        if not _CONTAINER_RE.fullmatch(name):
            raise VexaSTTPreflightError("Docker container name contains unsupported characters.")

    endpoint = _run(
        command,
        [
            "docker", "exec", vexa_name, "sh", "-lc",
            'printf "%s" "${TRANSCRIPTION_SERVICE_URL:-}"',
        ],
    )
    if not endpoint:
        raise VexaSTTPreflightError(
            "Vexa has no effective TRANSCRIPTION_SERVICE_URL; transcription is not verified."
        )

    try:
        parsed = urlparse(endpoint)
        port = parsed.port
    except ValueError:
        raise VexaSTTPreflightError("Vexa TRANSCRIPTION_SERVICE_URL is malformed.") from None

    host = parsed.hostname or ""
    if (
        parsed.scheme != "http"
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
        or not _HOST_RE.fullmatch(host)
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise VexaSTTPreflightError(
            "Vexa STT endpoint must be a plain HTTP service on the private Docker network."
        )

    vexa_networks = _networks(command, vexa_name)
    stt_networks = _networks(command, stt_name)
    common = sorted(set(vexa_networks).intersection(stt_networks))
    if not common:
        raise VexaSTTPreflightError(
            "Vexa and the local STT container do not share a Docker network."
        )
    expected_ips = {stt_networks[name] for name in common}
    dns_output = _run(command, ["docker", "exec", vexa_name, "getent", "hosts", host])
    resolved_ips = set()
    for line in dns_output.splitlines():
        fields = line.split()
        if fields:
            resolved_ips.add(fields[0])
    if not expected_ips.intersection(resolved_ips):
        raise VexaSTTPreflightError(
            "Vexa STT hostname does not resolve to the configured local STT container."
        )

    health_url = endpoint.rstrip("/") + "/health"
    node_script = (
        "fetch(" + json.dumps(health_url) + ").then(async r => {"
        "const body = await r.text();"
        "process.stdout.write(String(r.status) + ' ' + body.slice(0, 64));"
        "if (!r.ok) process.exitCode = 1;"
        "}).catch(() => process.exit(1));"
    )
    health_output = _run(
        command,
        ["docker", "exec", vexa_name, "node", "-e", node_script],
        timeout=12.0,
    )
    match = re.match(r"^(\d{3})\b", health_output)
    if not match or match.group(1) != "200":
        raise VexaSTTPreflightError("Local STT health endpoint did not return HTTP 200.")

    return LocalSTTStatus(
        vexa_container=vexa_name,
        stt_container=stt_name,
        endpoint=endpoint,
        docker_network=common[0],
        health_status=200,
    )
