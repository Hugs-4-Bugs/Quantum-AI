import unittest
from quantum_ai.meeting_runtime import ConsentState, MeetingRuntime, SessionState
from quantum_ai.policy import GateDecision, FounderApprovalEvidence, MeetingMode


class MeetingRuntimeTests(unittest.TestCase):
    def active(self, mode=MeetingMode.CAPTURE_ONLY):
        runtime = MeetingRuntime("meet-123", mode=mode)
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.GRANTED)
        return runtime

    def test_capture_requires_consent(self):
        runtime = MeetingRuntime("meet-123")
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
            MeetingRuntime("meet-123", third_party_inference_permitted=True)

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
        runtime = MeetingRuntime("meet-123", mode=MeetingMode.FULL_DELEGATION)
        self.assertEqual(runtime.request_commitment("follow_up_question").decision, GateDecision.BLOCK)
        active = self.active(MeetingMode.FULL_DELEGATION)
        active.stop()
        self.assertEqual(active.request_commitment("pricing").decision, GateDecision.BLOCK)

    def test_capture_only_blocks_commitment_even_when_verifier_accepts(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        runtime = MeetingRuntime(
            "meet-123", now=lambda: now,
            mode=MeetingMode.CAPTURE_ONLY,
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
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        runtime = MeetingRuntime(
            "meet-123", now=lambda: now,
            mode=MeetingMode.NOTES_ONLY,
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

    def test_commitment_gate_requires_matching_verified_approval(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        evidence = FounderApprovalEvidence(
            approval_id="approval-runtime-1", meeting_id="meet-123",
            commitment_type="pricing", approved_at=now,
        )
        runtime = MeetingRuntime(
            "meet-123", now=lambda: now,
            mode=MeetingMode.FULL_DELEGATION,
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
