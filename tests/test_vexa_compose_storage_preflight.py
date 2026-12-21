import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from quantum_ai.vexa_compose_preflight import (
    VexaComposePreflightError,
    verify_compose_storage_ready,
)


def env_values():
    return {
        "BOT_AUTHENTICATED": "true",
        "BOT_USERDATA_S3_PATH": "userdata/quantum-ai-google-account",
        "BOT_S3_ENDPOINT": "http://storage:9000",
        "BOT_S3_BUCKET": "vexa",
        "BOT_S3_ACCESS_KEY": "scoped-access",
        "BOT_S3_SECRET_KEY": "scoped-secret",
        "MINIO_ACCESS_KEY": "root-access",
        "MINIO_SECRET_KEY": "root-secret",
        "MINIO_BUCKET": "vexa",
    }


def config():
    scoped = {
        "BOT_S3_ENDPOINT": "http://storage:9000",
        "BOT_S3_BUCKET": "vexa",
        "BOT_S3_ACCESS_KEY": "scoped-access",
        "BOT_S3_SECRET_KEY": "scoped-secret",
        "BOT_USERDATA_S3_PATH": "userdata/quantum-ai-google-account",
    }
    return {"services": {"storage": {}, "storage-init": {"environment": scoped}}}


class VexaComposeStoragePreflightTests(unittest.TestCase):
    def test_storage_and_prefix_isolation_pass_before_login(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            compose = root / "deploy" / "compose"
            compose.mkdir(parents=True)
            (compose / "docker-compose.yml").write_text("storage:\nstorage-init: BOT_S3_ENDPOINT BOT_USERDATA_S3_PATH", encoding="utf-8")
            (compose / ".env").write_text("\n".join(f"{k}={v}" for k, v in env_values().items()), encoding="utf-8")
            ps = [
                {"Service": "storage", "State": "running", "ExitCode": 0},
                {"Service": "storage-init", "State": "exited", "ExitCode": 0},
            ]
            outputs = iter([json.dumps(config()), json.dumps(ps)])
            def runner(command, **kwargs):
                return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
            tag = SimpleNamespace(returncode=0, stdout="v0.12.28\n", stderr="")
            revision = SimpleNamespace(returncode=0, stdout="f1a62fbbdfd2c98cb162582d82c31fe8102acc89\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", side_effect=[tag, revision]):
                result = verify_compose_storage_ready(root, runner=runner)
        self.assertEqual(result["storage_init"], "PASS")
        self.assertEqual(result["userdata_prefix"], "userdata/quantum-ai-google-account")

    def test_storage_init_failure_blocks_google_login(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            compose = root / "deploy" / "compose"
            compose.mkdir(parents=True)
            (compose / "docker-compose.yml").write_text("storage:\nstorage-init: BOT_S3_ENDPOINT BOT_USERDATA_S3_PATH", encoding="utf-8")
            (compose / ".env").write_text("\n".join(f"{k}={v}" for k, v in env_values().items()), encoding="utf-8")
            ps = [
                {"Service": "storage", "State": "running", "ExitCode": 0},
                {"Service": "storage-init", "State": "exited", "ExitCode": 1},
            ]
            outputs = iter([json.dumps(config()), json.dumps(ps)])
            def runner(command, **kwargs):
                return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
            tag = SimpleNamespace(returncode=0, stdout="v0.12.28\n", stderr="")
            revision = SimpleNamespace(returncode=0, stdout="f1a62fbbdfd2c98cb162582d82c31fe8102acc89\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", side_effect=[tag, revision]):
                with self.assertRaisesRegex(VexaComposePreflightError, "prefix isolation is not proven"):
                    verify_compose_storage_ready(root, runner=runner)

    def test_storage_must_be_running(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            compose = root / "deploy" / "compose"
            compose.mkdir(parents=True)
            (compose / "docker-compose.yml").write_text("storage:\nstorage-init: BOT_S3_ENDPOINT BOT_USERDATA_S3_PATH", encoding="utf-8")
            (compose / ".env").write_text("\n".join(f"{k}={v}" for k, v in env_values().items()), encoding="utf-8")
            ps = [
                {"Service": "storage", "State": "exited", "ExitCode": 0},
                {"Service": "storage-init", "State": "exited", "ExitCode": 0},
            ]
            outputs = iter([json.dumps(config()), json.dumps(ps)])
            def runner(command, **kwargs):
                return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
            tag = SimpleNamespace(returncode=0, stdout="v0.12.28\n", stderr="")
            revision = SimpleNamespace(returncode=0, stdout="f1a62fbbdfd2c98cb162582d82c31fe8102acc89\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", side_effect=[tag, revision]):
                with self.assertRaisesRegex(VexaComposePreflightError, "storage service is not running"):
                    verify_compose_storage_ready(root, runner=runner)


if __name__ == "__main__":
    unittest.main()
