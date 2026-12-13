import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from quantum_ai.vexa_compose_stt_preflight import (
    VexaComposeSTTPreflightError,
    verify_compose_stt_route,
)


def fixture(tmp):
    root = Path(tmp)
    compose = root / "deploy" / "compose"
    compose.mkdir(parents=True)
    (root / ".git").mkdir()
    (compose / "docker-compose.yml").write_text("services: {}", encoding="utf-8")
    (compose / ".env").write_text(
        "TRANSCRIPTION_SERVICE_URL=http://vexa-lite-whisper:8000\n",
        encoding="utf-8",
    )
    return root, compose


def rendered_config():
    return {
        "services": {
            "runtime": {
                "environment": {
                    "DOCKER_NETWORK": "vexa-v012_vexa",
                },
                "networks": {"vexa": {}},
            }
        },
        "networks": {"vexa": {"name": "vexa-v012_vexa"}},
    }


class VexaComposeSTTPreflightTests(unittest.TestCase):
    def test_private_whisper_network_and_health_route_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = fixture(tmp)
            inspect = [{"NetworkSettings": {"Networks": {"vexa-v012_vexa": {}}}}]
            outputs = iter([
                "v0.12.28\n",
                json.dumps(inspect),
                json.dumps(rendered_config()),
                "200\n",
            ])
            calls = []
            def runner(command, **kwargs):
                calls.append(command)
                return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
            result = verify_compose_stt_route(root, runner=runner)
        self.assertEqual(result["health_status"], "200")
        self.assertEqual(result["network"], "vexa-v012_vexa")
        self.assertEqual(len(calls), 4)

    def test_missing_network_attachment_fails_before_health_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = fixture(tmp)
            inspect = [{"NetworkSettings": {"Networks": {"vexa-lite-net": {}}}}]
            outputs = iter(["v0.12.28\n", json.dumps(inspect), json.dumps(rendered_config())])
            def runner(command, **kwargs):
                return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
            with self.assertRaisesRegex(VexaComposeSTTPreflightError, "not attached"):
                verify_compose_stt_route(root, runner=runner)

    def test_hosted_stt_endpoint_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, compose = fixture(tmp)
            (compose / ".env").write_text(
                "TRANSCRIPTION_SERVICE_URL=https://api.example.com/v1\n",
                encoding="utf-8",
            )
            def runner(command, **kwargs):
                return SimpleNamespace(returncode=0, stdout="v0.12.28\n", stderr="")
            with self.assertRaisesRegex(VexaComposeSTTPreflightError, "local Whisper"):
                verify_compose_stt_route(root, runner=runner)

    def test_non_200_health_response_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = fixture(tmp)
            inspect = [{"NetworkSettings": {"Networks": {"vexa-v012_vexa": {}}}}]
            outputs = iter(["v0.12.28\n", json.dumps(inspect), json.dumps(rendered_config()), "503\n"])
            def runner(command, **kwargs):
                return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
            with self.assertRaisesRegex(VexaComposeSTTPreflightError, "cannot reach"):
                verify_compose_stt_route(root, runner=runner)

    def test_missing_container_fails_without_network_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = fixture(tmp)
            outputs = iter(["v0.12.28\n", ""])
            def runner(command, **kwargs):
                value = next(outputs)
                return SimpleNamespace(returncode=1 if value == "" else 0, stdout=value, stderr="not found")
            with self.assertRaisesRegex(VexaComposeSTTPreflightError, "could not be inspected"):
                verify_compose_stt_route(root, runner=runner)


if __name__ == "__main__":
    unittest.main()
