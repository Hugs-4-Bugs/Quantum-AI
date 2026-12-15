import contextlib
import io
import sys
import unittest
from unittest.mock import patch

from quantum_ai.cli import main
from quantum_ai.vexa_preflight import LocalSTTStatus, VexaSTTPreflightError


class VexaPreflightCliTests(unittest.TestCase):
    def test_verify_local_stt_prints_verified_route_without_secrets(self):
        output = io.StringIO()
        status = LocalSTTStatus(
            vexa_container="vexa-lite",
            stt_container="vexa-lite-whisper",
            endpoint="http://vexa-lite-whisper:8000",
            docker_network="vexa-lite-net",
            health_status=200,
        )
        with patch.object(sys, "argv", ["quantum-ai", "vexa", "verify-local-stt"]), \
             patch("quantum_ai.vexa_preflight.verify_local_stt", return_value=status), \
             contextlib.redirect_stdout(output):
            result = main()
        self.assertEqual(result, 0)
        self.assertIn("Local Vexa -> Whisper route: verified", output.getvalue())
        self.assertIn("HTTP 200", output.getvalue())
        self.assertIn("does not prove a live Google Meet bot transcript", output.getvalue())

    def test_vexa_doctor_checks_authenticated_api_and_local_stt(self):
        output = io.StringIO()
        status = LocalSTTStatus(
            vexa_container="vexa-lite",
            stt_container="vexa-lite-whisper",
            endpoint="http://vexa-lite-whisper:8000",
            docker_network="vexa-lite-net",
            health_status=200,
        )
        with patch.object(sys, "argv", ["quantum-ai", "vexa", "doctor"]), \
             patch("quantum_ai.vexa_preflight.verify_local_stt", return_value=status), \
             patch("quantum_ai.vexa.load_local_vexa_key", return_value="local-test-key"), \
             patch("quantum_ai.vexa.VexaClient") as client_factory, \
             contextlib.redirect_stdout(output):
            result = main()
        self.assertEqual(result, 0)
        client_factory.return_value.verify_authentication.assert_called_once_with()
        self.assertIn("Local Vexa API authentication: PASS", output.getvalue())
        self.assertIn("Local STT route: PASS", output.getvalue())

    def test_vexa_doctor_fails_closed_on_authentication_error(self):
        output = io.StringIO()
        with patch.object(sys, "argv", ["quantum-ai", "vexa", "doctor"]), \
             patch("quantum_ai.vexa_preflight.verify_local_stt", return_value=object()), \
             patch("quantum_ai.vexa.load_local_vexa_key", return_value="local-test-key"), \
             patch("quantum_ai.vexa.VexaClient") as client_factory, \
             contextlib.redirect_stderr(output):
            client_factory.return_value.verify_authentication.side_effect = RuntimeError("secret-bearing server detail")
            result = main()
        self.assertEqual(result, 2)
        self.assertNotIn("secret-bearing", output.getvalue())

    def test_verify_local_stt_returns_failure_without_sensitive_diagnostics(self):
        output = io.StringIO()
        with patch.object(sys, "argv", ["quantum-ai", "vexa", "verify-local-stt"]), \
             patch("quantum_ai.vexa_preflight.verify_local_stt",
                   side_effect=VexaSTTPreflightError("STT route unavailable")), \
             contextlib.redirect_stderr(output):
            result = main()
        self.assertEqual(result, 2)
        self.assertIn("STT route unavailable", output.getvalue())



    def test_acceptance_preflight_reports_runtime_boundaries_without_secrets(self):
        import contextlib
        import io
        import json
        import sys
        from unittest.mock import patch
        from quantum_ai.cli import main

        output = io.StringIO()
        fake_runtime = type("Runtime", (), {
            "identity": type("Identity", (), {"email": "founder@example.invalid"})(),
        })()
        fake_stt = {"extra_network": "quantum-ai-stt"}
        fake_devices = [{"index": 0}, {"index": 1}]
        with patch.object(sys, "argv", ["quantum-ai", "acceptance", "preflight"]), \
             patch("quantum_ai.vexa_compose_preflight.verify_authenticated_vexa_runtime", return_value=fake_runtime), \
             patch("quantum_ai.vexa_compose_stt_preflight.verify_compose_stt_route", return_value=fake_stt), \
             patch("quantum_ai.macos_audio.MacOSAudioHost.list_devices", return_value=fake_devices), \
             contextlib.redirect_stdout(output):
            result = main()
        payload = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertTrue(payload["local_preflight_ready"])
        self.assertFalse(payload["release_ready"])
        self.assertEqual(payload["release_status"], "PENDING_LIVE_ACCEPTANCE")
        checks = {item["name"]: item for item in payload["checks"]}
        self.assertEqual(checks["authenticated_vexa_compose"]["status"], "PASS")
        self.assertEqual(checks["google_identity"]["status"], "PASS")
        self.assertEqual(checks["whisper_network_configuration"]["status"], "PASS")
        self.assertEqual(checks["spawned_bot_to_whisper_connectivity"]["status"], "NOT_PROVEN")
        self.assertEqual(checks["automatic_voice_to_person_recognition"]["status"], "NOT_ALLOWED")
        self.assertEqual(checks["participant_facing_autonomous_conversation"]["status"], "BLOCKED")
        self.assertEqual(checks["live_google_meet_join"]["status"], "PENDING")
        self.assertEqual(checks["finalized_transcript_and_private_report"]["status"], "PENDING")
        self.assertEqual(checks["mac_audio_loopback_audibility"]["status"], "PENDING")
        self.assertEqual(payload["mutations_performed"], [])

    def test_acceptance_preflight_fails_when_required_local_gate_is_blocked(self):
        import json
        from unittest.mock import patch
        output = io.StringIO()
        argv = ["quantum-ai", "acceptance", "preflight"]
        with patch.object(sys, "argv", argv):
            with patch(
                "quantum_ai.vexa_compose_preflight.verify_authenticated_vexa_runtime",
                side_effect=RuntimeError("not configured"),
            ):
                with patch(
                    "quantum_ai.vexa_compose_stt_preflight.verify_compose_stt_route",
                    side_effect=RuntimeError("no dedicated network"),
                ):
                    with patch(
                        "quantum_ai.macos_audio.MacOSAudioHost.list_devices",
                        return_value=[{"index": 0}],
                    ):
                        with contextlib.redirect_stdout(output):
                            result = main()
        payload = json.loads(output.getvalue())
        self.assertEqual(result, 2)
        self.assertFalse(payload["local_preflight_ready"])
        self.assertFalse(payload["release_ready"])
        self.assertEqual(payload["release_status"], "PENDING_LIVE_ACCEPTANCE")


if __name__ == "__main__":
    unittest.main()
