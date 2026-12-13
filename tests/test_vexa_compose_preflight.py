import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from quantum_ai.vexa_compose_preflight import (
    VexaComposePreflightError,
    parse_env_file,
    validate_authenticated_env,
    verify_authenticated_compose,
)


def valid_env():
    return {
        "BOT_AUTHENTICATED": "true",
        "QUANTUM_GOOGLE_EXPECTED_EMAIL": "mailtoprabhat72@gmail.com",
        "QUANTUM_GOOGLE_EXPECTED_SUB": "google-subject-123",
        "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION": "profile-generation-1",
        "BOT_USERDATA_S3_PATH": "userdata/quantum-ai-google-account",
        "BOT_S3_ENDPOINT": "http://storage:9000",
        "BOT_S3_BUCKET": "vexa",
        "BOT_S3_ACCESS_KEY": "quantum-userdata-access",
        "BOT_S3_SECRET_KEY": "quantum-userdata-secret",
        "MINIO_ACCESS_KEY": "storage-root-access",
        "MINIO_SECRET_KEY": "storage-root-secret",
        "MINIO_BUCKET": "vexa",
    }


def compose_config():
    env = {
        "BOT_AUTHENTICATED": "true",
        "BOT_S3_ENDPOINT": "http://storage:9000",
        "BOT_S3_BUCKET": "vexa",
        "BOT_S3_ACCESS_KEY": "quantum-userdata-access",
        "BOT_S3_SECRET_KEY": "quantum-userdata-secret",
        "BOT_USERDATA_S3_PATH": "userdata/quantum-ai-google-account",
    }
    return {
        "services": {
            "storage": {},
            "storage-init": {"environment": env},
            "meeting-api": {"environment": {"BOT_AUTHENTICATED": "true", "QUANTUM_GOOGLE_EXPECTED_EMAIL": "mailtoprabhat72@gmail.com", "QUANTUM_GOOGLE_EXPECTED_SUB": "google-subject-123", "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION": "profile-generation-1"}},
            "runtime": {},
            "gateway": {},
        }
    }


class VexaComposePreflightTests(unittest.TestCase):
    def test_parse_env_file_handles_comments_quotes_and_equals(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text(
                "# comment\nexport BOT_AUTHENTICATED=true\nBOT_S3_SECRET_KEY='a=b=c'\nEMPTY=\n",
                encoding="utf-8",
            )
            values = parse_env_file(path)
        self.assertEqual(values["BOT_AUTHENTICATED"], "true")
        self.assertEqual(values["BOT_S3_SECRET_KEY"], "a=b=c")
        self.assertEqual(values["EMPTY"], "")

    def test_valid_authenticated_storage_env_passes_without_exposing_secrets(self):
        prefix, endpoint = validate_authenticated_env(valid_env())
        self.assertEqual(prefix, "userdata/quantum-ai-google-account")
        self.assertEqual(endpoint, "http://storage:9000")

    def test_anonymous_mode_is_rejected(self):
        values = valid_env()
        values["BOT_AUTHENTICATED"] = "false"
        with self.assertRaisesRegex(VexaComposePreflightError, "must be true"):
            validate_authenticated_env(values)

    def test_unsafe_or_non_userdata_prefix_is_rejected(self):
        for prefix in ("", "../recordings", "recordings/private", "userdata/../../root"):
            values = valid_env()
            values["BOT_USERDATA_S3_PATH"] = prefix
            with self.subTest(prefix=prefix), self.assertRaises(VexaComposePreflightError):
                validate_authenticated_env(values)

    def test_non_compose_storage_endpoint_is_rejected(self):
        values = valid_env()
        values["BOT_S3_ENDPOINT"] = "http://127.0.0.1:18900"
        with self.assertRaisesRegex(VexaComposePreflightError, "private Compose storage"):
            validate_authenticated_env(values)

    def test_missing_scoped_credentials_are_rejected(self):
        values = valid_env()
        values["BOT_S3_SECRET_KEY"] = ""
        with self.assertRaisesRegex(VexaComposePreflightError, "Missing required"):
            validate_authenticated_env(values)

    def test_root_credentials_cannot_be_reused_for_userdata(self):
        values = valid_env()
        values["BOT_S3_ACCESS_KEY"] = values["MINIO_ACCESS_KEY"]
        with self.assertRaisesRegex(VexaComposePreflightError, "must be separate"):
            validate_authenticated_env(values)

    def test_placeholder_credentials_are_rejected(self):
        values = valid_env()
        values["BOT_S3_SECRET_KEY"] = "changeme"
        with self.assertRaisesRegex(VexaComposePreflightError, "placeholder"):
            validate_authenticated_env(values)

    def test_bucket_must_match_storage_bucket(self):
        values = valid_env()
        values["MINIO_BUCKET"] = "other"
        with self.assertRaisesRegex(VexaComposePreflightError, "must match"):
            validate_authenticated_env(values)

    def test_full_preflight_requires_successful_storage_init_and_running_services(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            compose_dir = root / "deploy" / "compose"
            compose_dir.mkdir(parents=True)
            (compose_dir / "docker-compose.yml").write_text(
                "storage-init:\n BOT_AUTHENTICATED BOT_USERDATA_S3_PATH BOT_S3_ACCESS_KEY BOT_S3_SECRET_KEY",
                encoding="utf-8",
            )
            env = valid_env()
            (compose_dir / ".env").write_text(
                "\n".join(f"{k}={v}" for k, v in env.items()), encoding="utf-8"
            )
            ps = [
                {"Service": "storage", "State": "running", "ExitCode": 0},
                {"Service": "storage-init", "State": "exited", "ExitCode": 0},
                {"Service": "meeting-api", "State": "running", "ExitCode": 0},
                {"Service": "runtime", "State": "running", "ExitCode": 0},
                {"Service": "gateway", "State": "running", "ExitCode": 0},
            ]
            outputs = iter([json.dumps(compose_config()), json.dumps(ps)])
            def runner(command, **kwargs):
                return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
            tag = SimpleNamespace(returncode=0, stdout="v0.12.28\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", return_value=tag):
                result = verify_authenticated_compose(root, runner=runner)
        self.assertEqual(result.revision, "v0.12.28")
        self.assertEqual(result.storage_init, "PASS")
        self.assertIn("gateway", result.running_services)

    def test_full_preflight_blocks_when_storage_init_did_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            compose_dir = root / "deploy" / "compose"
            compose_dir.mkdir(parents=True)
            (compose_dir / "docker-compose.yml").write_text(
                "storage-init: BOT_AUTHENTICATED BOT_USERDATA_S3_PATH BOT_S3_ACCESS_KEY BOT_S3_SECRET_KEY",
                encoding="utf-8",
            )
            (compose_dir / ".env").write_text(
                "\n".join(f"{k}={v}" for k, v in valid_env().items()), encoding="utf-8"
            )
            ps = [{"Service": "storage-init", "State": "exited", "ExitCode": 1}]
            outputs = iter([json.dumps(compose_config()), json.dumps(ps)])
            def runner(command, **kwargs):
                return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
            tag = SimpleNamespace(returncode=0, stdout="v0.12.28\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", return_value=tag):
                with self.assertRaisesRegex(VexaComposePreflightError, "storage-init"):
                    verify_authenticated_compose(root, runner=runner)

    def test_full_preflight_rejects_unpinned_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            compose_dir = root / "deploy" / "compose"
            compose_dir.mkdir(parents=True)
            (compose_dir / "docker-compose.yml").write_text("storage-init: BOT_AUTHENTICATED BOT_USERDATA_S3_PATH BOT_S3_ACCESS_KEY BOT_S3_SECRET_KEY", encoding="utf-8")
            (compose_dir / ".env").write_text("\n".join(f"{k}={v}" for k, v in valid_env().items()), encoding="utf-8")
            tag = SimpleNamespace(returncode=0, stdout="main\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", return_value=tag):
                with self.assertRaisesRegex(VexaComposePreflightError, "pinned exactly"):
                    verify_authenticated_compose(root)


if __name__ == "__main__":
    unittest.main()
