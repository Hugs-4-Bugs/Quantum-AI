from __future__ import annotations

import importlib.util
import subprocess
import unittest
from pathlib import Path



SCRIPT = Path(__file__).parents[1] / "scripts" / "patch-vexa-docker-extra-network.py"
SPEC = importlib.util.spec_from_file_location("vexa_extra_network_patcher", SCRIPT)
PATCHER = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(PATCHER)


BACKEND = '''import os
from urllib.parse import quote

class DockerBackend:
    def _req(self, method, path, **kw):
        pass

    def start(self, name, network):
        host_config = {}
        if network:
            host_config["NetworkMode"] = network
        r = self._req("POST", f"/containers/create?name={name}", json=payload)
        if r.status_code == 409:
            self._req("DELETE", f"/containers/{name}?force=true")
            r = self._req("POST", f"/containers/create?name={name}", json={})
        if r.status_code not in (200, 201):
            raise RuntimeError("create failed")
        cid = r.json().get("Id", name)

        s = self._req("POST", f"/containers/{cid}/start")
        if s.status_code not in (204, 304):
            raise RuntimeError(f"docker start {name} failed ({s.status_code}): {s.text.strip()}")
'''


COMPOSE = '''services:
  runtime:
    image: vexaai/v012-runtime:${IMAGE_TAG:-dev}
    environment:
      - DOCKER_NETWORK=${COMPOSE_PROJECT_NAME:-vexa-v012}_vexa
'''


def make_checkout(tmp_path: Path, tag: str = "v0.12.28") -> Path:
    root = tmp_path / "vexa"
    (root / "core/runtime/src/runtime_kernel").mkdir(parents=True)
    (root / "deploy/compose").mkdir(parents=True)
    (root / ".git").mkdir()
    (root / PATCHER.BACKEND).write_text(BACKEND, encoding="utf-8")
    (root / PATCHER.COMPOSE).write_text(COMPOSE, encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "fixture"], check=True)
    subprocess.run(["git", "-C", str(root), "tag", tag], check=True)
    return root


def test_patch_adds_stopped_container_network_attach_before_start_and_preserves_primary(tmp_path):
    root = make_checkout(tmp_path)
    PATCHER.apply(root)
    backend = (root / PATCHER.BACKEND).read_text(encoding="utf-8")
    compose = (root / PATCHER.COMPOSE).read_text(encoding="utf-8")
    assert 'host_config["NetworkMode"] = network' in backend
    assert 'f"/networks/{quote(extra_network, safe=\'\')}/connect"' in backend
    assert backend.index('}/connect') < backend.index('f"/containers/{quote(cid, safe=\'\')}/start"')
    assert "DOCKER_EXTRA_NETWORK=${DOCKER_EXTRA_NETWORK:-}" in compose
    assert "${RUNTIME_IMAGE:-vexaai/v012-runtime:" in compose


def test_patch_is_idempotent_and_check_only_passes_after_apply(tmp_path):
    root = make_checkout(tmp_path)
    PATCHER.apply(root)
    before = (root / PATCHER.BACKEND).read_bytes(), (root / PATCHER.COMPOSE).read_bytes()
    PATCHER.apply(root)
    PATCHER.apply(root, check_only=True)
    after = (root / PATCHER.BACKEND).read_bytes(), (root / PATCHER.COMPOSE).read_bytes()
    assert before == after


def test_wrong_upstream_tag_fails_closed(tmp_path):
    root = make_checkout(tmp_path, tag="v0.12.27")
    with unittest.TestCase().assertRaisesRegex(PATCHER.PatchError, r"pinned exactly to v0\.12\.28"):
        PATCHER.apply(root)


def test_unknown_upstream_source_is_not_blindly_rewritten(tmp_path):
    root = make_checkout(tmp_path)
    (root / PATCHER.BACKEND).write_text("class DockerBackend: pass\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "altered"], check=True)
    subprocess.run(["git", "-C", str(root), "tag", "-f", "v0.12.28"], check=True, capture_output=True)
    with unittest.TestCase().assertRaisesRegex(PATCHER.PatchError, "Expected exactly one"):
        PATCHER.apply(root)
