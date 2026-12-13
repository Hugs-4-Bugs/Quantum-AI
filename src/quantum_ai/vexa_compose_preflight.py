"""Read-only preflight for the upstream Vexa authenticated Compose deployment."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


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
    services = config.get("services", {})
    required_services = ("storage", "storage-init", "meeting-api", "runtime", "gateway")
    if any(name not in services for name in required_services):
        raise VexaComposePreflightError("Rendered Compose config is missing a required service.")
    meeting_env = _compose_env_map(services["meeting-api"])
    if meeting_env.get("BOT_AUTHENTICATED", "").lower() != "true":
        raise VexaComposePreflightError("Rendered meeting-api config does not enable authenticated mode.")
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
