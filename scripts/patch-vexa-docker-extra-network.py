#!/usr/bin/env python3
"""Apply the pinned, fail-closed extra-network patch to Vexa v0.12.28."""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote

TAG = "v0.12.28"
BACKEND = "core/runtime/src/runtime_kernel/docker_backend.py"
COMPOSE = "deploy/compose/docker-compose.yml"
MARKER = "QUANTUM_AI_EXTRA_NETWORK_V1"


class PatchError(RuntimeError):
    pass


def _verify_tag(root: Path) -> None:
    result = subprocess.run(
        ["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
        text=True, capture_output=True, check=False, timeout=10,
    )
    if result.returncode or result.stdout.strip() != TAG:
        raise PatchError("Vexa checkout must be pinned exactly to " + TAG + ".")


def _replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise PatchError(f"Expected exactly one {label} block; found {count}. Refusing unknown upstream source.")
    return source.replace(old, new, 1)


def _atomic_write(path: Path, content: str) -> None:
    fd, temp_name = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp, path.stat().st_mode & 0o777)
        os.replace(temp, path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def apply(root: Path, check_only: bool = False) -> None:
    root = root.expanduser().resolve()
    if not (root / ".git").exists():
        raise PatchError("Vexa source directory must be a Git checkout.")
    _verify_tag(root)
    backend_path = root / BACKEND
    compose_path = root / COMPOSE
    if not backend_path.is_file() or not compose_path.is_file():
        raise PatchError("Pinned Vexa runtime backend or Compose file is missing.")

    backend = backend_path.read_text(encoding="utf-8")
    compose = compose_path.read_text(encoding="utf-8")
    backend_ok = MARKER in backend
    compose_ok = "DOCKER_EXTRA_NETWORK=${DOCKER_EXTRA_NETWORK:-}" in compose and "${RUNTIME_IMAGE:-" in compose
    if backend_ok and compose_ok:
        return
    if check_only:
        raise PatchError("The pinned Vexa extra-network/runtime-image patch is not fully applied.")

    if not backend_ok:
        if MARKER in compose:
            raise PatchError("Partial Quantum-AI patch detected; inspect the Vexa checkout before retrying.")
        old = '''        cid = r.json().get("Id", name)

        s = self._req("POST", f"/containers/{cid}/start")
        if s.status_code not in (204, 304):
            raise RuntimeError(f"docker start {name} failed ({s.status_code}): {s.text.strip()}")
'''
        new = '''        cid = r.json().get("Id", name)

        # QUANTUM_AI_EXTRA_NETWORK_V1: preserve DOCKER_NETWORK as the primary stack
        # network (meeting-api/Redis callbacks). Attach the optional STT network while
        # the container is still stopped; Docker refuses network attachment after start.
        extra_network = os.getenv("DOCKER_EXTRA_NETWORK", "").strip()
        if extra_network:
            try:
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", extra_network):
                    raise ValueError("DOCKER_EXTRA_NETWORK contains an invalid Docker network name")
                if network and extra_network == network:
                    raise ValueError("DOCKER_EXTRA_NETWORK must differ from DOCKER_NETWORK")
                attached = self._req(
                    "POST",
                    f"/networks/{quote(extra_network, safe='')}/connect",
                    json={"Container": cid},
                )
                if attached.status_code not in (200, 201):
                    raise RuntimeError(
                        f"docker network connect {extra_network} for {name} failed "
                        f"({attached.status_code}): {attached.text.strip()}"
                    )
            except Exception:
                # The container has not been started. Best-effort cleanup must never
                # hide the original attachment failure or allow an unqualified bot to run.
                try:
                    cleanup = self._req("DELETE", f"/containers/{quote(cid, safe='')}?force=true&v=true")
                    if cleanup.status_code not in (204, 404):
                        logger.error("failed to clean up unstarted workload %s after network attach failure: %s", name, cleanup.status_code)
                except Exception:
                    logger.exception("failed to clean up unstarted workload %s after network attach failure", name)
                raise

        s = self._req("POST", f"/containers/{quote(cid, safe='')}/start")
        if s.status_code not in (204, 304):
            raise RuntimeError(f"docker start {name} failed ({s.status_code}): {s.text.strip()}")
'''
        backend = _replace_once(backend, old, new, "DockerBackend create/start lifecycle")
        if "import re\n" not in backend:
            backend = _replace_once(backend, "import os\n", "import os\nimport re\n", "backend os import")
        if MARKER not in backend:
            raise PatchError("Backend patch marker missing after transformation.")

    if not compose_ok:
        old_image = "    image: vexaai/v012-runtime:${IMAGE_TAG:-dev}\n"
        new_image = "    image: ${RUNTIME_IMAGE:-vexaai/v012-runtime:${IMAGE_TAG:-dev}}\n"
        compose = _replace_once(compose, old_image, new_image, "runtime image selection")
        old_network = "      - DOCKER_NETWORK=${COMPOSE_PROJECT_NAME:-vexa-v012}_vexa\n"
        new_network = (
            old_network
            + "      # Optional second network for local STT; the spawned bot joins it before start.\n"
            + "      - DOCKER_EXTRA_NETWORK=${DOCKER_EXTRA_NETWORK:-}\n"
        )
        compose = _replace_once(compose, old_network, new_network, "runtime primary network environment")
    if not backend_ok:
        _atomic_write(backend_path, backend)
    if not compose_ok:
        _atomic_write(compose_path, compose)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vexa-dir", required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    try:
        apply(Path(args.vexa_dir), check_only=args.check_only)
    except (OSError, subprocess.SubprocessError, PatchError, ValueError) as exc:
        parser.exit(2, "FAIL: " + str(exc) + "\n")
    print("PASS: pinned Vexa DockerBackend and Compose runtime patch verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
