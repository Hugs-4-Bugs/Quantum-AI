import contextlib, io, os, sys, unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from quantum_ai.cli import main


class GoogleAuthCliTests(unittest.TestCase):
    def test_auth_login_uses_environment_credentials_without_prompting(self):
        output = io.StringIO()
        env = {
            "QUANTUM_GOOGLE_CLIENT_ID": "desktop-client-id",
            "QUANTUM_GOOGLE_CLIENT_SECRET": "desktop-client-secret",
        }
        with (
            patch.dict(os.environ, env),
            patch.object(sys, "argv", ["quantum-ai", "google", "auth-login"]),
            patch("quantum_ai.google_oauth.GoogleTokenProvider") as provider,
            patch("builtins.input", side_effect=AssertionError("unexpected prompt")),
            patch("getpass.getpass", side_effect=AssertionError("unexpected prompt")),
            contextlib.redirect_stdout(output),
        ):
            provider.return_value.login.return_value = "Google read-only authorization saved."
            result = main()
        self.assertEqual(result, 0)
        provider.assert_called_once_with("desktop-client-id", "desktop-client-secret")
        self.assertNotIn("desktop-client-secret", output.getvalue())

    def test_calendar_sync_reuses_vault_credentials_without_shell_secrets(self):
        output = io.StringIO()
        provider = MagicMock()
        result_data = SimpleNamespace(events_seen=12, active_events=9, cancelled_events=3, full_sync=True)
        with (
            patch.dict(os.environ, {
                "QUANTUM_GOOGLE_CLIENT_ID": "",
                "QUANTUM_GOOGLE_CLIENT_SECRET": "",
            }),
            patch.object(sys, "argv", ["quantum-ai", "google", "calendar-sync"]),
            patch("quantum_ai.google_oauth.GoogleTokenProvider.from_vault", return_value=provider) as from_vault,
            patch("quantum_ai.google_calendar.GoogleCalendarSync") as calendar_sync,
            contextlib.redirect_stdout(output),
        ):
            calendar_sync.return_value.sync.return_value = result_data
            exit_code = main()
        self.assertEqual(exit_code, 0)
        from_vault.assert_called_once_with()
        provider.verify_identity.assert_called_once_with()
        calendar_sync.assert_called_once_with(provider.access_token)
        self.assertIn("12 event(s)", output.getvalue())
        self.assertNotIn("QUANTUM_GOOGLE_CLIENT_SECRET", output.getvalue())

    def test_meet_resolve_reuses_vault_credentials_without_shell_secrets(self):
        output = io.StringIO()
        provider = MagicMock()
        active = SimpleNamespace(
            space_name="spaces/abc",
            conference_record_name="conferenceRecords/abc",
            start_time="2026-12-18T10:00:00Z",
        )
        with (
            patch.dict(os.environ, {
                "QUANTUM_GOOGLE_CLIENT_ID": "",
                "QUANTUM_GOOGLE_CLIENT_SECRET": "",
            }),
            patch.object(sys, "argv", [
                "quantum-ai", "google", "resolve", "--meeting-url",
                "https://meet.google.com/abc-defg-hij",
            ]),
            patch("quantum_ai.google_oauth.GoogleTokenProvider.from_vault", return_value=provider) as from_vault,
            patch("quantum_ai.google_meet_conference.GoogleMeetConferenceDiscovery") as discovery,
            contextlib.redirect_stdout(output),
        ):
            discovery.return_value.discover_active.return_value = active
            exit_code = main()
        self.assertEqual(exit_code, 0)
        from_vault.assert_called_once_with()
        discovery.assert_called_once_with(provider.access_token)
        self.assertIn("conferenceRecords/abc", output.getvalue())


if __name__ == "__main__":
    unittest.main()
