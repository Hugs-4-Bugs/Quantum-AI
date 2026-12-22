"""Read-only preflight for the upstream Vexa authenticated Compose deployment."""
from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from .vexa_identity import VexaGoogleIdentity


class VexaComposePreflightError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class VexaComposeStatus:
    revision: str
    userdata_prefix: str
    storage_endpoint: str
    storage_init: str
    running_services: tuple[str, ...]


def parse_env_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise VexaComposePreflightError("Vexa Compose .env file is missing.")
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        if key and re.fullmatch(r"[A-Z0-9_]+", key):
            values[key] = value
    return values


def validate_authenticated_env(values: dict[str, str]) -> tuple[str, str]:
    if values.get("BOT_AUTHENTICATED", "").lower() != "true":
        raise VexaComposePreflightError("BOT_AUTHENTICATED must be true; anonymous mode is prohibited.")
    prefix = values.get("BOT_USERDATA_S3_PATH", "").strip().strip("/")
    if not prefix or ".." in prefix or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9/_-]{2,180}", prefix):
        raise VexaComposePreflightError("BOT_USERDATA_S3_PATH must be a dedicated safe userdata prefix.")
    if not prefix.startswith("userdata/"):
        raise VexaComposePreflightError("BOT_USERDATA_S3_PATH must be below userdata/.")
    endpoint = values.get("BOT_S3_ENDPOINT", "").strip().rstrip("/")
    parsed = urlsplit(endpoint)
    if endpoint != "http://storage:9000" or parsed.scheme != "http" or parsed.hostname != "storage":
        raise VexaComposePreflightError("BOT_S3_ENDPOINT must be the private Compose storage service http://storage:9000.")
    required = ("BOT_S3_BUCKET", "BOT_S3_ACCESS_KEY", "BOT_S3_SECRET_KEY",
                "MINIO_ACCESS_KEY", "MINIO_SECRET_KEY")
    missing = [key for key in required if not values.get(key, "").strip()]
    if missing:
        raise VexaComposePreflightError("Missing required Compose storage values: " + ", ".join(missing))
    bot_access = values["BOT_S3_ACCESS_KEY"].strip()
    bot_secret = values["BOT_S3_SECRET_KEY"].strip()
    root_access = values["MINIO_ACCESS_KEY"].strip()
    root_secret = values["MINIO_SECRET_KEY"].strip()
    placeholders = {"vexa-access-key", "vexa-secret-key", "changeme", "change-me", "password"}
    if bot_access.lower() in placeholders or bot_secret.lower() in placeholders:
        raise VexaComposePreflightError("BOT_S3 credentials are still placeholder values.")
    if root_access.lower() in placeholders or root_secret.lower() in placeholders:
        raise VexaComposePreflightError("Storage root credentials are still placeholder values.")
    if bot_access == root_access or bot_secret == root_secret:
        raise VexaComposePreflightError("BOT_S3 credentials must be separate from storage root/admin credentials.")
    if values.get("BOT_S3_BUCKET") != values.get("MINIO_BUCKET", values.get("BOT_S3_BUCKET")):
        raise VexaComposePreflightError("BOT_S3_BUCKET must match the storage bucket provisioned by Compose.")
    return prefix, endpoint


def _run(command: list[str], cwd: Path, runner=subprocess.run) -> str:
    try:
        result = runner(command, cwd=str(cwd), text=True, capture_output=True, check=False, timeout=25)
    except FileNotFoundError:
        raise VexaComposePreflightError("Docker Compose is not installed.") from None
    except subprocess.TimeoutExpired:
        raise VexaComposePreflightError("Docker Compose preflight timed out.") from None
    if result.returncode != 0:
        raise VexaComposePreflightError("Docker Compose preflight failed; inspect local Docker status without sharing secrets.")
    return result.stdout


def _compose_env_map(service: dict) -> dict[str, str]:
    env = service.get("environment", {})
    if isinstance(env, dict):
        return {str(k): str(v) for k, v in env.items()}
    result = {}
    for item in env if isinstance(env, list) else []:
        if isinstance(item, str) and "=" in item:
            key, value = item.split("=", 1)
            result[key] = value
    return result




def verify_compose_storage_ready(vexa_dir: str | Path, runner=subprocess.run) -> dict[str, str]:
    """Read-only pre-provisioning check: storage is running and storage-init prefix proof passed."""
    root = Path(vexa_dir).expanduser().resolve()
    compose_dir = root / "deploy" / "compose"
    compose_file = compose_dir / "docker-compose.yml"
    if not (root / ".git").exists() or not compose_file.is_file():
        raise VexaComposePreflightError("This is not the supported Vexa Compose checkout; Vexa Lite is not supported.")
    try:
        tag = subprocess.run(
            ["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
            text=True, capture_output=True, check=False, timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        raise VexaComposePreflightError("Could not verify the pinned Vexa source revision.") from None
    if tag.returncode != 0 or tag.stdout.strip() != "v0.12.28":
        raise VexaComposePreflightError("Vexa source must be pinned exactly to v0.12.28.")
    values = parse_env_file(compose_dir / ".env")
    prefix, endpoint = validate_authenticated_env(values)
    rendered = _run(["docker", "compose", "config", "--format", "json"], compose_dir, runner)
    try:
        config = json.loads(rendered)
    except json.JSONDecodeError:
        raise VexaComposePreflightError("Docker Compose returned invalid rendered configuration.") from None
    storage_tools = (compose_dir.parent / "storage").resolve()
    try:
        storage_tools.relative_to(root)
    except ValueError:
        raise VexaComposePreflightError("Pinned storage-init source escapes the Vexa checkout.") from None
    validate_compose_security_boundary(config, approved_storage_tools_path=storage_tools)
    services = config.get("services", {})
    if "storage" not in services or "storage-init" not in services:
        raise VexaComposePreflightError("Compose storage and storage-init services are required.")
    init_env = _compose_env_map(services["storage-init"])
    for key in ("BOT_S3_ENDPOINT", "BOT_S3_BUCKET", "BOT_S3_ACCESS_KEY", "BOT_S3_SECRET_KEY", "BOT_USERDATA_S3_PATH"):
        if not init_env.get(key):
            raise VexaComposePreflightError("Rendered storage-init config is missing a required scoped credential setting.")
    ps = _run(["docker", "compose", "ps", "--all", "--format", "json"], compose_dir, runner)
    try:
        decoded = json.loads(ps)
        rows = decoded if isinstance(decoded, list) else [decoded]
    except json.JSONDecodeError:
        rows = []
        for line in ps.splitlines():
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                raise VexaComposePreflightError("Docker Compose returned invalid service status data.") from None
    by_service = {row.get("Service"): row for row in rows if row.get("Service")}
    storage = by_service.get("storage")
    init = by_service.get("storage-init")
    if not storage or str(storage.get("State", "")).lower() != "running":
        raise VexaComposePreflightError("Compose storage service is not running.")
    if not init or int(init.get("ExitCode", -1)) != 0:
        raise VexaComposePreflightError("storage-init has not completed successfully; prefix isolation is not proven.")
    return {"revision": "v0.12.28", "userdata_prefix": prefix, "storage_endpoint": endpoint, "storage_init": "PASS"}

def verify_s3_identity_receipt(vexa_dir: str | Path, runner=subprocess.run):
    """Fetch the identity receipt from the scoped userdata prefix and verify its Keychain signature."""
    from .vexa_identity import VexaIdentityError, verify_identity_receipt

    root = Path(vexa_dir).expanduser().resolve()
    compose_dir = root / "deploy" / "compose"
    values = parse_env_file(compose_dir / ".env")
    expected_email = values.get("QUANTUM_GOOGLE_EXPECTED_EMAIL", "").strip()
    expected_subject = values.get("QUANTUM_GOOGLE_EXPECTED_SUB", "").strip()
    expected_generation = values.get("QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION", "").strip()
    if not expected_email or not expected_subject or not expected_generation:
        raise VexaComposePreflightError("Same-browser Google identity and profile generation have not been provisioned in the Compose environment.")
    if expected_email.casefold() != "mailtoprabhat72@gmail.com":
        raise VexaComposePreflightError("Compose expected Google identity does not match the approved founder account.")
    try:
        host_port = int(values.get("STORAGE_HOST_PORT", "18900"))
    except ValueError:
        raise VexaComposePreflightError("STORAGE_HOST_PORT is invalid.") from None
    if not 1024 <= host_port <= 65535:
        raise VexaComposePreflightError("STORAGE_HOST_PORT is outside the allowed local port range.")
    bucket = values.get("BOT_S3_BUCKET", "").strip()
    prefix = values.get("BOT_USERDATA_S3_PATH", "").strip().strip("/")
    if not bucket or not prefix:
        raise VexaComposePreflightError("Scoped userdata bucket/prefix is not configured.")
    object_uri = f"s3://{bucket}/{prefix}/browser-data/QuantumAI/identity.json"
    env = dict(os.environ)
    env["AWS_ACCESS_KEY_ID"] = values.get("BOT_S3_ACCESS_KEY", "")
    env["AWS_SECRET_ACCESS_KEY"] = values.get("BOT_S3_SECRET_KEY", "")
    env.setdefault("AWS_DEFAULT_REGION", "us-east-1")
    try:
        result = runner(
            ["aws", "s3", "cp", object_uri, "-", "--endpoint-url", f"http://127.0.0.1:{host_port}"],
            text=True, capture_output=True, check=False, timeout=20, env=env,
        )
    except FileNotFoundError:
        raise VexaComposePreflightError("AWS CLI is required to verify the provisioned identity receipt.") from None
    except subprocess.TimeoutExpired:
        raise VexaComposePreflightError("Identity receipt retrieval timed out.") from None
    if result.returncode != 0:
        raise VexaComposePreflightError("Identity receipt could not be retrieved from the scoped userdata prefix.")
    try:
        payload = json.loads(result.stdout)
        identity = verify_identity_receipt(
            payload, expected_email=expected_email, expected_subject=expected_subject,
            expected_profile_generation=expected_generation,
        )
    except (json.JSONDecodeError, VexaIdentityError):
        raise VexaComposePreflightError("Stored Vexa Google identity receipt failed signature or OAuth verification.") from None
    return identity

def validate_compose_security_boundary(
    config: dict, *, approved_storage_tools_path: str | Path,
) -> None:
    """Fail closed on Compose settings that cross Quantum-AI's host trust boundary.

    The pinned Vexa runtime is the sole Docker orchestrator and may mount the
    Docker socket. Dynamically spawned meeting workers and every other service
    must not receive it. Published host ports must bind to loopback explicitly.
    This is a rendered-config guard, not a substitute for inspecting the live
    Docker daemon, worker create payloads, or host filesystem permissions.
    """
    if not isinstance(config, dict) or not isinstance(config.get("services"), dict):
        raise VexaComposePreflightError("Rendered Compose config has no valid services map.")
    expected_storage_source = Path(approved_storage_tools_path).expanduser().resolve()
    services = config["services"]
    docker_socket_services: set[str] = set()
    # This product is CAPTURE_ONLY and has no authorized third-party model/API
    # inference path. Empty Compose placeholders are harmless; configured
    # provider credentials or credential-file paths are not permitted.
    forbidden_inference_credentials = {
        "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL",
        "ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_OPUS_MODEL",
        "ANTHROPIC_DEFAULT_SONNET_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL",
        "OPENAI_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY",
        "CLAUDE_CODE_OAUTH_TOKEN", "HOST_CLAUDE_CREDENTIALS",
    }
    forbidden_host_fragments = (
        "/appgroup", "app-group", "keychains", "/library/keychains",
        "/.local/share/quantum-ai", "/.config/quantum-ai",
    )

    networks_definition = config.get("networks", {}) or {}
    if not isinstance(networks_definition, dict):
        raise VexaComposePreflightError("Rendered Compose top-level networks map is invalid.")
    for network_name, definition in networks_definition.items():
        if not isinstance(definition, dict):
            raise VexaComposePreflightError("Rendered Compose network definition is invalid.")
        if str(definition.get("driver", "")).strip().lower() == "host" or definition.get("external") is True:
            raise VexaComposePreflightError(
                f"Host or externally managed network requires explicit boundary review: {network_name}."
            )

    volumes_definition = config.get("volumes", {}) or {}
    if not isinstance(volumes_definition, dict):
        raise VexaComposePreflightError("Rendered Compose top-level volumes map is invalid.")
    for volume_name, definition in volumes_definition.items():
        if not isinstance(definition, dict):
            raise VexaComposePreflightError("Rendered Compose volume definition is invalid.")
        # A local-driver bind can smuggle arbitrary host paths through a named
        # volume and bypass service-level bind-source inspection.
        if definition.get("driver_opts"):
            raise VexaComposePreflightError(
                f"Custom volume driver options require explicit host-boundary review: {volume_name}."
            )

    for name, service in services.items():
        if not isinstance(service, dict):
            raise VexaComposePreflightError("Rendered Compose service definition is invalid.")
        if service.get("privileged") is True:
            raise VexaComposePreflightError(f"Privileged container is prohibited: {name}.")
        for field in ("network_mode", "pid", "ipc", "userns_mode", "uts", "cgroup", "cgroupns"):
            value = str(service.get(field, "")).strip().lower()
            if value == "host" or value.startswith(("service:", "container:")):
                raise VexaComposePreflightError(f"Host/shared {field} namespace is prohibited: {name}.")
        service_env = _compose_env_map(service)
        for key in forbidden_inference_credentials:
            value = service_env.get(key, "").strip()
            if value and not (key == "HOST_CLAUDE_CREDENTIALS" and value == "/dev/null"):
                raise VexaComposePreflightError(
                    f"Unapproved inference credential or credential-file path is prohibited in Compose: {name}."
                )
        if service.get("cap_add"):
            raise VexaComposePreflightError(f"Additional Linux capabilities are prohibited: {name}.")
        if service.get("devices"):
            raise VexaComposePreflightError(f"Host device passthrough is prohibited: {name}.")
        security_options = service.get("security_opt", []) or []
        if isinstance(security_options, str):
            security_options = [security_options]
        if any("unconfined" in str(option).lower() for option in security_options):
            raise VexaComposePreflightError(f"Unconfined container security profile is prohibited: {name}.")
        if service.get("volumes_from"):
            raise VexaComposePreflightError(f"Cross-container volume inheritance is prohibited: {name}.")

        ports = service.get("ports", []) or []
        for port in ports:
            if not isinstance(port, dict):
                raise VexaComposePreflightError(f"Unrendered published port is not accepted for {name}.")
            host_ip = str(port.get("host_ip", "")).strip()
            try:
                is_loopback = ipaddress.ip_address(host_ip).is_loopback
            except ValueError:
                is_loopback = False
            if not is_loopback:
                raise VexaComposePreflightError(
                    f"Published port for {name} must bind explicitly to a loopback address."
                )

        volumes = service.get("volumes", []) or []
        for volume in volumes:
            if isinstance(volume, dict):
                source = str(volume.get("source", ""))
                target = str(volume.get("target", ""))
                volume_type = str(volume.get("type", "volume"))
            elif isinstance(volume, str):
                parts = volume.split(":")
                source = parts[0]
                target = parts[1] if len(parts) > 1 else ""
                volume_type = "bind" if source.startswith(("/", ".", "~")) else "volume"
            else:
                raise VexaComposePreflightError(f"Unrecognized volume declaration for {name}.")
            normalized = (source + " " + target).lower()
            if any(fragment in normalized for fragment in forbidden_host_fragments):
                raise VexaComposePreflightError(f"Protected Quantum-AI host data mount is prohibited: {name}.")
            socket_mount = source == "/var/run/docker.sock" or target == "/var/run/docker.sock"
            if socket_mount:
                docker_socket_services.add(str(name))
                if name != "runtime" or source != "/var/run/docker.sock" or target != "/var/run/docker.sock":
                    raise VexaComposePreflightError("Docker socket may be mounted only into the pinned Vexa runtime orchestrator.")
            if volume_type == "bind":
                # The pinned storage-init service needs this exact checkout-local
                # read-only source directory. Suffix matching is unsafe: an
                # attacker could point another /.../deploy/storage path outside
                # the pinned checkout and still pass the old check.
                try:
                    resolved_source = Path(source).expanduser().resolve()
                except (OSError, RuntimeError):
                    raise VexaComposePreflightError(f"Bind mount source cannot be safely resolved: {name}.") from None
                approved_storage_tools = (
                    name == "storage-init"
                    and resolved_source == expected_storage_source
                    and isinstance(volume, dict)
                    and volume.get("read_only") is True
                    and target == "/vexa-storage-tools"
                )
                approved_docker_socket = (
                    name == "runtime"
                    and source == "/var/run/docker.sock"
                    and target == "/var/run/docker.sock"
                )
                # Upstream Vexa declares a /dev/null sentinel mount when no
                # optional host Claude credential file is configured. Only
                # this exact read-only sentinel is allowed; real host credential
                # paths are rejected above and by the provider-auth policy.
                approved_null_sentinel = (
                    name in {"runtime", "agent-api"}
                    and source == "/dev/null"
                    and target == "/var/lib/vexa/host-claude-credentials"
                    and isinstance(volume, dict)
                    and volume.get("read_only") is True
                )
                if not approved_storage_tools and not approved_docker_socket and not approved_null_sentinel:
                    raise VexaComposePreflightError(
                        f"Host bind mount requires explicit review and is prohibited: {name}."
                    )

    if docker_socket_services - {"runtime"}:
        raise VexaComposePreflightError("Only the Vexa runtime orchestrator may access the Docker socket.")


def verify_authenticated_compose(vexa_dir: str | Path, runner=subprocess.run) -> VexaComposeStatus:
    root = Path(vexa_dir).expanduser().resolve()
    compose_dir = root / "deploy" / "compose"
    compose_file = compose_dir / "docker-compose.yml"
    if not (root / ".git").exists() or not compose_file.is_file():
        raise VexaComposePreflightError("This is not the supported Vexa Compose checkout; Vexa Lite is not supported.")
    try:
        tag = subprocess.run(
            ["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
            text=True, capture_output=True, check=False, timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        raise VexaComposePreflightError("Could not verify the pinned Vexa source revision.") from None
    if tag.returncode != 0 or tag.stdout.strip() != "v0.12.28":
        raise VexaComposePreflightError("Vexa source must be pinned exactly to v0.12.28.")
    values = parse_env_file(compose_dir / ".env")
    prefix, endpoint = validate_authenticated_env(values)

    source = compose_file.read_text(encoding="utf-8")
    for token in ("storage-init:", "BOT_AUTHENTICATED", "BOT_USERDATA_S3_PATH",
                  "BOT_S3_ACCESS_KEY", "BOT_S3_SECRET_KEY"):
        if token not in source:
            raise VexaComposePreflightError("Pinned Compose file is missing the authenticated storage contract.")

    rendered = _run(["docker", "compose", "config", "--format", "json"], compose_dir, runner)
    try:
        config = json.loads(rendered)
    except json.JSONDecodeError:
        raise VexaComposePreflightError("Docker Compose returned invalid rendered configuration.") from None
    storage_tools = (compose_dir.parent / "storage").resolve()
    try:
        storage_tools.relative_to(root)
    except ValueError:
        raise VexaComposePreflightError("Pinned storage-init source escapes the Vexa checkout.") from None
    # Enforce the security boundary in the normal authenticated-preflight path,
    # not only the separate storage setup probe. This must run before inspecting
    # container status or allowing deployment/startup to proceed.
    validate_compose_security_boundary(config, approved_storage_tools_path=storage_tools)
    services = config.get("services", {})
    required_services = ("storage", "storage-init", "meeting-api", "runtime", "gateway")
    if any(name not in services for name in required_services):
        raise VexaComposePreflightError("Rendered Compose config is missing a required service.")
    meeting_env = _compose_env_map(services["meeting-api"])
    if meeting_env.get("BOT_AUTHENTICATED", "").lower() != "true":
        raise VexaComposePreflightError("Rendered meeting-api config does not enable authenticated mode.")
    expected_email = meeting_env.get("QUANTUM_GOOGLE_EXPECTED_EMAIL", "").strip()
    expected_subject = meeting_env.get("QUANTUM_GOOGLE_EXPECTED_SUB", "").strip()
    expected_generation = meeting_env.get("QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION", "").strip()
    if expected_email.casefold() != "mailtoprabhat72@gmail.com" or not expected_subject or not expected_generation:
        raise VexaComposePreflightError("Rendered meeting-api config is missing the approved Google identity/profile-generation binding.")
    storage_init_env = _compose_env_map(services["storage-init"])
    for key in ("BOT_S3_ENDPOINT", "BOT_S3_BUCKET", "BOT_S3_ACCESS_KEY", "BOT_S3_SECRET_KEY", "BOT_USERDATA_S3_PATH"):
        if not storage_init_env.get(key):
            raise VexaComposePreflightError("Rendered storage-init config is missing a required scoped credential setting.")

    ps = _run(["docker", "compose", "ps", "--all", "--format", "json"], compose_dir, runner)
    rows = []
    try:
        decoded = json.loads(ps)
        rows = decoded if isinstance(decoded, list) else [decoded]
    except json.JSONDecodeError:
        for line in ps.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                raise VexaComposePreflightError("Docker Compose returned invalid service status data.") from None
    by_service = {row.get("Service"): row for row in rows if row.get("Service")}
    init = by_service.get("storage-init")
    if not init or int(init.get("ExitCode", -1)) != 0:
        raise VexaComposePreflightError("storage-init has not completed successfully; prefix isolation is not proven.")
    running = []
    for name in ("storage", "meeting-api", "runtime", "gateway"):
        row = by_service.get(name)
        if not row or str(row.get("State", "")).lower() != "running":
            raise VexaComposePreflightError("Required Compose service is not running: " + name)
        running.append(name)
    return VexaComposeStatus("v0.12.28", prefix, endpoint, "PASS", tuple(running))

@dataclass(frozen=True, slots=True)
class AuthenticatedVexaRuntime:
    compose: VexaComposeStatus
    identity: VexaGoogleIdentity


def verify_authenticated_vexa_runtime(vexa_dir: str | Path, runner=subprocess.run) -> AuthenticatedVexaRuntime:
    """Require a healthy pinned Compose deployment and its Keychain-verified stored Google identity."""
    compose = verify_authenticated_compose(vexa_dir, runner=runner)
    identity = verify_s3_identity_receipt(vexa_dir, runner=runner)
    if identity.email.casefold() != "mailtoprabhat72@gmail.com" or not identity.subject:
        raise VexaComposePreflightError("Stored Vexa browser identity is not the approved Google account.")
    return AuthenticatedVexaRuntime(compose=compose, identity=identity)
