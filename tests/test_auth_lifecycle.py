import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quantum_ai.siwc import (
    REQUIRED_SCOPE,
    SERVICE_NAME,
    SIWCError,
    build_authorization_url,
    connection_status,
    logout,
    parse_callback_query,
)


class AuthLifecycleTests(unittest.TestCase):
    def setUp(self):
        guard = patch("quantum_ai.siwc._assert_secure_keyring")
        guard.start()
        self.addCleanup(guard.stop)

    def test_status_reports_disconnected_without_saved_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "client-id"
            with patch("quantum_ai.siwc._client_id_path", return_value=reference):
                self.assertEqual(
                    connection_status(),
                    {"connected": False, "plan_usage_enabled": False},
                )

    def test_status_reports_only_non_secret_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "client-id"
            reference.write_text("oaiapp_example\n", encoding="utf-8")
            reference.chmod(0o600)
            record = {
                "client_id": "oaiapp_example",
                "email": "founder@example.invalid",
                "scopes": [REQUIRED_SCOPE],
                "expires_at": 1234567890,
                "access_token": "must-not-be-returned",
                "refresh_token": "must-not-be-returned",
            }
            with (
                patch("quantum_ai.siwc._client_id_path", return_value=reference),
                patch("quantum_ai.siwc.keyring.get_password", return_value=json.dumps(record)),
            ):
                status = connection_status()
            self.assertTrue(status["connected"])
            self.assertTrue(status["plan_usage_enabled"])
            self.assertNotIn("access_token", status)
            self.assertNotIn("refresh_token", status)

    def test_status_wraps_credential_vault_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "client-id"
            reference.write_text("oaiapp_example\n", encoding="utf-8")
            reference.chmod(0o600)
            with (
                patch("quantum_ai.siwc._client_id_path", return_value=reference),
                patch("quantum_ai.siwc.keyring.get_password", side_effect=RuntimeError("backend detail")),
            ):
                with self.assertRaises(SIWCError):
                    connection_status()

    def test_logout_removes_local_vault_entry_and_pointer(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "client-id"
            reference.write_text("oaiapp_example\n", encoding="utf-8")
            reference.chmod(0o600)
            with (
                patch("quantum_ai.siwc._client_id_path", return_value=reference),
                patch("quantum_ai.siwc.keyring.delete_password") as delete_password,
            ):
                self.assertTrue(logout())
            delete_password.assert_called_once_with(SERVICE_NAME, "oaiapp_example")
            self.assertFalse(reference.exists())

    def test_logout_is_idempotent_when_not_connected(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "client-id"
            with patch("quantum_ai.siwc._client_id_path", return_value=reference):
                self.assertFalse(logout())

    def test_status_refuses_unapproved_backend_before_reading_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "client-id"
            reference.write_text("oaiapp_example\\n", encoding="utf-8")
            reference.chmod(0o600)
            with (
                patch("quantum_ai.siwc._client_id_path", return_value=reference),
                patch("quantum_ai.siwc._assert_secure_keyring", side_effect=RuntimeError("unapproved backend")),
                patch("quantum_ai.siwc.keyring.get_password") as get_password,
            ):
                with self.assertRaises(SIWCError):
                    connection_status()
            get_password.assert_not_called()

    def test_logout_refuses_unapproved_backend_before_delete_or_pointer_removal(self):
        with tempfile.TemporaryDirectory() as directory:
            reference = Path(directory) / "client-id"
            reference.write_text("oaiapp_example\\n", encoding="utf-8")
            reference.chmod(0o600)
            with (
                patch("quantum_ai.siwc._client_id_path", return_value=reference),
                patch("quantum_ai.siwc._assert_secure_keyring", side_effect=RuntimeError("unapproved backend")),
                patch("quantum_ai.siwc.keyring.delete_password") as delete_password,
            ):
                with self.assertRaises(SIWCError):
                    logout()
            delete_password.assert_not_called()
            self.assertTrue(reference.exists())

    def test_load_credentials_refuses_unapproved_backend_before_reading(self):
        from quantum_ai.siwc import load_credentials

        with (
            patch("quantum_ai.siwc._assert_secure_keyring", side_effect=RuntimeError("unapproved backend")),
            patch("quantum_ai.siwc.keyring.get_password") as get_password,
        ):
            with self.assertRaises(SIWCError):
                load_credentials("oaiapp_example")
        get_password.assert_not_called()


if __name__ == "__main__":
    unittest.main()
