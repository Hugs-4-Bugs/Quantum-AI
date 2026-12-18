#!/usr/bin/env python3
"""Exercise the patched DockerBackend against a real Docker daemon and two real networks.

The spawned workload must retain the Vexa primary network, join the explicit STT network
before start, resolve the local STT service health alias, and complete an HTTP health request.
The CI workflow uses a disposable HTTP probe at that alias; it does not run a Whisper model.
The workload name is unique and only that temporary container is removed afterward, making
this safe to run against a founder-owned Docker daemon as well as an isolated CI runner.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from urllib.parse import urlsplit

from runtime_kernel.docker_backend import DockerBackend
from runtime_kernel.profiles import Runnable


def main() -> None:
    primary = os.environ["DOCKER_NETWORK"].strip()
    extra = os.environ["DOCKER_EXTRA_NETWORK"].strip()
    if not primary or not extra or primary == extra:
        raise RuntimeError("Primary and extra STT networks must be explicit and distinct.")

    endpoint = os.environ.get(
        "QUANTUM_STT_HEALTH_URL",
        "http://vexa-lite-whisper:8000/health",
    ).strip()
    parsed = urlsplit(endpoint)
    if (
        parsed.scheme != "http"
        or parsed.hostname != "vexa-lite-whisper"
        or parsed.port != 8000
        or parsed.path != "/health"
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError(
            "STT health URL must target http://vexa-lite-whisper:8000/health; "
            "hosted or unrelated endpoints are not accepted."
        )

    workload_id = "quantum-stt-connectivity-" + uuid.uuid4().hex[:12]
    container_name = "vexa-" + workload_id
    backend = DockerBackend()

    command = [
        "python",
        "-c",
        "import urllib.request; r=urllib.request.urlopen("
        + json.dumps(endpoint)
        + ", timeout=10); assert r.status == 200; print('STT_HTTP_OK')",
    ]

    try:
        backend.start(workload_id, Runnable(image="python:3.12-alpine", command=command), {})

        deadline = time.monotonic() + 45
        last_state = None
        while time.monotonic() < deadline:
            response = backend._req("GET", f"/containers/{container_name}/json")
            if response.status_code != 200:
                raise RuntimeError("DockerBackend-spawned connectivity workload disappeared.")
            inspected = response.json()
            state = inspected.get("State", {})
            last_state = state
            if state.get("Status") == "exited":
                networks = set((inspected.get("NetworkSettings") or {}).get("Networks", {}))
                missing = {primary, extra} - networks
                if missing:
                    raise RuntimeError(
                        "Spawned workload missed required networks: " + ", ".join(sorted(missing))
                    )
                if state.get("ExitCode") != 0:
                    raise RuntimeError(
                        "Spawned workload could not reach the local STT HTTP health endpoint."
                    )
                print(
                    "PASS: real DockerBackend workload retained the primary network, "
                    "joined the STT network before start, and reached the local STT HTTP health endpoint."
                )
                return
            time.sleep(0.5)

        raise RuntimeError(
            "Timed out waiting for spawned workload; last Docker state: " + repr(last_state)
        )
    finally:
        # The UUID-scoped name belongs only to this run. Never delete a pre-existing
        # deterministic name on a founder machine.
        try:
            cleanup = backend._req(
                "DELETE",
                f"/containers/{container_name}?force=true&v=true",
            )
            if cleanup.status_code not in (204, 404):
                print(
                    "WARNING: temporary connectivity container cleanup returned "
                    + str(cleanup.status_code)
                )
        except Exception as exc:
            print(
                "WARNING: temporary connectivity container cleanup failed ("
                + type(exc).__name__
                + "). Inspect Docker for "
                + container_name
                + "."
            )


if __name__ == "__main__":
    main()
