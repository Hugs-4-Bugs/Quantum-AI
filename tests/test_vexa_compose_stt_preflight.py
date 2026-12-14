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
        "TRANSCRIPTION_SERVICE_URL=http://vexa-lite-whisper:8000\n"
        "DOCKER_EXTRA_NETWORK=vexa-lite-net\n"
        "RUNTIME_IMAGE=quantum-ai/vexa-runtime:v0.12.28-stt-network\n",
        encoding="utf-8",
    )
    return root, compose


def rendered_config(extra="vexa-lite-net"):
    return {
        "services": {
            "runtime": {
                "image": "quantum-ai/vexa-runtime:v0.12.28-stt-network",
                "environment": {
                    "DOCKER_NETWORK": "vexa-v012_vexa",
                    "DOCKER_EXTRA_NETWORK": extra,
                },
                "networks": {"vexa": {}},
            }
        },
        "networks": {"vexa": {"name": "vexa-v012_vexa"}},
    }


class VexaComposeSTTPreflightTests(unittest.TestCase):
    def _runner(self, inspect_networks=None, config=None):
        inspect = [{"NetworkSettings": {"Networks": inspect_networks or {"vexa-lite-net": {}}}}]
        outputs = iter(["v0.12.28\n", json.dumps(inspect), json.dumps(config or rendered_config())])
        calls = []
        def runner(command, **kwargs):
            calls.append(command)
            return SimpleNamespace(returncode=0, stdout=next(outputs), stderr="")
        return runner, calls

    def test_extra_network_and_patched_runtime_are_configured_but_live_bot_route_is_not_claimed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = fixture(tmp)
            runner, calls = self._runner()
            result = verify_compose_stt_route(root, runner=runner)
        self.assertEqual(result["extra_network"], "vexa-lite-net")
        self.assertEqual(result["primary_network"], "vexa-v012_vexa")
        self.assertEqual(result["runtime_to_whisper_health_status"], "not_checked")
        self.assertEqual(result["spawned_bot_network_configured"], "true")
        self.assertEqual(result["spawned_bot_live_connectivity"], "not_proven")
        self.assertEqual(len(calls), 3)

    def test_whisper_must_be_on_explicit_extra_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = fixture(tmp)
            runner, _ = self._runner(inspect_networks={"unrelated-net": {}})
            with self.assertRaisesRegex(VexaComposeSTTPreflightError, "DOCKER_EXTRA_NETWORK"):
                verify_compose_stt_route(root, runner=runner)

    def test_primary_and_extra_networks_must_differ(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, compose = fixture(tmp)
            (compose / ".env").write_text(
                "TRANSCRIPTION_SERVICE_URL=http://vexa-lite-whisper:8000\n"
                "DOCKER_EXTRA_NETWORK=vexa-v012_vexa\n"
                "RUNTIME_IMAGE=quantum-ai/vexa-runtime:v0.12.28-stt-network\n",
                encoding="utf-8",
            )
            runner, _ = self._runner(config=rendered_config(extra="vexa-v012_vexa"))
            with self.assertRaisesRegex(VexaComposeSTTPreflightError, "must differ"):
                verify_compose_stt_route(root, runner=runner)

    def test_stock_runtime_image_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = fixture(tmp)
            config = rendered_config()
            config["services"]["runtime"]["image"] = "vexaai/v012-runtime:dev"
            runner, _ = self._runner(config=config)
            with self.assertRaisesRegex(VexaComposeSTTPreflightError, "patched runtime image"):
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
