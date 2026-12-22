#!/usr/bin/env python3
"""Exercise the patched Vexa DockerBackend from inside the built runtime image."""
from __future__ import annotations

import copy
import os

from runtime_kernel.docker_backend import DockerBackend
from runtime_kernel.profiles import Runnable


class Response:
    def __init__(self, status_code: int, payload: dict | None = None, text: str = ""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, connect_status: int = 200):
        self.connect_status = connect_status
        self.calls: list[tuple[str, str, dict]] = []

    def request(self, method: str, url: str, timeout: int = 30, **kwargs):
        path = url.split(".sock", 1)[-1]
        self.calls.append((method, path, kwargs))
        if path.startswith("/containers/create?"):
            return Response(201, {"Id": "container-123"})
        if path.startswith("/networks/") and path.endswith("/connect"):
            return Response(self.connect_status, text="network attach rejected")
        if path.startswith("/containers/container-123/start"):
            return Response(204)
        if path.startswith("/containers/container-123?"):
            return Response(204)
        raise AssertionError(f"unexpected Docker API request: {method} {path}")


def make_backend(connect_status: int = 200) -> tuple[DockerBackend, FakeSession]:
    backend = DockerBackend()
    session = FakeSession(connect_status)
    backend._session = session
    return backend, session


def assert_worker_isolation_payload(payload: dict) -> None:
    """Reject host authority and secret material in the actual worker create payload."""
    host = payload.get("HostConfig", {})
    assert host.get("Privileged") is not True, "worker must not be privileged"
    assert not host.get("Devices"), "worker must not receive host devices"
    assert not host.get("CapAdd"), "worker must not receive added Linux capabilities"
    assert str(host.get("PidMode", "")).lower() != "host", "worker must not share host PID namespace"
    assert str(host.get("IpcMode", "")).lower() != "host", "worker must not share host IPC namespace"
    assert str(host.get("NetworkMode", "")).lower() != "host", "worker must not share host network namespace"
    assert not host.get("VolumesFrom"), "worker must not inherit another container's volumes"
    security_options = host.get("SecurityOpt") or []
    if isinstance(security_options, str):
        security_options = [security_options]
    assert not any("unconfined" in str(value).lower() for value in security_options), (
        "worker must not disable its container security profile"
    )
    assert not host.get("PortBindings"), "worker must not publish host ports"

    binds = host.get("Binds") or []
    for bind in binds:
        source = str(bind).split(":", 1)[0]
        assert not source.startswith(("/", ".", "~")), "worker must not receive an absolute/relative host bind mount"
    mounts = host.get("Mounts") or []
    for mount in mounts:
        if isinstance(mount, dict):
            assert str(mount.get("Type", "")).lower() != "bind", (
                "worker must not receive any host bind mount"
            )
        else:
            assert "type=bind" not in str(mount).lower(), "worker must not receive a host bind mount"
    mount_text = " ".join(str(item) for item in [*binds, *mounts]).lower()
    forbidden_mounts = (
        "/var/run/docker.sock", "group containers", "appgroup", "keychains",
        "/.local/share/quantum-ai", "/.config/quantum-ai",
    )
    assert not any(token in mount_text for token in forbidden_mounts), (
        "worker received a Docker socket or protected host-data mount"
    )

    config = payload.get("Config", {})
    environment = config.get("Env") or payload.get("Env") or []
    env_names = {str(item).split("=", 1)[0].upper() for item in environment}
    forbidden_env = {
        "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "BOT_S3_ACCESS_KEY",
        "BOT_S3_SECRET_KEY", "MINIO_ACCESS_KEY", "MINIO_SECRET_KEY",
        "GOOGLE_CLIENT_SECRET", "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
        "HOST_CLAUDE_CREDENTIALS", "QUANTUM_AI_APP_GROUP_CONTAINER",
        "QUANTUM_DASHBOARD_VERIFICATION_KEY",
    }
    sensitive_markers = ("SECRET", "PASSWORD", "TOKEN", "API_KEY", "CREDENTIAL", "APP_GROUP", "KEYCHAIN")
    leaked = sorted(name for name in env_names if name in forbidden_env or any(m in name for m in sensitive_markers))
    assert not leaked, "worker received host/provider credential environment keys: " + ", ".join(leaked)


def assert_worker_isolation(session: FakeSession) -> None:
    """Assert the actual Docker create payload does not hand host authority to a worker."""
    create_calls = [call for call in session.calls if call[1].startswith("/containers/create?")]
    assert len(create_calls) == 1, "expected exactly one worker create request"
    assert_worker_isolation_payload(create_calls[0][2].get("json", {}))


def assert_worker_isolation_rejects_adversarial_payloads(payload: dict) -> None:
    """Exercise each worker authority check against an adversarially modified payload."""
    mutations = (
        ("privileged", lambda p: p["HostConfig"].update({"Privileged": True})),
        ("device", lambda p: p["HostConfig"].update({"Devices": ["/dev/snd:/dev/snd"]})),
        ("capability", lambda p: p["HostConfig"].update({"CapAdd": ["SYS_ADMIN"]})),
        ("host pid", lambda p: p["HostConfig"].update({"PidMode": "host"})),
        ("host ipc", lambda p: p["HostConfig"].update({"IpcMode": "host"})),
        ("host network", lambda p: p["HostConfig"].update({"NetworkMode": "host"})),
        ("volume inheritance", lambda p: p["HostConfig"].update({"VolumesFrom": ["host-secrets"]})),
        ("unconfined profile", lambda p: p["HostConfig"].update({"SecurityOpt": ["seccomp=unconfined"]})),
        ("published port", lambda p: p["HostConfig"].update({"PortBindings": {"8080/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8080"}]}})),
        ("Docker socket", lambda p: p["HostConfig"].update({"Binds": ["/var/run/docker.sock:/var/run/docker.sock"]})),
        ("arbitrary host bind", lambda p: p["HostConfig"].update({"Binds": ["/etc/shadow:/host-shadow:ro"]})),
        ("protected host mount", lambda p: p["HostConfig"].update({"Mounts": [{"Type": "bind", "Source": "/Users/founder/Library/Keychains", "Target": "/keys"}]})),
        ("provider secret", lambda p: p.setdefault("Config", {}).update({"Env": ["AWS_SECRET_ACCESS_KEY=not-a-real-secret"]})),
        ("generic credential", lambda p: p.setdefault("Config", {}).update({"Env": ["CUSTOM_PROVIDER_TOKEN=not-a-real-secret"]})),
    )
    for label, mutate in mutations:
        candidate = copy.deepcopy(payload)
        mutate(candidate)
        try:
            assert_worker_isolation_payload(candidate)
        except AssertionError:
            continue
        raise AssertionError("worker isolation accepted adversarial " + label + " payload")


def main() -> None:
    os.environ["DOCKER_NETWORK"] = "vexa-stack_bots"
    os.environ["DOCKER_EXTRA_NETWORK"] = "quantum-ai-stt"
    backend, session = make_backend()
    backend.start("meeting-1", Runnable(image="alpine", command=["true"]), {})
    paths = [call[1] for call in session.calls]
    assert paths[0].startswith("/containers/create?")
    assert paths[1] == "/networks/quantum-ai-stt/connect"
    assert paths[2] == "/containers/container-123/start"
    assert session.calls[0][2]["json"]["HostConfig"]["NetworkMode"] == "vexa-stack_bots"
    assert_worker_isolation(session)
    assert_worker_isolation_rejects_adversarial_payloads(session.calls[0][2]["json"])
    assert session.calls[1][2]["json"] == {"Container": "container-123"}

    os.environ.pop("DOCKER_EXTRA_NETWORK")
    backend, session = make_backend()
    backend.start("meeting-2", Runnable(image="alpine", command=["true"]), {})
    paths = [call[1] for call in session.calls]
    assert paths[0].startswith("/containers/create?")
    assert_worker_isolation(session)
    assert paths[1] == "/containers/container-123/start"

    os.environ["DOCKER_EXTRA_NETWORK"] = "quantum-ai-stt"
    backend, session = make_backend(connect_status=500)
    try:
        backend.start("meeting-3", Runnable(image="alpine", command=["true"]), {})
    except RuntimeError as exc:
        assert "network connect" in str(exc)
    else:
        raise AssertionError("network attach failure unexpectedly started the workload")
    paths = [call[1] for call in session.calls]
    assert any(path.startswith("/containers/container-123?force=true") for path in paths)
    assert not any(path.endswith("/start") for path in paths)

    os.environ["DOCKER_EXTRA_NETWORK"] = "bad/network"
    backend, session = make_backend()
    try:
        backend.start("meeting-4", Runnable(image="alpine", command=["true"]), {})
    except ValueError as exc:
        assert "invalid Docker network name" in str(exc)
    else:
        raise AssertionError("invalid network name was accepted")
    paths = [call[1] for call in session.calls]
    assert any(path.startswith("/containers/container-123?force=true") for path in paths)
    assert not any(path.startswith("/networks/") for path in paths)
    assert not any(path.endswith("/start") for path in paths)

    print("PASS: patched DockerBackend create/attach/start, primary network, optional path and fail-closed cleanup.")


if __name__ == "__main__":
    main()
