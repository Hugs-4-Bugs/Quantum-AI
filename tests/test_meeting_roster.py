import unittest
from types import SimpleNamespace
from unittest.mock import patch

from quantum_ai.meeting_roster import MeetingRosterError, MeetingRosterReader


class MeetingRosterReaderTests(unittest.TestCase):
    def test_reads_platform_labels_without_claiming_speaker_attribution(self):
        discovery = SimpleNamespace(
            discover_active=lambda url: SimpleNamespace(conference_record_name="conferenceRecords/abc")
        )
        participant = SimpleNamespace(
            participant_resource_name="conferenceRecords/abc/participants/p1",
            display_label="Client",
            identity_kind="signed_in_user",
            google_user_resource_id="users/client",
            identity_verified=True,
        )
        client = SimpleNamespace(
            poll_once=lambda record: SimpleNamespace(participants=(participant,))
        )
        with patch("quantum_ai.meeting_roster.GoogleMeetConferenceDiscovery", return_value=discovery), \
             patch("quantum_ai.meeting_roster.GoogleMeetParticipantsClient", return_value=client) as factory:
            reader = MeetingRosterReader("https://meet.google.com/abc-defg-hij", lambda: "token")
            roster = reader.poll_once()
        self.assertEqual(factory.call_args.kwargs["monitor"], None)
        self.assertEqual(roster[0]["display_label"], "Client")
        self.assertTrue(roster[0]["identity_verified"])
        self.assertEqual(roster[0]["google_user_resource_id"], "users/client")
        self.assertNotIn("speaker_id", roster[0])

    def test_from_vault_rejects_google_identity_mismatch(self):
        provider = SimpleNamespace(
            verify_identity=lambda: {"sub": "other-subject", "email": "mailtoprabhat72@gmail.com"},
            access_token=lambda: "token",
        )
        with patch("quantum_ai.google_oauth.GoogleTokenProvider.from_vault", return_value=provider):
            with self.assertRaisesRegex(MeetingRosterError, "does not match"):
                MeetingRosterReader.from_vault(
                    "https://meet.google.com/abc-defg-hij",
                    expected_google_subject="approved-subject",
                    expected_google_email="mailtoprabhat72@gmail.com",
                )

    def test_fails_closed_when_active_conference_cannot_be_resolved(self):
        with patch(
            "quantum_ai.meeting_roster.GoogleMeetConferenceDiscovery",
            side_effect=RuntimeError("not accessible"),
        ):
            with self.assertRaisesRegex(MeetingRosterError, "active Google Meet"):
                MeetingRosterReader("https://meet.google.com/abc-defg-hij", lambda: "token")


if __name__ == "__main__":
    unittest.main()
