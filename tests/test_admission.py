import unittest

from quantum_ai.admission import (
    AdmissionAction, AdmissionPolicy, JoinRequest, decide_admission, open_admission_policy,
)


class AdmissionPolicyTests(unittest.TestCase):
    def test_invited_guest_admitted_without_other_checks(self):
        result = decide_admission(JoinRequest("r1", "A Guest", is_invited=True), AdmissionPolicy())
        self.assertEqual(result.action, AdmissionAction.ADMIT)

    def test_unlisted_guest_is_not_rejected_by_default(self):
        result = decide_admission(JoinRequest("r2", "Unexpected Guest"), AdmissionPolicy())
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)

    def test_open_admission_still_requires_side_confirmation(self):
        result = decide_admission(JoinRequest("r3", "Unexpected Guest"), open_admission_policy())
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.ask_existing_participant)
        self.assertTrue(result.requires_founder_approval)

    def test_open_admission_still_respects_explicit_block(self):
        result = decide_admission(
            JoinRequest("r4", "Blocked Guest", explicitly_blocked=True),
            open_admission_policy(),
        )
        self.assertEqual(result.action, AdmissionAction.DENY)

    def test_security_flag_holds_even_in_open_admission(self):
        result = decide_admission(
            JoinRequest("r5", "Guest", security_flag="reported impersonation"),
            open_admission_policy(),
        )
        self.assertEqual(result.action, AdmissionAction.HOLD)
        self.assertTrue(result.requires_founder_approval)

    def test_missing_identity_metadata_holds(self):
        result = decide_admission(JoinRequest("r6", ""), open_admission_policy())
        self.assertEqual(result.action, AdmissionAction.HOLD)


if __name__ == "__main__":
    unittest.main()
