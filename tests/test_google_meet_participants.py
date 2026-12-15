import json
import unittest

from quantum_ai.founder_presence import FounderPresenceMonitor, PresenceState
from quantum_ai.google_meet_participants import (
    GoogleMeetParticipantsClient, MeetParticipantsError,
)


class FakeResponse:
    def __init__(self, payload):
        self.body = json.dumps(payload).encode()
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, limit=-1):
        return self.body[:limit]


class GoogleMeetParticipantsTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.pages = [
            {"participants": [{"name": "conferenceRecords/abc123/participants/p1", "signedinUser": {"user": "users/founder", "displayName": "Prabhat"}, "latestEndTime": None}],
             "nextPageToken": "page-two"},
            {"participants": [{"name": "conferenceRecords/abc123/participants/p2", "anonymousUser": {"displayName": "Guest"}, "latestEndTime": None}]},
        ]
        def opener(request, timeout):
            self.requests.append((request, timeout))
            return FakeResponse(self.pages.pop(0))
        self.client = GoogleMeetParticipantsClient(
            lambda: "test-access-token",
            FounderPresenceMonitor("users/founder", consecutive_samples=1),
            opener=opener,
        )

    def test_fetches_all_pages_and_detects_exact_signed_in_founder(self):
        result = self.client.poll_once("conferenceRecords/abc123")
        self.assertEqual(result.observation.state, PresenceState.PRESENT)
        self.assertEqual(result.participant_count, 2)
        self.assertEqual(result.pages_read, 2)
        self.assertEqual(result.participants[0].display_label, "Prabhat")
        self.assertTrue(result.participants[0].identity_verified)
        self.assertEqual(result.participants[0].google_user_resource_id, "users/founder")
        self.assertEqual(result.participants[1].display_label, "Guest")
        self.assertFalse(result.participants[1].identity_verified)
        self.assertEqual(len(self.requests), 2)
        self.assertIn("pageToken=page-two", self.requests[1][0].full_url)
        self.assertEqual(self.requests[0][0].get_header("Authorization"), "Bearer test-access-token")

    def test_roster_only_poll_does_not_require_founder_presence_monitor(self):
        self.pages = [{
            "participants": [{
                "name": "conferenceRecords/abc123/participants/p1",
                "signedinUser": {"user": "users/founder", "displayName": "Prabhat"},
            }]
        }]
        client = GoogleMeetParticipantsClient(lambda: "test-access-token", monitor=None,
                                              opener=lambda request, timeout: FakeResponse(self.pages.pop(0)))
        result = client.poll_once("conferenceRecords/abc123")
        self.assertEqual(result.observation.state, PresenceState.UNKNOWN)
        self.assertEqual(result.participants[0].display_label, "Prabhat")
        self.assertTrue(result.participants[0].identity_verified)

    def test_display_name_without_signed_in_user_is_not_identity_proof(self):
        self.pages = [{
            "participants": [{
                "name": "conferenceRecords/abc123/participants/anon",
                "anonymousUser": {"displayName": "Guest"},
            }]
        }]
        result = self.client.poll_once("conferenceRecords/abc123")
        self.assertEqual(result.participants[0].display_label, "Guest")
        self.assertFalse(result.participants[0].identity_verified)
        self.assertIsNone(result.participants[0].google_user_resource_id)

    def test_malformed_participant_resource_is_not_exposed(self):
        self.pages = [{
            "participants": [{
                "name": "conferenceRecords/other/participants/p1",
                "signedinUser": {"user": "users/guest", "displayName": "Guest"},
            }]
        }]
        result = self.client.poll_once("conferenceRecords/abc123")
        self.assertEqual(result.participants, ())

    def test_rejects_untrusted_resource_name(self):
        with self.assertRaises(MeetParticipantsError):
            self.client.poll_once("https://evil.example/conferenceRecords/x")

    def test_rejects_invalid_token_provider_result(self):
        client = GoogleMeetParticipantsClient(
            lambda: "", FounderPresenceMonitor("users/founder")
        )
        with self.assertRaises(MeetParticipantsError):
            client.poll_once("conferenceRecords/abc123")

    def test_rejects_repeated_page_token(self):
        self.pages = [
            {"participants": [], "nextPageToken": "loop"},
            {"participants": [], "nextPageToken": "loop"},
        ]
        with self.assertRaises(MeetParticipantsError):
            self.client.poll_once("conferenceRecords/abc123")

    def test_rejects_malformed_participant_page(self):
        self.pages = [{"participants": "not-a-list"}]
        with self.assertRaises(MeetParticipantsError):
            self.client.poll_once("conferenceRecords/abc123")


if __name__ == "__main__":
    unittest.main()
