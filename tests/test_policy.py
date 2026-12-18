import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from quantum_ai.policy import (
    Delegation, DelegationStatus, GateDecision, MeetingMode,
    RuntimeReadiness, FounderApprovalEvidence, evaluate_join, may_make_commitment,
)


class PolicyTests(unittest.TestCase):
    def setUp(self):
        now = datetime.now(timezone.utc)
        self.now = now
        self.delegation = Delegation(
            delegation_id="delegation-0001",
            meeting_id="meet-abc",
            platform="google_meet",
            mode=MeetingMode.FULL_DELEGATION,
            issued_at=now - timedelta(minutes=1),
            expires_at=now + timedelta(minutes=20),
            founder_principal="founder",
            authority_profile="discovery-only",
        )
        self.ready = RuntimeReadiness(True, True, True, True, True, True, True)

    def test_all_gates_allow_exact_meeting(self):
        result = evaluate_join(self.delegation, "meet-abc", self.ready, self.now)
        self.assertEqual(result.decision, GateDecision.ALLOW)

    def test_missing_delegation_blocks(self):
        result = evaluate_join(None, "meet-abc", self.ready, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_wrong_meeting_blocks(self):
        result = evaluate_join(self.delegation, "other-meeting", self.ready, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_delegation_issued_in_future_blocks(self):
        future = replace(self.delegation, issued_at=self.now + timedelta(seconds=1))
        result = evaluate_join(future, "meet-abc", self.ready, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertIn("issue time", result.reason)

    def test_delegation_expiry_before_issue_blocks(self):
        invalid = replace(self.delegation, expires_at=self.delegation.issued_at)
        result = evaluate_join(invalid, "meet-abc", self.ready, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertIn("expiry", result.reason)

    def test_timezone_without_utc_offset_blocks(self):
        from datetime import tzinfo
        class InvalidTimezone(tzinfo):
            def utcoffset(self, dt): return None
        invalid_now = datetime(2026, 12, 10, 10, tzinfo=InvalidTimezone())
        result = evaluate_join(self.delegation, "meet-abc", self.ready, invalid_now)
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_expired_delegation_blocks(self):
        expired = replace(self.delegation, expires_at=self.now - timedelta(seconds=1))
        result = evaluate_join(expired, "meet-abc", self.ready, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_missing_go_authorization_blocks(self):
        not_authorized = RuntimeReadiness(True, True, True, True, False, True, True)
        result = evaluate_join(self.delegation, "meet-abc", not_authorized, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertIn("ChatGPT Go", result.reason)

    def test_capture_only_allows_transcription_without_meet_duplex_route_or_inference(self):
        capture_only = replace(self.delegation, mode=MeetingMode.CAPTURE_ONLY)
        no_inference_or_duplex = RuntimeReadiness(True, True, True, True, False, False, True)
        result = evaluate_join(capture_only, "meet-abc", no_inference_or_duplex, self.now)
        self.assertEqual(result.decision, GateDecision.ALLOW)
        self.assertIn("all readiness gates passed", result.reason)

    def test_full_delegation_requires_approved_media_routes(self):
        no_media = RuntimeReadiness(True, True, True, True, True, False, True)
        result = evaluate_join(self.delegation, "meet-abc", no_media, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertIn("media routes", result.reason)

    def test_full_delegation_still_requires_go_inference_authorization(self):
        no_inference = RuntimeReadiness(True, True, True, True, False, True, True)
        result = evaluate_join(self.delegation, "meet-abc", no_inference, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertIn("ChatGPT Go", result.reason)

    def test_consent_withdrawal_blocks(self):
        withdrawn = RuntimeReadiness(True, True, True, False, True, True, True)
        result = evaluate_join(self.delegation, "meet-abc", withdrawn, self.now)
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_restricted_commitment_requires_authenticated_meeting_scoped_approval(self):
        now = datetime.now(timezone.utc)
        evidence = FounderApprovalEvidence(
            approval_id="approval-001", meeting_id="meet-abc",
            commitment_type="pricing", approved_at=now,
        )
        self.assertEqual(
            may_make_commitment("pricing", meeting_id="meet-abc", now=now).decision,
            GateDecision.BLOCK,
        )
        self.assertEqual(
            may_make_commitment(
                "pricing", meeting_id="meet-abc", founder_approval=evidence,
                approval_verifier=lambda _proof: False, now=now,
            ).decision,
            GateDecision.BLOCK,
        )
        approved = may_make_commitment(
            "pricing", meeting_id="meet-abc", founder_approval=evidence,
            approval_verifier=lambda _proof: True, now=now,
        )
        self.assertEqual(approved.decision, GateDecision.ALLOW)

    def test_commitment_approval_cannot_cross_meetings_or_actions(self):
        now = datetime.now(timezone.utc)
        evidence = FounderApprovalEvidence(
            approval_id="approval-002", meeting_id="meet-other",
            commitment_type="pricing", approved_at=now,
        )
        result = may_make_commitment(
            "pricing", meeting_id="meet-abc", founder_approval=evidence,
            approval_verifier=lambda _proof: True, now=now,
        )
        self.assertEqual(result.decision, GateDecision.BLOCK)

        wrong_action = FounderApprovalEvidence(
            approval_id="approval-wrong-action", meeting_id="meet-abc",
            commitment_type="scope", approved_at=now,
        )
        result = may_make_commitment(
            "pricing", meeting_id="meet-abc", founder_approval=wrong_action,
            approval_verifier=lambda _proof: True, now=now,
        )
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_expired_or_naive_founder_approval_is_blocked(self):
        now = datetime.now(timezone.utc)
        stale = FounderApprovalEvidence(
            approval_id="approval-003", meeting_id="meet-abc",
            commitment_type="pricing", approved_at=now - timedelta(minutes=6),
        )
        result = may_make_commitment(
            "pricing", meeting_id="meet-abc", founder_approval=stale,
            approval_verifier=lambda _proof: True, now=now,
        )
        self.assertEqual(result.decision, GateDecision.BLOCK)
        naive = FounderApprovalEvidence(
            approval_id="approval-004", meeting_id="meet-abc",
            commitment_type="pricing", approved_at=datetime.now(),
        )
        result = may_make_commitment(
            "pricing", meeting_id="meet-abc", founder_approval=naive,
            approval_verifier=lambda _proof: True, now=now,
        )
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_unknown_commitment_type_fails_closed(self):
        result = may_make_commitment("arbitrary_tool_action", meeting_id="meet-abc")
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_approval_verifier_exception_fails_closed(self):
        now = datetime.now(timezone.utc)
        evidence = FounderApprovalEvidence(
            approval_id="approval-verifier-error", meeting_id="meet-abc",
            commitment_type="pricing", approved_at=now,
        )
        def broken_verifier(_proof):
            raise RuntimeError("verification backend unavailable")
        result = may_make_commitment(
            "pricing", meeting_id="meet-abc", founder_approval=evidence,
            approval_verifier=broken_verifier, now=now,
        )
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_approval_verifier_can_enforce_single_use_receipts(self):
        now = datetime.now(timezone.utc)
        evidence = FounderApprovalEvidence(
            approval_id="approval-single-use", meeting_id="meet-abc",
            commitment_type="pricing", approved_at=now,
        )
        consumed: set[str] = set()
        def consume_once(proof):
            if proof.approval_id in consumed:
                return False
            consumed.add(proof.approval_id)
            return True
        first = may_make_commitment(
            "pricing", meeting_id="meet-abc", founder_approval=evidence,
            approval_verifier=consume_once, now=now,
        )
        second = may_make_commitment(
            "pricing", meeting_id="meet-abc", founder_approval=evidence,
            approval_verifier=consume_once, now=now,
        )
        self.assertEqual(first.decision, GateDecision.ALLOW)
        self.assertEqual(second.decision, GateDecision.BLOCK)

    def test_non_binding_conversation_action_is_not_authorized_by_commitment_gate(self):
        # CAPTURE_ONLY is silent. A commitment gate cannot double as a conversation gate.
        for action in ("follow_up_question", "question", "meeting_summary"):
            with self.subTest(action=action):
                result = may_make_commitment(action, meeting_id="meet-abc")
                self.assertEqual(result.decision, GateDecision.BLOCK)


if __name__ == "__main__":
    unittest.main()
