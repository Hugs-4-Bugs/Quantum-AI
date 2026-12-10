import unittest
from urllib.parse import parse_qs, urlparse

from quantum_ai.siwc import build_authorization_url, parse_callback_query, REQUIRED_SCOPE, SIWCError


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

    def test_callback_accepts_expected_state_and_granted_scope(self):
        callback = parse_callback_query(
            "code=one-time-code&state=state-test&client_id=oaiapp_test&scope=openid+chatgpt.tokens.use.direct",
            "state-test",
        )
        self.assertEqual(callback["code"], "one-time-code")
        self.assertEqual(callback["client_id"], "oaiapp_test")
        self.assertIn(REQUIRED_SCOPE, callback["scope"].split())

    def test_callback_accepts_state_bound_oauth_error(self):
        callback = parse_callback_query(
            "error=access_denied&state=state-test",
            "state-test",
        )
        self.assertEqual(callback["error"], "access_denied")

    def test_callback_accepts_official_issuer_parameter(self):
        callback = parse_callback_query(
            "code=one-time-code&state=state-test&client_id=oaiapp_test&scope=openid&iss=https%3A%2F%2Fauth.openai.com",
            "state-test",
        )
        self.assertEqual(callback["iss"], "https://auth.openai.com")

    def test_callback_rejects_untrusted_issuer_parameter(self):
        with self.assertRaisesRegex(SIWCError, "issuer mismatch"):
            parse_callback_query(
                "code=one-time-code&state=state-test&iss=https%3A%2F%2Fevil.example",
                "state-test",
            )

    def test_callback_rejects_duplicate_state(self):
        with self.assertRaises(SIWCError):
            parse_callback_query("state=state-test&state=attacker&code=abc", "state-test")

    def test_callback_rejects_state_mismatch(self):
        with self.assertRaises(SIWCError):
            parse_callback_query("state=attacker&code=abc", "state-test")

    def test_callback_rejects_unexpected_parameters(self):
        with self.assertRaises(SIWCError):
            parse_callback_query("state=state-test&code=abc&access_token=secret", "state-test")

    def test_callback_rejects_malformed_query(self):
        with self.assertRaises(SIWCError):
            parse_callback_query("state=state-test&broken", "state-test")


if __name__ == "__main__":
    unittest.main()
