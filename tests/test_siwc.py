import unittest
from urllib.parse import parse_qs, urlparse

from quantum_ai.siwc import build_authorization_url, REQUIRED_SCOPE


class SIWCTests(unittest.TestCase):
    def test_authorization_url_requests_explicit_plan_scope(self):
        url = build_authorization_url(
            "http://127.0.0.1:1455/auth/callback",
            "state-test",
            "nonce-test",
            "verifier-test",
            "urn:uuid:host-test",
        )
        params = parse_qs(urlparse(url).query)
        self.assertEqual(params["client_id"], ["dynamic_agent_client"])
        self.assertEqual(params["ext_agent_host_id"], ["urn:uuid:host-test"])
        self.assertEqual(params["redirect_uri"], ["http://127.0.0.1:1455/auth/callback"])
        self.assertIn(REQUIRED_SCOPE, params["scope"][0].split())
        self.assertEqual(params["code_challenge_method"], ["S256"])

    def test_issued_client_reauthorization_omits_agent_hint(self):
        url = build_authorization_url(
            "http://127.0.0.1:1455/auth/callback",
            "state-test",
            "nonce-test",
            "verifier-test",
            "urn:uuid:host-test",
            client_id="oaiapp_test-issued-id",
        )
        params = parse_qs(urlparse(url).query)
        self.assertEqual(params["client_id"], ["oaiapp_test-issued-id"])
        self.assertNotIn("agent_name_hint", params)


if __name__ == "__main__":
    unittest.main()
