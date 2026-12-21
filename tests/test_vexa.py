import unittest
from quantum_ai.vexa import VexaClient, VexaError, parse_google_meet_url, _RejectRedirect


class VexaAdapterTests(unittest.TestCase):
    def test_parse_google_meet_id(self):
        ref = parse_google_meet_url("https://meet.google.com/abc-defg-hij")
        self.assertEqual(ref.platform, "google_meet")
        self.assertEqual(ref.native_meeting_id, "abc-defg-hij")

    def test_reject_non_google_platform(self):
        with self.assertRaises(VexaError):
            parse_google_meet_url("https://zoom.us/j/123456789")

    def test_reject_untrusted_endpoint(self):
        with self.assertRaises(VexaError):
            VexaClient("http://example.com:18056", "test-key")

    def test_rejects_credentials_or_query_in_local_endpoint(self):
        with self.assertRaises(VexaError):
            VexaClient("http://user:pass@127.0.0.1:18056", "secret")
        with self.assertRaises(VexaError):
            VexaClient("http://127.0.0.1:18056/?next=https://evil.example", "secret")

    def test_redirect_handler_never_returns_a_forward_request(self):
        handler = _RejectRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "Found", {}, "http://evil.example"))

    def test_verify_authentication_uses_local_auth_me_endpoint(self):
        from unittest.mock import patch
        client = VexaClient("http://127.0.0.1:18056", "test-key")
        with patch.object(client, "_request", return_value={"user_id": 1}) as request:
            self.assertIsNone(client.verify_authentication())
        request.assert_called_once_with("GET", "/auth/me")

    def test_delegation_platform_must_match_meet_platform(self):
        from datetime import datetime, timedelta, timezone
        from quantum_ai.policy import Delegation, MeetingMode, RuntimeReadiness
        client = VexaClient("http://127.0.0.1:18056", "test-key")
        now = datetime.now(timezone.utc)
        delegation = Delegation(
            "delegation-1", "abc-defg-hij", "zoom", MeetingMode.CAPTURE_ONLY,
            now - timedelta(minutes=1), now + timedelta(minutes=5),
            "founder", "capture-only",
        )
        with self.assertRaisesRegex(VexaError, "platform"):
            client.join_google_meet(
                delegation, RuntimeReadiness(True, True, True, True, False, False, True),
                "https://meet.google.com/abc-defg-hij",
            )

    def test_join_fails_closed_until_authenticated_google_profile_is_verified(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        from quantum_ai.policy import Delegation, MeetingMode, RuntimeReadiness

        client = VexaClient("http://127.0.0.1:18056", "test-key")
        now = datetime.now(timezone.utc)
        delegation = Delegation(
            "delegation-auth-required", "abc-defg-hij", "google_meet",
            MeetingMode.CAPTURE_ONLY, now - timedelta(minutes=1),
            now + timedelta(minutes=10), "founder", "capture-only",
        )
        readiness = RuntimeReadiness(True, True, True, True, False, False, True)
        with patch.object(client, "_request") as request:
            with self.assertRaisesRegex(VexaError, "Authenticated Google Meet joining is disabled"):
                client.join_google_meet(
                    delegation, readiness,
                    "https://meet.google.com/abc-defg-hij",
                )
        request.assert_not_called()

    def test_verified_identity_allows_only_authenticated_capture_bot_request(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        from quantum_ai.policy import Delegation, MeetingMode, RuntimeReadiness
        from quantum_ai.vexa_identity import VexaGoogleIdentity

        identity = VexaGoogleIdentity(
            "mailtoprabhat72@gmail.com", "google-subject-123",
            "profile-generation-1", "2026-12-13T00:00:00+00:00",
        )
        client = VexaClient(
            "http://127.0.0.1:18056", "test-key",
            authenticated_identity=identity,
        )
        now = datetime.now(timezone.utc)
        delegation = Delegation(
            "delegation-authenticated", "abc-defg-hij", "google_meet",
            MeetingMode.CAPTURE_ONLY, now - timedelta(minutes=1),
            now + timedelta(minutes=10), "founder", "capture-only",
        )
        readiness = RuntimeReadiness(True, True, True, True, False, False, True)
        with patch.object(client, "_request", return_value={"status": "requested"}) as request:
            result = client.join_google_meet(
                delegation, readiness, "https://meet.google.com/abc-defg-hij",
            )
        self.assertEqual(result["status"], "requested")
        request.assert_called_once_with("POST", "/bots", {
            "platform": "google_meet",
            "native_meeting_id": "abc-defg-hij",
            "meeting_url": "https://meet.google.com/abc-defg-hij",
            "bot_name": "Quantum-AI",
            "transcribe_enabled": True,
            "recording_enabled": False,
        })

    def test_reject_http_meeting_link(self):
        with self.assertRaises(VexaError):
            parse_google_meet_url("http://meet.google.com/abc-defg-hij")

    def test_reject_meeting_url_with_query_fragment_or_nonstandard_port(self):
        for url in (
            "https://meet.google.com/abc-defg-hij?authuser=0",
            "https://meet.google.com/abc-defg-hij#fragment",
            "https://meet.google.com:8443/abc-defg-hij",
            "https://meet.google.com/abc-defg-hij/extra",
        ):
            with self.subTest(url=url), self.assertRaises(VexaError):
                parse_google_meet_url(url)

    def test_reject_malformed_port_without_leaking_value_error(self):
        for url in (
            "https://meet.google.com:abc/abc-defg-hij",
            "https://meet.google.com:99999/abc-defg-hij",
        ):
            with self.subTest(url=url), self.assertRaises(VexaError):
                parse_google_meet_url(url)

    def test_reject_malformed_local_endpoint_port(self):
        with self.assertRaises(VexaError):
            VexaClient("http://127.0.0.1:invalid", "test-key")

    def test_reject_non_positive_timeout(self):
        for timeout in (0, -1, float("inf"), True):
            with self.subTest(timeout=timeout), self.assertRaises(VexaError):
                VexaClient("http://127.0.0.1:18056", "test-key", timeout=timeout)

    def test_reject_non_object_json_response(self):
        import json
        from unittest.mock import patch

        class Response:
            headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size):
                return json.dumps(["unexpected", "array"]).encode()

        client = VexaClient("http://127.0.0.1:18056", "test-key")
        with patch.object(client._opener, "open", return_value=Response()):
            with self.assertRaises(VexaError):
                client._request("GET", "/health")

    def test_reject_non_ascii_meeting_id(self):
        with self.assertRaises(VexaError):
            parse_google_meet_url("https://meet.google.com/åbc-defg-hij")

    def test_local_vexa_key_read_refuses_unapproved_backend_before_access(self):
        from unittest.mock import patch
        from quantum_ai.siwc import SIWCError
        from quantum_ai.vexa import load_local_vexa_key

        with (
            patch("quantum_ai.siwc._assert_secure_keyring", side_effect=SIWCError("unapproved backend")),
            patch("keyring.get_password") as get_password,
        ):
            with self.assertRaises(SIWCError):
                load_local_vexa_key()
        get_password.assert_not_called()



if __name__ == "__main__":
    unittest.main()
