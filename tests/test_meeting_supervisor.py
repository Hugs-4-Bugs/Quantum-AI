import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
from quantum_ai.meeting_runtime import MeetingRuntime, ConsentState
from quantum_ai.policy import Delegation, RuntimeReadiness
from quantum_ai.vexa import MeetingRef
from quantum_ai.meeting_supervisor import MeetingCaptureSupervisor, MeetingCaptureError


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,10,10,tzinfo=timezone.utc)
        self.runtime = MeetingRuntime("meet-1", now=lambda:self.now)
        self.runtime.begin_disclosure()
        self.runtime.disclosure_delivered()
        self.runtime.record_consent(ConsentState.GRANTED)
        self.pipeline = MeetingEvidencePipeline("meet-1")
        self.pipeline.grant_consent()
        self.client = Mock()
        self.client.join_google_meet.return_value={"id":"bot-1"}
        self.client.get_transcript.return_value={
            "platform":"google_meet","native_meeting_id":"abc-defg-hij",
            "segments":[{"start_time":1.0,"end_time":2.0,"text":"Hi",
                         "speaker":"Guest","completed":True}]}
        self.supervisor = MeetingCaptureSupervisor(
            client=self.client,runtime=self.runtime,pipeline=self.pipeline,
            meeting_url="https://meet.google.com/abc-defg-hij",meeting_started_at=self.now)
        self.delegation = Mock(spec=Delegation)
        self.readiness = Mock(spec=RuntimeReadiness)

    def test_join_poll_stop_and_report_draft(self):
        self.supervisor.start(self.delegation,self.readiness)
        self.assertEqual(self.supervisor.poll_once(),1)
        self.supervisor.stop()
        self.client.leave_google_meet.assert_called_once_with("abc-defg-hij")
        report=self.supervisor.build_founder_report_draft(
            meeting_title="Discovery",ended_at=self.now,ai_disclosure="AI disclosed.")
        self.assertIn("Hi",report.summary[0])
        self.assertEqual(report.decisions,())

    def test_requires_consent_before_join(self):
        runtime=MeetingRuntime("no-consent")
        sup=MeetingCaptureSupervisor(client=self.client,runtime=runtime,
            pipeline=self.pipeline,meeting_url="https://meet.google.com/abc-defg-hij",
            meeting_started_at=self.now)
        with self.assertRaises(MeetingCaptureError): sup.start(self.delegation,self.readiness)
        self.client.join_google_meet.assert_not_called()

    def test_consent_withdrawal_purges_and_stops(self):
        self.supervisor.start(self.delegation,self.readiness)
        self.supervisor.poll_once()
        self.supervisor.withdraw_consent()
        self.client.leave_google_meet.assert_called_once_with("abc-defg-hij")
        self.assertFalse(self.pipeline.consent_active)
        self.assertEqual(self.pipeline._evidence,[])

    def test_poll_failure_fails_closed(self):
        self.supervisor.start(self.delegation,self.readiness)
        self.client.get_transcript.side_effect=RuntimeError("network")
        with self.assertRaises(MeetingCaptureError): self.supervisor.poll_once()
        self.client.leave_google_meet.assert_called_once_with("abc-defg-hij")
        self.assertFalse(self.pipeline.consent_active)


if __name__=="__main__": unittest.main()
