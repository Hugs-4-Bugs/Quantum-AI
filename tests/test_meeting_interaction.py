import unittest
from datetime import datetime, timedelta, timezone
from quantum_ai.meeting_interaction import (
    MeetingInteractionBlocked, build_participant_greeting,
)
from quantum_ai.policy import (
    Delegation, DelegationStatus, MeetingMode, RuntimeReadiness,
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
        self.now = datetime(2026, 12, 15, 2, 0, tzinfo=timezone.utc)
        self.delegation = Delegation(
            delegation_id="delegation-1", meeting_id="meeting-1", platform="google_meet",
            mode=MeetingMode.FULL_DELEGATION, issued_at=self.now - timedelta(minutes=1),
            expires_at=self.now + timedelta(hours=1), founder_principal="founder",
            authority_profile="discovery",
            status=DelegationStatus.ACTIVE,
        )
        self.readiness = RuntimeReadiness(
            platform_supported=True, ai_disclosure_delivered=True, consent_granted=True,
            consent_not_withdrawn=True, go_inference_authorized=True,
            media_routes_approved=True, cost_within_limit=True,
        )

    def build(self, now=None, timezone_name="Asia/Kolkata", **overrides):
        clock = now or self.now
        delegation = overrides.pop("delegation", Delegation(
            delegation_id="delegation-1", meeting_id="meeting-1", platform="google_meet",
            mode=MeetingMode.FULL_DELEGATION, issued_at=clock - timedelta(minutes=1),
            expires_at=clock + timedelta(hours=1), founder_principal="founder",
            authority_profile="discovery", status=DelegationStatus.ACTIVE,
        ))
        args = dict(
            identity=self.identity, now=clock, meeting_timezone=timezone_name,
            delegation=delegation, requested_meeting_id="meeting-1",
            readiness=self.readiness,
        )
        args.update(overrides)
        return build_participant_greeting(**args)

    def test_uses_meeting_timezone_not_host_timezone(self):
        result = self.build()
        self.assertEqual(result.greeting, "Good morning, Alice.")
        self.assertEqual(result.local_hour, 7)

    def test_afternoon_and_evening_are_time_aware(self):
        afternoon_now = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)
        evening_now = datetime(2026, 12, 15, 13, 0, tzinfo=timezone.utc)
        afternoon = self.build(afternoon_now)
        evening = self.build(evening_now)
        self.assertEqual(afternoon.greeting, "Good afternoon, Alice.")
        self.assertEqual(evening.greeting, "Good evening, Alice.")

    def test_late_night_uses_neutral_hello(self):
        late_night = datetime(2026, 12, 15, 20, 0, tzinfo=timezone.utc)
        result = self.build(late_night)
        self.assertEqual(result.greeting, "Hello, Alice.")

    def test_capture_only_and_notes_only_cannot_greet(self):
        for mode in (MeetingMode.CAPTURE_ONLY, MeetingMode.NOTES_ONLY):
            delegation = Delegation(
                delegation_id="d", meeting_id="meeting-1", platform="google_meet",
                mode=mode, issued_at=self.now - timedelta(minutes=1),
                expires_at=self.now + timedelta(hours=1), founder_principal="founder",
                authority_profile="discovery",
            )
            with self.subTest(mode=mode), self.assertRaises(MeetingInteractionBlocked):
                self.build(delegation=delegation)

    def test_missing_consent_or_inference_entitlement_blocks_greeting(self):
        for changes in (
            {"consent_granted": False},
            {"consent_not_withdrawn": False},
            {"go_inference_authorized": False},
        ):
            readiness = RuntimeReadiness(
                platform_supported=True, ai_disclosure_delivered=True,
                consent_granted=changes.get("consent_granted", True),
                consent_not_withdrawn=changes.get("consent_not_withdrawn", True),
                go_inference_authorized=changes.get("go_inference_authorized", True),
                media_routes_approved=True, cost_within_limit=True,
            )
            with self.subTest(changes=changes), self.assertRaises(MeetingInteractionBlocked):
                self.build(readiness=readiness)

    def test_unknown_or_unverified_identity_is_rejected(self):
        with self.assertRaises(MeetingInteractionBlocked):
            self.build(identity=None)

    def test_wrong_meeting_or_expired_delegation_is_rejected(self):
        with self.assertRaises(MeetingInteractionBlocked):
            self.build(requested_meeting_id="another-meeting")
        expired = Delegation(
            delegation_id="d", meeting_id="meeting-1", platform="google_meet",
            mode=MeetingMode.FULL_DELEGATION, issued_at=self.now - timedelta(hours=2),
            expires_at=self.now - timedelta(hours=1), founder_principal="founder",
            authority_profile="discovery",
        )
        with self.assertRaises(MeetingInteractionBlocked):
            self.build(delegation=expired)

    def test_repeat_contact_does_not_repeat_greeting(self):
        self.assertIsNone(self.build(first_contact=False))

    def test_naive_time_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build(datetime(2026, 12, 15, 7))

    def test_invalid_timezone_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build(timezone_name="Mars/Olympus")


if __name__ == "__main__":
    unittest.main()
