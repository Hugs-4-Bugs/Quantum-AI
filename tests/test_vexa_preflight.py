import json
import subprocess
import unittest
from types import SimpleNamespace

from quantum_ai.vexa_preflight import (
    VexaSTTPreflightError,
    verify_local_stt,
    verify_compose_stt,
)


class _Runner:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))
        if not self.responses:
            raise AssertionError("Unexpected subprocess call")
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return SimpleNamespace(
            returncode=value[0],
            stdout=value[1],
            stderr=value[2] if len(value) > 2 else "",
        )


def _networks(ip):
    return json.dumps({"vexa-lite-net": {"IPAddress": ip}})


def _success_responses():
    return [
        (0, "http://vexa-lite-whisper:8000"),
        (0, _networks("172.18.0.2")),
        (0, _networks("172.18.0.4")),
        (0, "172.18.0.4 vexa-lite-whisper"),
        (0, "200 OK"),
    ]


class VexaSTTPreflightTests(unittest.TestCase):
    def test_local_route_passes_all_read_only_checks(self):
        runner = _Runner(_success_responses())
        result = verify_local_stt(runner=runner)
        self.assertEqual(result.endpoint, "http://vexa-lite-whisper:8000")
        self.assertEqual(result.docker_network, "vexa-lite-net")
        self.assertEqual(result.health_status, 200)
        self.assertEqual(len(runner.calls), 5)

    def test_missing_effective_transcription_url_fails_closed(self):
        runner = _Runner([(0, "")])
        with self.assertRaisesRegex(VexaSTTPreflightError, "no effective"):
            verify_local_stt(runner=runner)
        self.assertEqual(len(runner.calls), 1)

    def test_remote_or_non_http_endpoint_is_rejected(self):
        for endpoint in (
            "https://example.com/stt",
            "http://example.com:8000",
            "http://user:pass@vexa-lite-whisper:8000",
            "http://vexa-lite-whisper:8000/transcribe",
        ):
            with self.subTest(endpoint=endpoint):
                responses = [(0, endpoint)]
                if endpoint == "http://example.com:8000":
                    responses.extend([
                        (0, _networks("172.18.0.2")),
                        (0, _networks("172.18.0.4")),
                        (0, "93.184.216.34 example.com"),
                    ])
                runner = _Runner(responses)
                with self.assertRaises(VexaSTTPreflightError):
                    verify_local_stt(runner=runner)
                self.assertEqual(len(runner.calls), len(responses))

    def test_containers_must_share_a_docker_network(self):
        runner = _Runner([
            (0, "http://vexa-lite-whisper:8000"),
            (0, json.dumps({"vexa-net": {"IPAddress": "172.18.0.2"}})),
            (0, json.dumps({"stt-net": {"IPAddress": "172.19.0.4"}})),
        ])
        with self.assertRaisesRegex(VexaSTTPreflightError, "do not share"):
            verify_local_stt(runner=runner)

    def test_dns_must_resolve_to_the_local_stt_container(self):
        runner = _Runner([
            (0, "http://vexa-lite-whisper:8000"),
            (0, _networks("172.18.0.2")),
            (0, _networks("172.18.0.4")),
            (0, "172.18.0.99 other-container"),
        ])
        with self.assertRaisesRegex(VexaSTTPreflightError, "does not resolve"):
            verify_local_stt(runner=runner)

    def test_local_stt_health_must_return_http_200(self):
        runner = _Runner([
            (0, "http://vexa-lite-whisper:8000"),
            (0, _networks("172.18.0.2")),
            (0, _networks("172.18.0.4")),
            (0, "172.18.0.4 vexa-lite-whisper"),
            (1, "503 unavailable"),
        ])
        with self.assertRaisesRegex(VexaSTTPreflightError, "Docker preflight failed"):
            verify_local_stt(runner=runner)

    def test_authenticated_compose_stt_route_passes_read_only_checks(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            compose = root / "deploy" / "compose"
            compose.mkdir(parents=True)
            (compose / "docker-compose.yml").write_text("services: {}")
            config = json.dumps({"services": {"runtime": {"environment": {
                "DOCKER_NETWORK": "vexa-v012_vexa"
            }}}})
            networks_meeting = json.dumps({
                "vexa-v012_vexa": {"IPAddress": "172.20.0.2"},
                "vexa-lite-net": {"IPAddress": "172.18.0.2"},
            })
            networks_stt = json.dumps({
                "vexa-v012_vexa": {"IPAddress": "172.20.0.4"},
                "vexa-lite-net": {"IPAddress": "172.18.0.4"},
            })
            runner = _Runner([
                (0, "v0.12.28\n"),
                (0, config),
                (0, "meeting-api-container-id"),
                (0, "http://vexa-lite-whisper:8000"),
                (0, networks_meeting),
                (0, networks_stt),
                (0, "172.20.0.4"),
                (0, "200"),
            ])
            result = verify_compose_stt(str(root), runner=runner)
        self.assertEqual(result.endpoint, "http://vexa-lite-whisper:8000")
        self.assertEqual(result.docker_network, "vexa-v012_vexa")
        self.assertEqual(result.health_status, 200)
        self.assertEqual(len(runner.calls), 8)

    def test_authenticated_compose_stt_blocks_when_whisper_not_attached_to_bot_network(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            compose = root / "deploy" / "compose"
            compose.mkdir(parents=True)
            (compose / "docker-compose.yml").write_text("services: {}")
            config = json.dumps({"services": {"runtime": {"environment": {
                "DOCKER_NETWORK": "vexa-v012_vexa"
            }}}})
            networks_meeting = json.dumps({"vexa-v012_vexa": {"IPAddress": "172.20.0.2"}})
            networks_stt = json.dumps({"vexa-lite-net": {"IPAddress": "172.18.0.4"}})
            runner = _Runner([
                (0, "v0.12.28\n"), (0, config), (0, "meeting-api-container-id"),
                (0, "http://vexa-lite-whisper:8000"),
                (0, networks_meeting), (0, networks_stt),
            ])
            with self.assertRaisesRegex(VexaSTTPreflightError, "not attached"):
                verify_compose_stt(str(root), runner=runner)

    def test_invalid_container_name_is_rejected_before_docker(self):
        runner = _Runner([])
        with self.assertRaisesRegex(VexaSTTPreflightError, "container name"):
            verify_local_stt(vexa_container="vexa; touch /tmp/pwned", runner=runner)
        self.assertEqual(runner.calls, [])

    def test_docker_timeout_and_missing_binary_are_safe_errors(self):
        for error, message in (
            (FileNotFoundError(), "not installed"),
            (subprocess.TimeoutExpired(["docker"], 1), "timed out"),
        ):
            with self.subTest(message=message):
                runner = _Runner([error])
                with self.assertRaisesRegex(VexaSTTPreflightError, message):
                    verify_local_stt(runner=runner)


if __name__ == "__main__":
    unittest.main()
