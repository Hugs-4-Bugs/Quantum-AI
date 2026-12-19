"""Read-only preflight for the upstream Vexa authenticated Compose deployment."""
from __future__ import annotations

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


def _validate_runtime_secrets(values: dict[str, str]) -> dict[str, str]:
    """Reject missing, weak, default, or reused secrets before authenticated Compose starts."""
    names = (
        "DB_PASSWORD",
        "ADMIN_TOKEN",
        "INTERNAL_API_SECRET",
        "VEXA_DISPATCH_SIGNING_KEY",
        "NEXTAUTH_SECRET",
        "MINIO_ACCESS_KEY",
        "MINIO_SECRET_KEY",
        "BOT_S3_ACCESS_KEY",
        "BOT_S3_SECRET_KEY",
    )
    missing = [name for name in names if not values.get(name, "").strip()]
    if missing:
        raise VexaComposePreflightError(
            "Missing required Compose service secrets: " + ", ".join(missing)
        )

    rejected = {
        "postgres", "dev-admin-token", "vexa-internal-secret",
        "dev-dispatch-signing-key", "dev-nextauth-secret",
        "vexa-access-key", "vexa-secret-key", "changeme",
        "change-me", "password", "secret", "admin", "default",
    }
    secrets_by_name = {name: values[name].strip() for name in names}
    for name, value in secrets_by_name.items():
        if len(value) < 32 or value.casefold() in rejected:
            raise VexaComposePreflightError(
                f"{name} must be a unique, non-default secret with at least 32 characters."
            )
    normalized = [value for value in secrets_by_name.values()]
    if len(set(normalized)) != len(normalized):
        raise VexaComposePreflightError(
            "Compose service secrets must be distinct; do not reuse credentials across services."
        )
    return secrets_by_name


PINNED_VEXA_TAG = "v0.12.28"
PINNED_VEXA_SHA = "f1a62fbbdfd2c98cb162582d82c31fe8102acc89"


def _verify_pinned_vexa_source(root: Path) -> None:
    """Require both the expected annotated release tag and its immutable commit."""
    try:
        tag = subprocess.run(
            ["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
            text=True, capture_output=True, check=False, timeout=10,
        )
        revision = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            text=True, capture_output=True, check=False, timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        raise VexaComposePreflightError("Could not verify the pinned Vexa source identity.") from None
    if (
        tag.returncode != 0
        or tag.stdout.strip() != PINNED_VEXA_TAG
        or revision.returncode != 0
        or revision.stdout.strip() != PINNED_VEXA_SHA
    ):
        raise VexaComposePreflightError(
            "Vexa source must be exactly v0.12.28 at the verified release commit."
        )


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
    _verify_pinned_vexa_source(root)
    values = parse_env_file(compose_dir / ".env")
    prefix, endpoint = validate_authenticated_env(values)
    rendered = _run(["docker", "compose", "config", "--format", "json"], compose_dir, runner)
    try:
        config = json.loads(rendered)
    except json.JSONDecodeError:
        raise VexaComposePreflightError("Docker Compose returned invalid rendered configuration.") from None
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

def verify_authenticated_compose(vexa_dir: str | Path, runner=subprocess.run) -> VexaComposeStatus:
    root = Path(vexa_dir).expanduser().resolve()
    compose_dir = root / "deploy" / "compose"
    compose_file = compose_dir / "docker-compose.yml"
    if not (root / ".git").exists() or not compose_file.is_file():
        raise VexaComposePreflightError("This is not the supported Vexa Compose checkout; Vexa Lite is not supported.")
    _verify_pinned_vexa_source(root)
    values = parse_env_file(compose_dir / ".env")
    prefix, endpoint = validate_authenticated_env(values)
    secrets_by_name = _validate_runtime_secrets(values)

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
    services = config.get("services", {})
    required_services = (
        "postgres", "storage", "storage-init", "admin-api",
        "meeting-api", "runtime", "agent-api", "gateway", "terminal",
    )
    if any(name not in services for name in required_services):
        raise VexaComposePreflightError("Rendered Compose config is missing a required service.")
    meeting_env = _compose_env_map(services["meeting-api"])
    if meeting_env.get("BOT_AUTHENTICATED", "").lower() != "true":
        raise VexaComposePreflightError("Rendered meeting-api config does not enable authenticated mode.")
    postgres_env = _compose_env_map(services["postgres"])
    admin_env = _compose_env_map(services["admin-api"])
    runtime_env = _compose_env_map(services["runtime"])
    agent_env = _compose_env_map(services["agent-api"])
    gateway_env = _compose_env_map(services["gateway"])
    terminal_env = _compose_env_map(services["terminal"])
    # Validate effective rendered values, not just .env text: Compose interpolation or
    # environment overrides can otherwise silently replace the secrets the operator reviewed.
    rendered_secret_checks = (
        (postgres_env, "POSTGRES_PASSWORD", "DB_PASSWORD"),
        (admin_env, "DB_PASSWORD", "DB_PASSWORD"),
        (admin_env, "ADMIN_API_TOKEN", "ADMIN_TOKEN"),
        (admin_env, "INTERNAL_API_SECRET", "INTERNAL_API_SECRET"),
        (meeting_env, "DB_PASSWORD", "DB_PASSWORD"),
        (meeting_env, "ADMIN_TOKEN", "ADMIN_TOKEN"),
        (meeting_env, "INTERNAL_API_SECRET", "INTERNAL_API_SECRET"),
        (runtime_env, "INTERNAL_API_SECRET", "INTERNAL_API_SECRET"),
        (agent_env, "VEXA_DISPATCH_SIGNING_KEY", "VEXA_DISPATCH_SIGNING_KEY"),
        (agent_env, "VEXA_INTERNAL_API_SECRET", "INTERNAL_API_SECRET"),
        (gateway_env, "INTERNAL_API_SECRET", "INTERNAL_API_SECRET"),
        (terminal_env, "NEXTAUTH_SECRET", "NEXTAUTH_SECRET"),
        (terminal_env, "VEXA_ADMIN_API_KEY", "ADMIN_TOKEN"),
        (terminal_env, "VEXA_INTERNAL_API_SECRET", "INTERNAL_API_SECRET"),
    )
    for service_env, rendered_key, source_key in rendered_secret_checks:
        if service_env.get(rendered_key) != secrets_by_name[source_key]:
            raise VexaComposePreflightError(
                f"Rendered Compose service secret does not match the validated {source_key} value."
            )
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
