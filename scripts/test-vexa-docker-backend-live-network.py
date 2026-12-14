#!/usr/bin/env python3
"""Exercise the patched DockerBackend against a real Docker daemon and two real networks.

The spawned workload must retain the Vexa primary network, join the explicit STT network
before start, resolve the local Whisper service alias, and complete an HTTP health request.
This is an integration test; unlike the unit test it does not fake Docker's API.
"""
from __future__ import annotations

import os
import time

from runtime_kernel.docker_backend import DockerBackend
from runtime_kernel.profiles import Runnable


def main() -> None:
    primary = os.environ["DOCKER_NETWORK"].strip()
    extra = os.environ["DOCKER_EXTRA_NETWORK"].strip()
    if not primary or not extra or primary == extra:
        raise RuntimeError("CI primary and extra networks must be explicit and distinct.")

    workload_id = "quantum-stt-connectivity-ci"
    container_name = "vexa-" + workload_id
    backend = DockerBackend()
    # CI cleanup is explicit and scoped to this uniquely named test workload.
    backend._req("DELETE", f"/containers/{container_name}?force=true")

    command = [
        "python",
        "-c",
        "import urllib.request; r=urllib.request.urlopen('http://vexa-lite-whisper:8000/health', timeout=10); "
        "assert r.status == 200; print('STT_HTTP_OK')",
    ]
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
                raise RuntimeError("Spawned workload missed required networks: " + ", ".join(sorted(missing)))
            if state.get("ExitCode") != 0:
                raise RuntimeError("Spawned workload could not reach the local Whisper HTTP health endpoint.")
            print("PASS: real DockerBackend workload retained primary network, joined STT network before start, and reached local Whisper over HTTP.")
            return
        time.sleep(0.5)

    raise RuntimeError("Timed out waiting for spawned workload; last Docker state: " + repr(last_state))


if __name__ == "__main__":
    main()
