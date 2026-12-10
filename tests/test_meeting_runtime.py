import unittest
from quantum_ai.meeting_runtime import ConsentState, MeetingRuntime, SessionState
from quantum_ai.policy import GateDecision


class MeetingRuntimeTests(unittest.TestCase):
    def active(self):
        runtime = MeetingRuntime("meet-123")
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


if __name__ == "__main__":
    unittest.main()
