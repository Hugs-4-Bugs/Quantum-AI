import unittest
from datetime import datetime, timezone
from quantum_ai.meeting_interaction import (
    MeetingInteractionBlocked, build_participant_greeting,
)
from quantum_ai.speaker_attribution import AttributionBasis, SpeakerAttributionRegistry


class MeetingInteractionTests(unittest.TestCase):
    def setUp(self):
        registry = SpeakerAttributionRegistry()
        self.identity = registry.confirm(
            speaker_id="vexa:cluster-1",
            participant_resource_id="participants/123",
            display_label="Alice",
            basis=AttributionBasis.AUTHENTICATED_PLATFORM_RESOURCE,
            confirmed_by="google-meet-participant-api",
        )

    def build(self, now, timezone_name="Asia/Kolkata", **overrides):
        args = dict(
            identity=self.identity, now=now, meeting_timezone=timezone_name,
            consent_active=True, full_delegation_authorized=True,
        )
        args.update(overrides)
        return build_participant_greeting(**args)

    def test_uses_meeting_timezone_not_host_timezone(self):
        result = self.build(datetime(2026, 12, 15, 2, 0, tzinfo=timezone.utc))
        self.assertEqual(result.greeting, "Good morning, Alice.")
        self.assertEqual(result.local_hour, 7)

    def test_afternoon_and_evening_are_time_aware(self):
        afternoon = self.build(datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc))
        evening = self.build(datetime(2026, 12, 15, 13, 0, tzinfo=timezone.utc))
        self.assertEqual(afternoon.greeting, "Good afternoon, Alice.")
        self.assertEqual(evening.greeting, "Good evening, Alice.")

    def test_late_night_uses_neutral_hello(self):
        result = self.build(datetime(2026, 12, 15, 20, 0, tzinfo=timezone.utc))
        self.assertEqual(result.greeting, "Hello, Alice.")

    def test_capture_only_or_missing_consent_blocks_greeting(self):
        for overrides in (
            {"full_delegation_authorized": False},
            {"consent_active": False},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(MeetingInteractionBlocked):
                self.build(datetime(2026, 12, 15, 2, tzinfo=timezone.utc), **overrides)

    def test_unknown_or_unverified_identity_is_rejected(self):
        with self.assertRaises(MeetingInteractionBlocked):
            build_participant_greeting(
                None, now=datetime(2026, 12, 15, 2, tzinfo=timezone.utc),
                meeting_timezone="Asia/Kolkata", consent_active=True,
                full_delegation_authorized=True,
            )

    def test_repeat_contact_does_not_repeat_greeting(self):
        self.assertIsNone(self.build(
            datetime(2026, 12, 15, 2, tzinfo=timezone.utc), first_contact=False
        ))

    def test_naive_time_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build(datetime(2026, 12, 15, 7))

    def test_invalid_timezone_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build(datetime(2026, 12, 15, 2, tzinfo=timezone.utc), "Mars/Olympus")


if __name__ == "__main__":
    unittest.main()
