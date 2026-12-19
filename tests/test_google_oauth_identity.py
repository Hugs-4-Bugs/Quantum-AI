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

    def _refresh_provider(self):
        provider = self.provider({
            "sub": "stable-google-subject",
            "email": "mailtoprabhat72@gmail.com",
            "email_verified": True,
        })
        saved = {
            "client_id": "client.apps.googleusercontent.com",
            "client_secret": "secret",
            "access_token": "old-access-token",
            "refresh_token": "old-refresh-token",
            "expires_at": 0,
            "scope": [
                "https://www.googleapis.com/auth/meetings.space.readonly",
                "https://www.googleapis.com/auth/calendar.events.readonly",
            ],
            "sub": "stable-google-subject",
            "email": "mailtoprabhat72@gmail.com",
        }
        writes = []
        provider._load = lambda: dict(saved)
        provider._save = lambda value: writes.append(dict(value))
        provider.verify_identity = lambda token: {
            "sub": "stable-google-subject",
            "email": "mailtoprabhat72@gmail.com",
        }
        return provider, writes

    def test_refresh_persists_rotated_refresh_token_after_identity_check(self):
        provider, writes = self._refresh_provider()
        with patch("quantum_ai.google_oauth._post_form", return_value={
            "access_token": "new-access-token",
            "refresh_token": "rotated-refresh-token",
            "expires_in": 3600,
        }) as post:
            self.assertEqual(provider.access_token(), "new-access-token")
        self.assertEqual(post.call_args.args[0]["refresh_token"], "old-refresh-token")
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0]["refresh_token"], "rotated-refresh-token")
        self.assertEqual(writes[0]["access_token"], "new-access-token")

    def test_refresh_retains_existing_refresh_token_when_google_omits_rotation(self):
        provider, writes = self._refresh_provider()
        with patch("quantum_ai.google_oauth._post_form", return_value={
            "access_token": "new-access-token",
            "expires_in": 3600,
        }):
            self.assertEqual(provider.access_token(), "new-access-token")
        self.assertEqual(writes[0]["refresh_token"], "old-refresh-token")

    def test_refresh_rejects_invalid_expiry_without_overwriting_credentials(self):
        for expires in (True, False, 0, -1, "3600", None):
            with self.subTest(expires=expires):
                provider, writes = self._refresh_provider()
                with patch("quantum_ai.google_oauth._post_form", return_value={
                    "access_token": "new-access-token",
                    "refresh_token": "rotated-refresh-token",
                    "expires_in": expires,
                }):
                    with self.assertRaises(GoogleOAuthError):
                        provider.access_token()
                self.assertEqual(writes, [])

    def test_refresh_rejects_empty_tokens_without_overwriting_credentials(self):
        for response in (
            {"access_token": "", "refresh_token": "rotated", "expires_in": 3600},
            {"access_token": "new-access-token", "refresh_token": "", "expires_in": 3600},
        ):
            with self.subTest(response=response):
                provider, writes = self._refresh_provider()
                with patch("quantum_ai.google_oauth._post_form", return_value=response):
                    with self.assertRaises(GoogleOAuthError):
                        provider.access_token()
                self.assertEqual(writes, [])

    def test_refresh_identity_mismatch_does_not_persist_rotated_credentials(self):
        provider, writes = self._refresh_provider()
        provider.verify_identity = lambda token: {
            "sub": "different-subject",
            "email": "mailtoprabhat72@gmail.com",
        }
        with patch("quantum_ai.google_oauth._post_form", return_value={
            "access_token": "new-access-token",
            "refresh_token": "rotated-refresh-token",
            "expires_in": 3600,
        }):
            with self.assertRaises(GoogleOAuthError):
                provider.access_token()
        self.assertEqual(writes, [])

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

    def test_credential_read_write_and_delete_each_revalidate_the_vault(self):
        provider = self.provider({})
        saved = {
            "client_id": "client.apps.googleusercontent.com",
            "email": "mailtoprabhat72@gmail.com",
            "sub": "stable-google-subject",
        }
        with (
            patch("quantum_ai.google_oauth._secure_vault") as secure_vault,
            patch("quantum_ai.google_oauth.keyring.get_password", return_value=json.dumps(saved)),
            patch("quantum_ai.google_oauth.keyring.set_password") as set_password,
            patch("quantum_ai.google_oauth.keyring.delete_password") as delete_password,
        ):
            provider._load()
            secure_vault.assert_called_once_with()
            secure_vault.reset_mock()

            provider._save(saved)
            secure_vault.assert_called_once_with()
            set_password.assert_called_once()
            secure_vault.reset_mock()

            provider.logout()
            secure_vault.assert_called_once_with()
            delete_password.assert_called_once()

    def test_unapproved_backend_blocks_google_secret_read_write_and_delete(self):
        provider = self.provider({})
        with (
            patch("quantum_ai.google_oauth._secure_vault", side_effect=GoogleOAuthError("unapproved backend")),
            patch("quantum_ai.google_oauth.keyring.get_password") as get_password,
            patch("quantum_ai.google_oauth.keyring.set_password") as set_password,
            patch("quantum_ai.google_oauth.keyring.delete_password") as delete_password,
        ):
            with self.assertRaises(GoogleOAuthError):
                provider._load()
            with self.assertRaises(GoogleOAuthError):
                provider._save({"client_id": provider.client_id})
            with self.assertRaises(GoogleOAuthError):
                provider.logout()
        get_password.assert_not_called()
        set_password.assert_not_called()
        delete_password.assert_not_called()


if __name__ == "__main__":
    unittest.main()
