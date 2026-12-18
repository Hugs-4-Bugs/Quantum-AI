import unittest
from datetime import datetime, timedelta, timezone

from quantum_ai.meeting_runtime import ConsentState, MeetingRuntime, SessionState
from quantum_ai.policy import (
    Delegation, DelegationStatus, GateDecision, FounderApprovalEvidence, MeetingMode,
)


class MeetingRuntimeTests(unittest.TestCase):
    def delegation(self, mode=MeetingMode.CAPTURE_ONLY, *, now=None, status=DelegationStatus.ACTIVE):
        current = now or datetime.now(timezone.utc)
        return Delegation(
            delegation_id="delegation-runtime-test",
            meeting_id="meet-123",
            platform="google_meet",
            mode=mode,
            issued_at=current - timedelta(seconds=1),
            expires_at=current + timedelta(hours=1),
            founder_principal="founder",
            authority_profile="capture-only" if mode is MeetingMode.CAPTURE_ONLY else "delegated",
            status=status,
        )

    def active(self, mode=MeetingMode.CAPTURE_ONLY, *, delegation_verifier=None):
        now = datetime.now(timezone.utc)
        delegation = self.delegation(mode, now=now)
        runtime = MeetingRuntime(
            delegation,
            now=lambda: now,
            delegation_verifier=delegation_verifier or (lambda candidate: candidate is delegation),
        )
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.GRANTED)
        return runtime

    def test_capture_requires_consent(self):
        runtime = MeetingRuntime(self.delegation())
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.DENIED)
        self.assertEqual(runtime.snapshot().state, SessionState.STOPPED)
        self.assertFalse(runtime.snapshot().capture_enabled)

    def test_withdrawal_stops_capture_and_speech(self):
        runtime = self.active()
        runtime.withdraw_consent()
        self.assertFalse(runtime.snapshot().capture_enabled)
        self.assertFalse(runtime.snapshot().speaking_enabled)

    def test_meeting_speech_remains_disabled_even_with_consent_and_route(self):
        runtime = self.active()
        with self.assertRaisesRegex(RuntimeError, "written provider authorization"):
            runtime.enable_speaking(output_route_verified=True)
        self.assertFalse(runtime.snapshot().speaking_enabled)

    def test_participant_triggered_inference_is_always_blocked(self):
        runtime = self.active()
        self.assertEqual(runtime.authorize_transcript_inference().decision, GateDecision.BLOCK)
        self.assertFalse(runtime.snapshot().inference_enabled)

    def test_no_runtime_flag_can_enable_participant_triggered_inference(self):
        with self.assertRaises(TypeError):
            MeetingRuntime(self.delegation(), third_party_inference_permitted=True)

    def test_runtime_mode_cannot_be_overridden_independently_of_delegation(self):
        with self.assertRaises(TypeError):
            MeetingRuntime(self.delegation(MeetingMode.CAPTURE_ONLY), mode=MeetingMode.FULL_DELEGATION)

    def test_runtime_delegation_and_meeting_identity_are_read_only(self):
        delegation = self.delegation(MeetingMode.CAPTURE_ONLY)
        runtime = MeetingRuntime(delegation)
        with self.assertRaises(AttributeError):
            runtime.delegation = self.delegation(MeetingMode.FULL_DELEGATION)
        with self.assertRaises(AttributeError):
            runtime.meeting_id = "different-meeting"
        self.assertIs(runtime.delegation, delegation)
        self.assertEqual(runtime.meeting_id, delegation.meeting_id)

    def test_handover_requires_founder_presence(self):
        runtime = self.active()
        runtime.request_handover("founder requested")
        with self.assertRaises(RuntimeError):
            runtime.founder_accepts_handover()
        runtime.observe_founder_presence(True)
        runtime.founder_accepts_handover()
        self.assertEqual(runtime.snapshot().state, SessionState.FOUNDER_CONTROL)

    def test_commitment_gate(self):
        self.assertEqual(self.active().request_commitment("pricing").decision, GateDecision.BLOCK)

    def test_commitment_gate_does_not_accept_a_caller_asserted_boolean(self):
        runtime = self.active(MeetingMode.FULL_DELEGATION)
        result = runtime.request_commitment("pricing", True)
        self.assertEqual(result.decision, GateDecision.BLOCK)

    def test_commitment_gate_blocks_outside_active_consented_ai_session(self):
        now = datetime.now(timezone.utc)
        delegation = self.delegation(MeetingMode.FULL_DELEGATION, now=now)
        runtime = MeetingRuntime(
            delegation, now=lambda: now,
            delegation_verifier=lambda candidate: candidate is delegation,
        )
        self.assertEqual(runtime.request_commitment("follow_up_question").decision, GateDecision.BLOCK)
        active = self.active(MeetingMode.FULL_DELEGATION)
        active.stop()
        self.assertEqual(active.request_commitment("pricing").decision, GateDecision.BLOCK)

    def test_capture_only_blocks_commitment_even_when_verifier_accepts(self):
        now = datetime.now(timezone.utc)
        delegation = self.delegation(MeetingMode.CAPTURE_ONLY, now=now)
        runtime = MeetingRuntime(
            delegation, now=lambda: now,
            delegation_verifier=lambda _delegation: True,
            founder_approval_verifier=lambda _proof: True,
        )
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.GRANTED)
        evidence = FounderApprovalEvidence(
            approval_id="approval-capture-only", meeting_id="meet-123",
            commitment_type="pricing", approved_at=now,
        )
        result = runtime.request_commitment("pricing", evidence)
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertIn("CAPTURE_ONLY", result.reason)

    def test_notes_only_blocks_commitment_even_when_verifier_accepts(self):
        now = datetime.now(timezone.utc)
        delegation = self.delegation(MeetingMode.NOTES_ONLY, now=now)
        runtime = MeetingRuntime(
            delegation, now=lambda: now,
            delegation_verifier=lambda _delegation: True,
            founder_approval_verifier=lambda _proof: True,
        )
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.GRANTED)
        evidence = FounderApprovalEvidence(
            approval_id="approval-notes-only", meeting_id="meet-123",
            commitment_type="pricing", approved_at=now,
        )
        self.assertEqual(runtime.request_commitment("pricing", evidence).decision, GateDecision.BLOCK)

    def test_full_delegation_commitment_requires_trusted_delegation_verifier(self):
        now = datetime.now(timezone.utc)
        delegation = self.delegation(MeetingMode.FULL_DELEGATION, now=now)
        runtime = MeetingRuntime(
            delegation, now=lambda: now,
            founder_approval_verifier=lambda _proof: True,
        )
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.GRANTED)
        evidence = FounderApprovalEvidence(
            approval_id="approval-no-delegation-verifier", meeting_id="meet-123",
            commitment_type="pricing", approved_at=now,
        )
        result = runtime.request_commitment("pricing", evidence)
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertIn("delegation could not be authenticated", result.reason)

    def test_expired_or_revoked_delegation_blocks_even_when_verifier_accepts(self):
        now = datetime.now(timezone.utc)
        expired = Delegation(
            delegation_id="expired", meeting_id="meet-123", platform="google_meet",
            mode=MeetingMode.FULL_DELEGATION,
            issued_at=now - timedelta(hours=2), expires_at=now - timedelta(hours=1),
            founder_principal="founder", authority_profile="delegated",
        )
        runtime = MeetingRuntime(
            expired, now=lambda: now,
            delegation_verifier=lambda _delegation: True,
            founder_approval_verifier=lambda _proof: True,
        )
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.GRANTED)
        evidence = FounderApprovalEvidence(
            approval_id="approval-expired", meeting_id="meet-123",
            commitment_type="pricing", approved_at=now,
        )
        self.assertEqual(runtime.request_commitment("pricing", evidence).decision, GateDecision.BLOCK)

        revoked = self.delegation(MeetingMode.FULL_DELEGATION, now=now, status=DelegationStatus.REVOKED)
        revoked_runtime = MeetingRuntime(
            revoked, now=lambda: now,
            delegation_verifier=lambda _delegation: True,
            founder_approval_verifier=lambda _proof: True,
        )
        revoked_runtime.begin_disclosure()
        revoked_runtime.disclosure_delivered()
        revoked_runtime.record_consent(ConsentState.GRANTED)
        self.assertEqual(revoked_runtime.request_commitment("pricing", evidence).decision, GateDecision.BLOCK)

    def test_commitment_gate_requires_matching_verified_approval(self):
        now = datetime.now(timezone.utc)
        delegation = self.delegation(MeetingMode.FULL_DELEGATION, now=now)
        evidence = FounderApprovalEvidence(
            approval_id="approval-runtime-1", meeting_id="meet-123",
            commitment_type="pricing", approved_at=now,
        )
        runtime = MeetingRuntime(
            delegation, now=lambda: now,
            delegation_verifier=lambda candidate: candidate is delegation,
            founder_approval_verifier=lambda proof: proof.approval_id == "approval-runtime-1",
        )
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.GRANTED)
        result = runtime.request_commitment("pricing", evidence)
        self.assertEqual(result.decision, GateDecision.ALLOW)
        self.assertIn("commitment_authorized", [event.event_type for event in runtime.snapshot().events])


if __name__ == "__main__":
    unittest.main()
