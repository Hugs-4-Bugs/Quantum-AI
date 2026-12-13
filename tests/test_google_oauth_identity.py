import json
import unittest
from unittest.mock import patch

from quantum_ai.google_oauth import GoogleTokenProvider, GoogleOAuthError


class Response:
    def __init__(self, value): self.body = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit=-1): return self.body[:limit]


class GoogleIdentityTests(unittest.TestCase):
    def setUp(self):
        self.vault_patch = patch("quantum_ai.google_oauth._secure_vault")
        self.vault_patch.start()
        self.addCleanup(self.vault_patch.stop)

    def provider(self, payload):
        def opener(request, timeout):
            self.assertIn("openidconnect.googleapis.com/v1/userinfo", request.full_url)
            self.assertEqual(request.get_header("Authorization"), "Bearer access-token")
            return Response(payload)
        return GoogleTokenProvider(
            "client.apps.googleusercontent.com", "secret", identity_opener=opener,
        )

    def test_accepts_only_expected_verified_google_identity(self):
        provider = self.provider({
            "sub": "stable-google-subject",
            "email": "mailtoprabhat72@gmail.com",
            "email_verified": True,
        })
        self.assertEqual(provider.verify_identity("access-token"), {
            "sub": "stable-google-subject", "email": "mailtoprabhat72@gmail.com",
        })

    def test_rejects_other_google_account(self):
        provider = self.provider({
            "sub": "different-subject", "email": "someone.else@gmail.com",
            "email_verified": True,
        })
        with self.assertRaises(GoogleOAuthError):
            provider.verify_identity("access-token")

    def test_rejects_unverified_email(self):
        provider = self.provider({
            "sub": "stable-google-subject", "email": "mailtoprabhat72@gmail.com",
            "email_verified": False,
        })
        with self.assertRaises(GoogleOAuthError):
            provider.verify_identity("access-token")

    def test_rejects_missing_stable_subject(self):
        provider = self.provider({
            "email": "mailtoprabhat72@gmail.com", "email_verified": True,
        })
        with self.assertRaises(GoogleOAuthError):
            provider.verify_identity("access-token")


if __name__ == "__main__":
    unittest.main()
