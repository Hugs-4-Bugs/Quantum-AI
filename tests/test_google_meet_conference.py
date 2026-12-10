import json
import unittest
from quantum_ai.google_meet_conference import GoogleMeetConferenceDiscovery, ConferenceDiscoveryError


class Response:
    def __init__(self, value): self.raw = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit=-1): return self.raw[:limit]


class DiscoveryTests(unittest.TestCase):
    def test_resolves_active_conference_from_space(self):
        pages = [
            {"name": "spaces/space-id", "activeConference": {
                "conferenceRecord": "conferenceRecords/record-id",
                "startTime": "2026-12-10T10:00:00Z"}},
        ]
        requests = []
        def opener(request, timeout):
            requests.append(request)
            return Response(pages.pop(0))
        client = GoogleMeetConferenceDiscovery(lambda: "token", opener=opener)
        result = client.discover_active("https://meet.google.com/abc-defg-hij")
        self.assertEqual(result.conference_record_name, "conferenceRecords/record-id")
        self.assertIn("/spaces/abc-defg-hij", requests[0].full_url)
        self.assertEqual(requests[0].get_header("Authorization"), "Bearer token")

    def test_fallback_requires_exactly_one_active_record(self):
        pages = [
            {"name": "spaces/space-id"},
            {"conferenceRecords": [
                {"name": "conferenceRecords/one", "space": "spaces/space-id", "endTime": None},
            ]},
        ]
        def opener(request, timeout): return Response(pages.pop(0))
        result = GoogleMeetConferenceDiscovery(lambda: "token", opener=opener).discover_active(
            "https://meet.google.com/abc-defg-hij")
        self.assertEqual(result.conference_record_name, "conferenceRecords/one")

    def test_ambiguous_or_missing_record_fails_closed(self):
        pages = [{"name": "spaces/space-id"}, {"conferenceRecords": []}]
        def opener(request, timeout): return Response(pages.pop(0))
        with self.assertRaises(ConferenceDiscoveryError):
            GoogleMeetConferenceDiscovery(lambda: "token", opener=opener).discover_active(
                "https://meet.google.com/abc-defg-hij")

    def test_invalid_meeting_url_rejected(self):
        with self.assertRaises(Exception):
            GoogleMeetConferenceDiscovery(lambda: "token").discover_active("https://evil.example")


if __name__ == "__main__": unittest.main()
