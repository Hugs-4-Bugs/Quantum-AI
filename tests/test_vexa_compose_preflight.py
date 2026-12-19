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
    _validate_runtime_secrets,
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
        "BOT_S3_ACCESS_KEY": "bot-scoped-access-" + "a" * 32,
        "BOT_S3_SECRET_KEY": "bot-scoped-secret-" + "b" * 32,
        "MINIO_ACCESS_KEY": "storage-root-access-" + "c" * 32,
        "MINIO_SECRET_KEY": "storage-root-secret-" + "d" * 32,
        "MINIO_BUCKET": "vexa",
        "DB_PASSWORD": "database-password-" + "e" * 32,
        "ADMIN_TOKEN": "meeting-admin-token-" + "f" * 32,
        "INTERNAL_API_SECRET": "runtime-internal-secret-" + "g" * 32,
        "VEXA_DISPATCH_SIGNING_KEY": "agent-dispatch-signing-" + "h" * 32,
        "NEXTAUTH_SECRET": "terminal-nextauth-secret-" + "i" * 32,
    }


def compose_config():
    values = valid_env()
    storage_env = {
        key: values[key]
        for key in (
            "BOT_S3_ENDPOINT", "BOT_S3_BUCKET", "BOT_S3_ACCESS_KEY",
            "BOT_S3_SECRET_KEY", "BOT_USERDATA_S3_PATH",
        )
    }
    meeting_env = {
        "BOT_AUTHENTICATED": "true",
        "DB_PASSWORD": values["DB_PASSWORD"],
        "ADMIN_TOKEN": values["ADMIN_TOKEN"],
        "INTERNAL_API_SECRET": values["INTERNAL_API_SECRET"],
        "QUANTUM_GOOGLE_EXPECTED_EMAIL": "mailtoprabhat72@gmail.com",
        "QUANTUM_GOOGLE_EXPECTED_SUB": "google-subject-123",
        "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION": "profile-generation-1",
    }
    internal = values["INTERNAL_API_SECRET"]
    return {
        "services": {
            "postgres": {"environment": {"POSTGRES_PASSWORD": values["DB_PASSWORD"]}},
            "storage": {},
            "storage-init": {"environment": storage_env},
            "admin-api": {"environment": {
                "DB_PASSWORD": values["DB_PASSWORD"],
                "ADMIN_API_TOKEN": values["ADMIN_TOKEN"],
                "INTERNAL_API_SECRET": internal,
            }},
            "meeting-api": {"environment": meeting_env},
            "runtime": {"environment": {"INTERNAL_API_SECRET": internal}},
            "agent-api": {"environment": {
                "VEXA_DISPATCH_SIGNING_KEY": values["VEXA_DISPATCH_SIGNING_KEY"],
                "VEXA_INTERNAL_API_SECRET": internal,
            }},
            "gateway": {"environment": {"INTERNAL_API_SECRET": internal}},
            "terminal": {"environment": {
                "NEXTAUTH_SECRET": values["NEXTAUTH_SECRET"],
                "VEXA_ADMIN_API_KEY": values["ADMIN_TOKEN"],
                "VEXA_INTERNAL_API_SECRET": internal,
            }},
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

    def test_runtime_secret_policy_rejects_missing_default_short_and_reused_values(self):
        base = valid_env()
        for name in (
            "DB_PASSWORD", "ADMIN_TOKEN", "INTERNAL_API_SECRET",
            "VEXA_DISPATCH_SIGNING_KEY", "NEXTAUTH_SECRET",
        ):
            values = dict(base)
            values.pop(name)
            with self.subTest(name=name), self.assertRaisesRegex(VexaComposePreflightError, "Missing required"):
                _validate_runtime_secrets(values)

        for name, value in (
            ("DB_PASSWORD", "post" + "gres"),
            ("ADMIN_TOKEN", "dev-admin-token"),
            ("INTERNAL_API_SECRET", "vexa-internal-secret"),
            ("DB_PASSWORD", "x" * 31),
        ):
            values = dict(base)
            values[name] = value
            with self.subTest(name=name, value=value), self.assertRaisesRegex(VexaComposePreflightError, "32 characters"):
                _validate_runtime_secrets(values)

        values = dict(base)
        values["ADMIN_TOKEN"] = values["DB_PASSWORD"]
        with self.assertRaisesRegex(VexaComposePreflightError, "must be distinct"):
            _validate_runtime_secrets(values)

    def test_rendered_compose_secret_shadowing_is_rejected(self):
        for service, key in (
            ("postgres", "POSTGRES_PASSWORD"),
            ("meeting-api", "DB_PASSWORD"),
            ("meeting-api", "ADMIN_TOKEN"),
            ("meeting-api", "INTERNAL_API_SECRET"),
            ("runtime", "INTERNAL_API_SECRET"),
            ("admin-api", "ADMIN_API_TOKEN"),
            ("admin-api", "DB_PASSWORD"),
            ("agent-api", "VEXA_DISPATCH_SIGNING_KEY"),
            ("agent-api", "VEXA_INTERNAL_API_SECRET"),
            ("gateway", "INTERNAL_API_SECRET"),
            ("terminal", "NEXTAUTH_SECRET"),
            ("terminal", "VEXA_ADMIN_API_KEY"),
        ):
            with self.subTest(service=service, key=key), tempfile.TemporaryDirectory() as tmp:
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
                config = compose_config()
                config["services"][service]["environment"][key] = "shadowed-value"
                outputs = iter([json.dumps(config), json.dumps([
                    {"Service": "storage", "State": "running", "ExitCode": 0},
                    {"Service": "storage-init", "State": "exited", "ExitCode": 0},
                    {"Service": "meeting-api", "State": "running", "ExitCode": 0},
                    {"Service": "runtime", "State": "running", "ExitCode": 0},
                    {"Service": "gateway", "State": "running", "ExitCode": 0},
                ])])
                def runner(command, **kwargs):
                    return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
                tag = SimpleNamespace(returncode=0, stdout="v0.12.28\n", stderr="")
                revision = SimpleNamespace(returncode=0, stdout="f1a62fbbdfd2c98cb162582d82c31fe8102acc89\n", stderr="")
                with patch("quantum_ai.vexa_compose_preflight.subprocess.run", side_effect=[tag, revision]):
                    with self.assertRaisesRegex(VexaComposePreflightError, "does not match"):
                        verify_authenticated_compose(root, runner=runner)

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
            revision = SimpleNamespace(returncode=0, stdout="f1a62fbbdfd2c98cb162582d82c31fe8102acc89\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", side_effect=[tag, revision]):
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
            revision = SimpleNamespace(returncode=0, stdout="f1a62fbbdfd2c98cb162582d82c31fe8102acc89\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", side_effect=[tag, revision]):
                with self.assertRaisesRegex(VexaComposePreflightError, "storage-init"):
                    verify_authenticated_compose(root, runner=runner)

    def test_full_preflight_rejects_moved_release_tag_commit(self):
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
            tag = SimpleNamespace(returncode=0, stdout="v0.12.28\n", stderr="")
            moved = SimpleNamespace(returncode=0, stdout="0" * 40 + "\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", side_effect=[tag, moved]):
                with self.assertRaisesRegex(VexaComposePreflightError, "verified release commit"):
                    verify_authenticated_compose(root)

    def test_full_preflight_rejects_unpinned_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            compose_dir = root / "deploy" / "compose"
            compose_dir.mkdir(parents=True)
            (compose_dir / "docker-compose.yml").write_text("storage-init: BOT_AUTHENTICATED BOT_USERDATA_S3_PATH BOT_S3_ACCESS_KEY BOT_S3_SECRET_KEY", encoding="utf-8")
            (compose_dir / ".env").write_text("\n".join(f"{k}={v}" for k, v in valid_env().items()), encoding="utf-8")
            tag = SimpleNamespace(returncode=0, stdout="main\n", stderr="")
            revision = SimpleNamespace(returncode=0, stdout="f1a62fbbdfd2c98cb162582d82c31fe8102acc89\n", stderr="")
            with patch("quantum_ai.vexa_compose_preflight.subprocess.run", side_effect=[tag, revision]):
                with self.assertRaisesRegex(VexaComposePreflightError, "exactly v0.12.28"):
                    verify_authenticated_compose(root)


if __name__ == "__main__":
    unittest.main()
