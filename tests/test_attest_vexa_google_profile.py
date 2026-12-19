import importlib.util
import hashlib
import hmac
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from quantum_ai.vexa_identity import VexaIdentityError, verify_identity_receipt, verify_identity_receipt_file

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "attest-vexa-google-profile.py"
SPEC = importlib.util.spec_from_file_location("attest_vexa_google_profile", SCRIPT)
ATTEST = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ATTEST)


class FakeProvider:
    def verify_identity(self):
        return {"email": "mailtoprabhat72@gmail.com", "sub": "google-subject-123"}


class AttestVexaGoogleProfileTests(unittest.TestCase):
    def setUp(self):
        guard = patch("quantum_ai.siwc._assert_secure_keyring")
        guard.start()
        self.addCleanup(guard.stop)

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

    @patch.object(ATTEST.GoogleTokenProvider, "from_vault", return_value=FakeProvider())
    @patch.object(ATTEST, "_signing_key", return_value=b"test-hmac-key")
    def test_tampered_profile_generation_is_rejected_by_receipt_signature(self, _key, _provider):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "profile"
            profile.mkdir()
            receipt = ATTEST._write_receipt(profile, "mailtoprabhat72@gmail.com", "google-subject-123")
            receipt["profile_generation"] = "replacement-profile-generation"
            with patch("quantum_ai.vexa_identity.keyring.get_password", return_value="test-hmac-key"):
                with self.assertRaisesRegex(VexaIdentityError, "signature is invalid"):
                    verify_identity_receipt(receipt, provider=FakeProvider())

    @patch.object(ATTEST.GoogleTokenProvider, "from_vault", return_value=FakeProvider())
    @patch.object(ATTEST, "_signing_key", return_value=b"test-hmac-key")
    def test_stale_receipt_is_rejected_even_when_signature_is_valid(self, _key, _provider):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "profile"
            profile.mkdir()
            receipt = ATTEST._write_receipt(profile, "mailtoprabhat72@gmail.com", "google-subject-123")
            receipt["issued_at"] = (datetime.now(timezone.utc) - timedelta(days=91)).isoformat(timespec="seconds")
            unsigned = {key: value for key, value in receipt.items() if key != "signature"}
            receipt["signature"] = hmac.new(b"test-hmac-key", ATTEST._canonical(unsigned), hashlib.sha256).hexdigest()
            with patch("quantum_ai.vexa_identity.keyring.get_password", return_value="test-hmac-key"):
                with self.assertRaisesRegex(VexaIdentityError, "stale"):
                    verify_identity_receipt(receipt, provider=FakeProvider())

    @patch.object(ATTEST.GoogleTokenProvider, "from_vault", return_value=FakeProvider())
    @patch.object(ATTEST, "_signing_key", return_value=b"test-hmac-key")
    def test_revoked_or_expired_google_oauth_identity_blocks_receipt(self, _key, _provider):
        with tempfile.TemporaryDirectory() as tmp:
            profile = Path(tmp) / "profile"
            profile.mkdir()
            receipt = ATTEST._write_receipt(profile, "mailtoprabhat72@gmail.com", "google-subject-123")
            revoked_provider = FakeProvider()
            def revoked():
                raise RuntimeError("refresh token revoked")
            revoked_provider.verify_identity = revoked
            with patch("quantum_ai.vexa_identity.keyring.get_password", return_value="test-hmac-key"):
                with self.assertRaisesRegex(VexaIdentityError, "could not be revalidated"):
                    verify_identity_receipt(receipt, provider=revoked_provider)

    def test_signing_key_refuses_unapproved_backend_before_read_or_write(self):
        with (
            patch.object(ATTEST, "_assert_secure_keyring", side_effect=RuntimeError("unapproved backend")),
            patch.object(ATTEST.keyring, "get_password") as get_password,
            patch.object(ATTEST.keyring, "set_password") as set_password,
        ):
            with self.assertRaisesRegex(RuntimeError, "unapproved backend"):
                ATTEST._signing_key()
        get_password.assert_not_called()
        set_password.assert_not_called()

    def test_compose_env_expected_identity_is_updated_without_printing_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            compose = Path(tmp) / "deploy" / "compose"
            compose.mkdir(parents=True)
            env_file = compose / ".env"
            env_file.write_text("BOT_AUTHENTICATED=true\nBOT_S3_SECRET_KEY=do-not-log\n", encoding="utf-8")
            ATTEST._update_compose_env(tmp, "mailtoprabhat72@gmail.com", "google-subject-123", "profile-generation-1")
            text = env_file.read_text(encoding="utf-8")
            self.assertIn("QUANTUM_GOOGLE_EXPECTED_EMAIL=mailtoprabhat72@gmail.com", text)
            self.assertIn("QUANTUM_GOOGLE_EXPECTED_SUB=google-subject-123", text)
            self.assertIn("QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION=profile-generation-1", text)
            self.assertIn("BOT_S3_SECRET_KEY=do-not-log", text)
            self.assertEqual(env_file.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
