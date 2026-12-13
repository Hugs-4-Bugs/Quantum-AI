import unittest

from quantum_ai.admission import (
    AdmissionAction, AdmissionPolicy, EstablishedParticipant, JoinRequest,
    MeetingSide, SideConfirmation, decide_admission, open_admission_policy,
)


class AdmissionPolicyTests(unittest.TestCase):
    def setUp(self):
        self.host = EstablishedParticipant(
            "host-1", "Verified host", MeetingSide.FOUNDER,
            "authenticated_platform_identity", is_host=True, host_identity_verified=True,
        )
        self.regular = EstablishedParticipant(
            "participant-1", "Existing participant", MeetingSide.CLIENT,
            "authenticated_platform_identity",
        )

    def test_invited_guest_is_not_automatically_admitted_from_calendar_listing(self):
        result = decide_admission(
            JoinRequest("r1", "A Guest", is_invited=True), AdmissionPolicy(),
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)
        self.assertIn("meeting host", result.question)

    def test_unlisted_guest_is_held_for_actual_host(self):
        result = decide_admission(
            JoinRequest("r2", "Unexpected Guest"), AdmissionPolicy(),
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.ask_existing_participant)
        self.assertTrue(result.requires_founder_approval)

    def test_verified_host_can_explicitly_admit_exact_request(self):
        request = JoinRequest("r3", "Unexpected Guest")
        confirmation = SideConfirmation(
            request_id="r3", confirmer_id="host-1",
            claimed_side=MeetingSide.THIRD_PARTY, confirms_affiliation=True,
            host_approved=True,
        )
        result = decide_admission(
            request, AdmissionPolicy(),
            established_participants=(self.host,), confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.ADMIT)
        self.assertFalse(result.requires_founder_approval)

    def test_non_host_participant_cannot_admit_even_if_they_vouch(self):
        request = JoinRequest("r4", "Guest")
        confirmation = SideConfirmation(
            "r4", "participant-1", MeetingSide.CLIENT, True, host_approved=True,
        )
        result = decide_admission(
            request, AdmissionPolicy(),
            established_participants=(self.regular,), confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)

    def test_unverified_host_claim_cannot_admit(self):
        claimed_host = EstablishedParticipant(
            "claimed-host", "Host by display name", MeetingSide.FOUNDER,
            "display_name", is_host=True, host_identity_verified=False,
        )
        confirmation = SideConfirmation(
            "r5", "claimed-host", MeetingSide.FOUNDER, True, host_approved=True,
        )
        result = decide_admission(
            JoinRequest("r5", "Guest"), AdmissionPolicy(),
            established_participants=(claimed_host,), confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)

    def test_verified_host_denial_is_respected(self):
        confirmation = SideConfirmation(
            "r6", "host-1", MeetingSide.UNKNOWN, False, host_approved=False,
        )
        result = decide_admission(
            JoinRequest("r6", "Guest"), AdmissionPolicy(),
            established_participants=(self.host,), confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.DENY)
        self.assertFalse(result.requires_founder_approval)

    def test_confirmation_for_a_different_request_is_rejected(self):
        confirmation = SideConfirmation(
            "some-other-request", "host-1", MeetingSide.CLIENT, True, host_approved=True,
        )
        result = decide_admission(
            JoinRequest("r7", "Guest"), AdmissionPolicy(),
            established_participants=(self.host,), confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)

    def test_open_admission_still_requires_verified_host_approval(self):
        result = decide_admission(
            JoinRequest("r8", "Unexpected Guest"), open_admission_policy(),
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.ask_existing_participant)
        self.assertTrue(result.requires_founder_approval)

    def test_open_admission_still_respects_explicit_block(self):
        result = decide_admission(
            JoinRequest("r9", "Blocked Guest", explicitly_blocked=True),
            open_admission_policy(),
        )
        self.assertEqual(result.action, AdmissionAction.DENY)

    def test_security_flag_holds_even_in_open_admission(self):
        result = decide_admission(
            JoinRequest("r10", "Guest", security_flag="reported impersonation"),
            open_admission_policy(),
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)

    def test_missing_identity_metadata_holds(self):
        result = decide_admission(JoinRequest("r11", ""), open_admission_policy())
        self.assertEqual(result.action, AdmissionAction.HOLD)


if __name__ == "__main__":
    unittest.main()
