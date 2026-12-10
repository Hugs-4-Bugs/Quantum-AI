import contextlib, io, os, sys, unittest
from unittest.mock import patch
from quantum_ai.cli import main


class GoogleAuthCliTests(unittest.TestCase):
    def test_auth_login_uses_environment_credentials_without_prompting(self):
        output = io.StringIO()
        env = {
            "QUANTUM_GOOGLE_CLIENT_ID": "desktop-client-id",
            "QUANTUM_GOOGLE_CLIENT_SECRET": "desktop-client-secret",
        }
        with patch.dict(os.environ, env), \
             patch.object(sys, "argv", ["quantum-ai", "google", "auth-login"]), \
             patch("quantum_ai.google_oauth.GoogleTokenProvider") as provider, \
             patch("builtins.input", side_effect=AssertionError("unexpected prompt")), \
             patch("getpass.getpass", side_effect=AssertionError("unexpected prompt")), \
             contextlib.redirect_stdout(output):
            provider.return_value.login.return_value = "Google read-only authorization saved."
            result = main()
        self.assertEqual(result, 0)
        provider.assert_called_once_with("desktop-client-id", "desktop-client-secret")
        self.assertNotIn("desktop-client-secret", output.getvalue())


if __name__ == "__main__":
    unittest.main()
