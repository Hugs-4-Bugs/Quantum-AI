import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from quantum_ai.vexa_identity import verify_identity_receipt_file

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "attest-vexa-google-profile.py"
SPEC = importlib.util.spec_from_file_location("attest_vexa_google_profile", SCRIPT)
ATTEST = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ATTEST)


class FakeProvider:
    def verify_identity(self):
        return {"email": "mailtoprabhat72@gmail.com", "sub": "google-subject-123"}


class AttestVexaGoogleProfileTests(unittest.TestCase):
    @patch.object(ATTEST.GoogleTokenProvider, "from_vault", return_value=FakeProvider())
    @patch.object(ATTEST, "_signing_key", return_value=b"test-hmac-key")
    def test_receipt_is_written_with_private_permissions_and_signed(self, _key, _provider):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "profile"
            profile.mkdir()
            receipt = ATTEST._write_receipt(profile, "mailtoprabhat72@gmail.com", "google-subject-123")
            path = profile / "QuantumAI" / "identity.json"
            self.assertTrue(path.is_file())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual((path.parent.stat().st_mode & 0o777), 0o700)
            with patch("quantum_ai.vexa_identity.keyring.get_password", return_value="test-hmac-key"):
                verified = verify_identity_receipt_file(path, provider=FakeProvider())
            self.assertEqual(verified.subject, "google-subject-123")
            self.assertEqual(receipt["email"], "mailtoprabhat72@gmail.com")

    @patch.object(ATTEST.GoogleTokenProvider, "from_vault", return_value=FakeProvider())
    def test_wrong_email_is_rejected(self, _provider):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "profile"
            profile.mkdir()
            with self.assertRaisesRegex(RuntimeError, "not the approved"):
                ATTEST._write_receipt(profile, "other@example.com", "google-subject-123")

    @patch.object(ATTEST.GoogleTokenProvider, "from_vault", return_value=FakeProvider())
    def test_subject_mismatch_with_existing_keychain_oauth_is_rejected(self, _provider):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "profile"
            profile.mkdir()
            with self.assertRaisesRegex(RuntimeError, "does not match"):
                ATTEST._write_receipt(profile, "mailtoprabhat72@gmail.com", "different-sub")

    def test_compose_env_expected_identity_is_updated_without_printing_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            compose = Path(tmp) / "deploy" / "compose"
            compose.mkdir(parents=True)
            env_file = compose / ".env"
            env_file.write_text("BOT_AUTHENTICATED=true\nBOT_S3_SECRET_KEY=do-not-log\n", encoding="utf-8")
            ATTEST._update_compose_env(tmp, "mailtoprabhat72@gmail.com", "google-subject-123")
            text = env_file.read_text(encoding="utf-8")
            self.assertIn("QUANTUM_GOOGLE_EXPECTED_EMAIL=mailtoprabhat72@gmail.com", text)
            self.assertIn("QUANTUM_GOOGLE_EXPECTED_SUB=google-subject-123", text)
            self.assertIn("BOT_S3_SECRET_KEY=do-not-log", text)
            self.assertEqual(env_file.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
