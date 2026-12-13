import threading
import urllib.parse
import urllib.request
import unittest
from unittest.mock import patch

from quantum_ai.google_oauth import (
    AUTH_URL,
    SCOPE,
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
             patch("quantum_ai.google_oauth.GoogleTokenProvider.verify_identity", return_value={\n                 "sub": "stable-test-subject", "email": "mailtoprabhat72@gmail.com",\n             }), \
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


if __name__ == "__main__":
    unittest.main()
