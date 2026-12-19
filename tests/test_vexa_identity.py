import hashlib
import hmac
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from quantum_ai.vexa_identity import VexaIdentityError, verify_identity_receipt


class FakeProvider:
    def __init__(self, email="mailtoprabhat72@gmail.com", sub="google-subject-123"):
        self.email = email
        self.sub = sub

    def verify_identity(self):
        return {"email": self.email, "sub": self.sub}


def signed_receipt(key="local-key", email="mailtoprabhat72@gmail.com", sub="google-subject-123"):
    payload = {
        "version": 1,
        "issuer": "https://accounts.google.com",
        "email": email,
        "email_verified": True,
        "sub": sub,
        "profile_generation": "profile-generation-1",
        "issued_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    payload["signature"] = hmac.new(key.encode(), canonical, hashlib.sha256).hexdigest()
    return payload


class VexaIdentityReceiptTests(unittest.TestCase):
    def setUp(self):
        guard = patch("quantum_ai.siwc._assert_secure_keyring")
        guard.start()
        self.addCleanup(guard.stop)

    @patch("quantum_ai.vexa_identity.keyring.get_password", return_value="local-key")
    def test_valid_same_browser_receipt_matches_keychain_oauth_subject(self, _key):
        result = verify_identity_receipt(signed_receipt(), provider=FakeProvider())
        self.assertEqual(result.email, "mailtoprabhat72@gmail.com")
        self.assertEqual(result.subject, "google-subject-123")
        self.assertEqual(result.profile_generation, "profile-generation-1")

    @patch("quantum_ai.vexa_identity.keyring.get_password", return_value="local-key")
    def test_wrong_email_is_rejected(self, _key):
        with self.assertRaisesRegex(VexaIdentityError, "different Google email"):
            verify_identity_receipt(signed_receipt(email="other@example.com"), provider=FakeProvider())

    @patch("quantum_ai.vexa_identity.keyring.get_password", return_value="local-key")
    def test_wrong_subject_is_rejected(self, _key):
        with self.assertRaisesRegex(VexaIdentityError, "subject is missing or mismatched"):
            verify_identity_receipt(signed_receipt(), expected_subject="different-sub", provider=FakeProvider())

    @patch("quantum_ai.vexa_identity.keyring.get_password", return_value="wrong-key")
    def test_tampered_or_untrusted_signature_is_rejected(self, _key):
        with self.assertRaisesRegex(VexaIdentityError, "signature is invalid"):
            verify_identity_receipt(signed_receipt(), provider=FakeProvider())

    @patch("quantum_ai.vexa_identity.keyring.get_password", return_value="local-key")
    def test_receipt_must_match_expected_profile_generation(self, _key):
        with self.assertRaisesRegex(VexaIdentityError, "generation is stale or replaced"):
            verify_identity_receipt(
                signed_receipt(), expected_profile_generation="different-generation", provider=FakeProvider(),
            )

    @patch("quantum_ai.vexa_identity.keyring.get_password", return_value="local-key")
    def test_receipt_must_match_current_google_oauth_identity(self, _key):
        with self.assertRaisesRegex(VexaIdentityError, "does not match the current"):
            verify_identity_receipt(signed_receipt(), provider=FakeProvider(sub="other-sub"))

    @patch("quantum_ai.vexa_identity.keyring.get_password", return_value=None)
    def test_missing_keychain_signing_key_fails_closed(self, _key):
        with self.assertRaisesRegex(VexaIdentityError, "missing from macOS Keychain"):
            verify_identity_receipt(signed_receipt(), provider=FakeProvider())

    def test_unapproved_backend_blocks_signing_key_read(self):
        from quantum_ai.siwc import SIWCError

        with (
            patch("quantum_ai.siwc._assert_secure_keyring", side_effect=SIWCError("unapproved backend")),
            patch("quantum_ai.vexa_identity.keyring.get_password") as get_password,
        ):
            with self.assertRaisesRegex(VexaIdentityError, "could not be read from macOS Keychain"):
                verify_identity_receipt(signed_receipt(), provider=FakeProvider())
        get_password.assert_not_called()


if __name__ == "__main__":
    unittest.main()
