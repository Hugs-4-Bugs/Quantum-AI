import unittest
from quantum_ai.admission import (
    AdmissionAction, AdmissionPolicy, EstablishedParticipant, JoinRequest,
    MeetingSide, SideConfirmation, decide_admission,
)

class ParticipantSideVerificationTests(unittest.TestCase):
    def setUp(self):
        self.request = JoinRequest("req-1", "Unexpected Guest")
        self.founder = EstablishedParticipant("p-founder", "Quantum-AI", MeetingSide.FOUNDER, "founder delegation")
        self.client = EstablishedParticipant("p-client", "Client Lead", MeetingSide.CLIENT, "founder-confirmed at meeting start")
        self.known = (self.founder, self.client)

    def test_unlisted_request_asks_established_participant_and_holds(self):
        result = decide_admission(self.request, AdmissionPolicy(), established_participants=self.known)
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.ask_existing_participant)
        self.assertIn("Unexpected Guest", result.question)

    def test_client_side_vouch_admits_unlisted_guest(self):
        confirmation = SideConfirmation("req-1", "p-client", MeetingSide.CLIENT, True, "Joining for product questions")
        result = decide_admission(self.request, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation)
        self.assertEqual(result.action, AdmissionAction.ADMIT)
        self.assertIn("not verified identity", result.reason)

    def test_founder_side_vouch_admits_unlisted_guest(self):
        confirmation = SideConfirmation("req-1", "p-founder", MeetingSide.FOUNDER, True)
        result = decide_admission(self.request, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation)
        self.assertEqual(result.action, AdmissionAction.ADMIT)

    def test_unrecognized_confirmer_cannot_vouch(self):
        confirmation = SideConfirmation("req-1", "unknown-person", MeetingSide.CLIENT, True)
        result = decide_admission(self.request, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation)
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)

    def test_confirmation_for_different_request_cannot_vouch(self):
        confirmation = SideConfirmation("other-request", "p-client", MeetingSide.CLIENT, True)
        result = decide_admission(self.request, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation)
        self.assertEqual(result.action, AdmissionAction.HOLD)

    def test_no_vouch_holds_for_founder(self):
        confirmation = SideConfirmation("req-1", "p-client", MeetingSide.UNKNOWN, False)
        result = decide_admission(self.request, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation)
        self.assertEqual(result.action, AdmissionAction.HOLD)

    def test_explicit_block_and_security_flag_override_vouch(self):
        confirmation = SideConfirmation("req-1", "p-client", MeetingSide.CLIENT, True)
        blocked = JoinRequest("req-1", "Unexpected Guest", explicitly_blocked=True)
        flagged = JoinRequest("req-1", "Unexpected Guest", security_flag="reported impersonation")
        self.assertEqual(decide_admission(blocked, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation).action, AdmissionAction.DENY)
        self.assertEqual(decide_admission(flagged, AdmissionPolicy(), established_participants=self.known, confirmation=confirmation).action, AdmissionAction.HOLD)

    def test_invited_guest_admitted(self):
        invited = JoinRequest("req-2", "Invited Guest", is_invited=True)
        self.assertEqual(decide_admission(invited, AdmissionPolicy()).action, AdmissionAction.ADMIT)

    def test_open_admission_does_not_skip_side_confirmation(self):
        result = decide_admission(self.request, AdmissionPolicy(open_admission=True), established_participants=self.known)
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.ask_existing_participant)

if __name__ == "__main__":
    unittest.main()
