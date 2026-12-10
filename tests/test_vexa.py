import unittest
from quantum_ai.vexa import VexaClient, VexaError, parse_google_meet_url


class VexaAdapterTests(unittest.TestCase):
    def test_parse_google_meet_id(self):
        ref = parse_google_meet_url("https://meet.google.com/abc-defg-hij")
        self.assertEqual(ref.platform, "google_meet")
        self.assertEqual(ref.native_meeting_id, "abc-defg-hij")

    def test_reject_non_google_platform(self):
        with self.assertRaises(VexaError):
            parse_google_meet_url("https://zoom.us/j/123456789")

    def test_reject_untrusted_endpoint(self):
        with self.assertRaises(VexaError):
            VexaClient("http://example.com:18056", "test-key")

    def test_reject_http_meeting_link(self):
        with self.assertRaises(VexaError):
            parse_google_meet_url("http://meet.google.com/abc-defg-hij")


if __name__ == "__main__":
    unittest.main()
