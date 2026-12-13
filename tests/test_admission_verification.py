import unittest
from quantum_ai.admission import (
    AdmissionAction, AdmissionPolicy, EstablishedParticipant, JoinRequest,
    MeetingSide, SideConfirmation, decide_admission,
)


class ParticipantSideVerificationTests(unittest.TestCase):
    def setUp(self):
        self.request = JoinRequest("req-1", "Unexpected Guest")
        self.host = EstablishedParticipant(
            "p-host", "Verified Host", MeetingSide.FOUNDER,
            "authenticated_platform_identity", is_host=True, host_identity_verified=True,
        )
        self.client = EstablishedParticipant(
            "p-client", "Client Lead", MeetingSide.CLIENT,
            "founder-confirmed at meeting start",
        )
        self.known = (self.host, self.client)

    def test_unlisted_request_asks_actual_host_and_holds(self):
        result = decide_admission(self.request, AdmissionPolicy(), established_participants=self.known)
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.ask_existing_participant)
        self.assertIn("actual meeting host", result.reason)

    def test_client_side_vouch_cannot_admit_guest(self):
        confirmation = SideConfirmation(
            "req-1", "p-client", MeetingSide.CLIENT, True,
            "Joining for product questions", host_approved=True,
        )
        result = decide_admission(
            self.request, AdmissionPolicy(),
            established_participants=self.known, confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)

    def test_verified_host_explicit_approval_admits_exact_request(self):
        confirmation = SideConfirmation(
            "req-1", "p-host", MeetingSide.FOUNDER, True, host_approved=True,
        )
        result = decide_admission(
            self.request, AdmissionPolicy(),
            established_participants=self.known, confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.ADMIT)

    def test_verified_host_denial_is_respected(self):
        confirmation = SideConfirmation(
            "req-1", "p-host", MeetingSide.UNKNOWN, False, host_approved=False,
        )
        result = decide_admission(
            self.request, AdmissionPolicy(),
            established_participants=self.known, confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.DENY)

    def test_unrecognized_confirmer_cannot_vouch(self):
        confirmation = SideConfirmation("req-1", "unknown-person", MeetingSide.CLIENT, True, host_approved=True)
        result = decide_admission(
            self.request, AdmissionPolicy(),
            established_participants=self.known, confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)

    def test_confirmation_for_different_request_cannot_vouch(self):
        confirmation = SideConfirmation("other-request", "p-host", MeetingSide.CLIENT, True, host_approved=True)
        result = decide_admission(
            self.request, AdmissionPolicy(),
            established_participants=self.known, confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)

    def test_missing_host_decision_holds(self):
        confirmation = SideConfirmation("req-1", "p-host", MeetingSide.CLIENT, True)
        result = decide_admission(
            self.request, AdmissionPolicy(),
            established_participants=self.known, confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)

    def test_unverified_host_claim_cannot_admit(self):
        claimed_host = EstablishedParticipant(
            "p-display-host", "Host", MeetingSide.FOUNDER, "display_name",
            is_host=True, host_identity_verified=False,
        )
        confirmation = SideConfirmation(
            "req-1", "p-display-host", MeetingSide.FOUNDER, True, host_approved=True,
        )
        result = decide_admission(
            self.request, AdmissionPolicy(),
            established_participants=(claimed_host,), confirmation=confirmation,
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)

    def test_explicit_block_and_security_flag_override_host_approval(self):
        confirmation = SideConfirmation("req-1", "p-host", MeetingSide.CLIENT, True, host_approved=True)
        blocked = JoinRequest("req-1", "Unexpected Guest", explicitly_blocked=True)
        flagged = JoinRequest("req-1", "Unexpected Guest", security_flag="reported impersonation")
        self.assertEqual(decide_admission(blocked, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation).action, AdmissionAction.DENY)
        self.assertEqual(decide_admission(flagged, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation).action, AdmissionAction.HOLD)

    def test_invited_guest_still_requires_host_decision_when_waiting_in_lobby(self):
        invited = JoinRequest("req-2", "Invited Guest", is_invited=True)
        result = decide_admission(invited, AdmissionPolicy())
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertIn("meeting invitation", result.question)

    def test_open_admission_does_not_skip_host_confirmation(self):
        result = decide_admission(self.request, AdmissionPolicy(open_admission=True), established_participants=self.known)
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.ask_existing_participant)


if __name__ == "__main__":
    unittest.main()
