import base64
import hashlib
import json
import threading
import urllib.parse
import urllib.request
import unittest
from unittest.mock import patch

from quantum_ai.google_oauth import (
    AUTH_URL,
    SCOPE,
    GoogleOAuthError,
    GoogleTokenProvider,
)


class GoogleDesktopOAuthRedirectTests(unittest.TestCase):
    def test_loopback_redirect_has_no_path_and_is_reused_for_token_exchange(self):
        client_id = "123456789.apps.googleusercontent.com"
        client_secret = "test-secret"
        callback_threads = []
        redirect_uris = []

        def open_browser(auth_url):
            parsed_auth = urllib.parse.urlparse(auth_url)
            self.assertEqual(parsed_auth.scheme + "://" + parsed_auth.netloc + parsed_auth.path,
                             AUTH_URL)
            auth_params = urllib.parse.parse_qs(parsed_auth.query)
            redirect_uri = auth_params["redirect_uri"][0]
            redirect_uris.append(redirect_uri)
            parsed_redirect = urllib.parse.urlparse(redirect_uri)
            self.assertEqual(parsed_redirect.scheme, "http")
            self.assertEqual(parsed_redirect.hostname, "127.0.0.1")
            self.assertEqual(parsed_redirect.path, "")
            self.assertTrue(parsed_redirect.port)

            callback_url = redirect_uri + "/?" + urllib.parse.urlencode({
                "state": auth_params["state"][0],
                "code": "test-authorization-code",
            })

            def deliver_callback():
                with urllib.request.urlopen(callback_url, timeout=5) as response:
                    self.assertEqual(response.status, 200)

            thread = threading.Thread(target=deliver_callback, daemon=True)
            callback_threads.append(thread)
            thread.start()
            return True

        token_response = {
            "access_token": "test-access-token",
            "refresh_token": "test-refresh-token",
            "expires_in": 3600,
            "scope": SCOPE,
        }
        with patch("quantum_ai.google_oauth._secure_vault"), \
             patch("quantum_ai.google_oauth.webbrowser.open", side_effect=open_browser), \
             patch("quantum_ai.google_oauth._post_form", return_value=token_response) as post_form, \
             patch("quantum_ai.google_oauth.GoogleTokenProvider.verify_identity", return_value={
                 "sub": "stable-test-subject", "email": "mailtoprabhat72@gmail.com",
             }), \
             patch("quantum_ai.google_oauth.keyring.set_password") as save:
            provider = GoogleTokenProvider(client_id, client_secret)
            result = provider.login(timeout_seconds=10)

        for thread in callback_threads:
            thread.join(timeout=5)

        self.assertIn("saved in the OS credential vault", result)
        self.assertEqual(post_form.call_count, 1)
        token_request = post_form.call_args.args[0]
        self.assertEqual(token_request["redirect_uri"], redirect_uris[0])
        self.assertEqual(urllib.parse.urlparse(token_request["redirect_uri"]).path, "")
        self.assertEqual(token_request["code"], "test-authorization-code")
        save.assert_called_once()

    def test_pkce_token_exchange_rejection_does_not_persist_credentials(self):
        callback_threads = []
        auth_params = {}

        def open_browser(auth_url):
            parsed_auth = urllib.parse.urlparse(auth_url)
            auth_params.update(urllib.parse.parse_qs(parsed_auth.query))
            redirect_uri = auth_params["redirect_uri"][0]
            callback_url = redirect_uri + "/?" + urllib.parse.urlencode({
                "state": auth_params["state"][0],
                "code": "pkce-test-authorization-code",
            })

            def deliver_callback():
                with urllib.request.urlopen(callback_url, timeout=5) as response:
                    self.assertEqual(response.status, 200)

            thread = threading.Thread(target=deliver_callback, daemon=True)
            callback_threads.append(thread)
            thread.start()
            return True

        def reject_token_exchange(form):
            verifier = form["code_verifier"]
            challenge = base64.urlsafe_b64encode(
                hashlib.sha256(verifier.encode()).digest()
            ).decode().rstrip("=")
            self.assertEqual(auth_params["code_challenge_method"], ["S256"])
            self.assertEqual(auth_params["code_challenge"], [challenge])
            tampered_verifier = verifier + "tampered"
            tampered_challenge = base64.urlsafe_b64encode(
                hashlib.sha256(tampered_verifier.encode()).digest()
            ).decode().rstrip("=")
            self.assertNotEqual(auth_params["code_challenge"][0], tampered_challenge)
            raise GoogleOAuthError("Google OAuth token endpoint rejected the request (HTTP 400).")

        with patch("quantum_ai.google_oauth._secure_vault"), \
             patch("quantum_ai.google_oauth.webbrowser.open", side_effect=open_browser), \
             patch("quantum_ai.google_oauth._post_form", side_effect=reject_token_exchange), \
             patch("quantum_ai.google_oauth.keyring.set_password") as save:
            provider = GoogleTokenProvider(
                "123456789.apps.googleusercontent.com", "test-secret",
            )
            with self.assertRaisesRegex(GoogleOAuthError, "token endpoint rejected"):
                provider.login(timeout_seconds=10)

        for thread in callback_threads:
            thread.join(timeout=5)
        save.assert_not_called()

    def test_expired_refresh_token_rejection_fails_closed(self):
        stored = json.dumps({
            "client_id": "123456789.apps.googleusercontent.com",
            "client_secret": "test-secret",
            "access_token": "expired-access-token",
            "refresh_token": "expired-refresh-token",
            "expires_at": 0,
            "email": "mailtoprabhat72@gmail.com",
            "sub": "stable-test-subject",
        })
        with patch("quantum_ai.google_oauth._secure_vault"), \
             patch("quantum_ai.google_oauth.keyring.get_password", return_value=stored), \
             patch(
                 "quantum_ai.google_oauth._post_form",
                 side_effect=GoogleOAuthError("Google OAuth token endpoint rejected the request (HTTP 400)."),
             ) as refresh, \
             patch("quantum_ai.google_oauth.keyring.set_password") as save:
            provider = GoogleTokenProvider(
                "123456789.apps.googleusercontent.com", "test-secret",
            )
            with self.assertRaisesRegex(GoogleOAuthError, "token endpoint rejected"):
                provider.access_token()
        refresh.assert_called_once()
        save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
