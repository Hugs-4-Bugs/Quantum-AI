import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
from quantum_ai.meeting_runtime import MeetingRuntime, ConsentState
from quantum_ai.policy import Delegation, RuntimeReadiness, MeetingMode
from quantum_ai.vexa import MeetingRef
from quantum_ai.meeting_supervisor import MeetingCaptureSupervisor, MeetingCaptureError


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026,12,10,10,tzinfo=timezone.utc)
        self.delegation = Delegation(
            delegation_id="delegation-test", meeting_id="abc-defg-hij",
            platform="google_meet", mode=MeetingMode.CAPTURE_ONLY,
            issued_at=self.now, expires_at=self.now.replace(hour=11),
            founder_principal="founder", authority_profile="capture-only",
        )
        self.runtime = MeetingRuntime(self.delegation, now=lambda:self.now)
        self.runtime.begin_disclosure()
        self.runtime.disclosure_delivered()
        self.runtime.record_consent(ConsentState.GRANTED)
        self.pipeline = MeetingEvidencePipeline("abc-defg-hij")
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
        self.readiness = RuntimeReadiness(True, True, True, True, False, False, True)

    def test_audit_ledger_records_join_leave(self):
        class FakeLedger:
            def __init__(self): self.events=[]
            def append(self,event): self.events.append(event)
        ledger=FakeLedger()
        supervisor=MeetingCaptureSupervisor(client=self.client,runtime=self.runtime,pipeline=self.pipeline,
            meeting_url="https://meet.google.com/abc-defg-hij",meeting_started_at=self.now,
            audit_ledger=ledger,delegation_id="delegation-1")
        supervisor.start(self.delegation,self.readiness)
        self.assertEqual(supervisor.poll_once(), 1)
        supervisor.stop()
        self.assertEqual([event.event_type.value for event in ledger.events],
            ["delegation.accepted","consent.granted","bot.join_requested",
             "transcript.received","bot.left"])

    def test_audit_failure_blocks_join(self):
        class BrokenLedger:
            def append(self,event): raise OSError("disk full")
        supervisor=MeetingCaptureSupervisor(client=self.client,runtime=self.runtime,pipeline=self.pipeline,
            meeting_url="https://meet.google.com/abc-defg-hij",meeting_started_at=self.now,
            audit_ledger=BrokenLedger())
        with self.assertRaises(MeetingCaptureError): supervisor.start(self.delegation,self.readiness)
        self.client.join_google_meet.assert_not_called()
        self.assertFalse(self.pipeline.consent_active)

    def test_join_poll_stop_and_report_draft(self):
        self.supervisor.start(self.delegation,self.readiness)
        self.assertEqual(self.supervisor.poll_once(),1)
        self.supervisor.stop()
        self.client.leave_google_meet.assert_called_once_with("abc-defg-hij")
        report=self.supervisor.build_founder_report_draft(
            meeting_title="Discovery",ended_at=self.now,ai_disclosure="AI disclosed.")
        self.assertIn("Hi",report.summary[0])
        self.assertEqual(report.decisions,())


    def test_export_founder_report_connects_live_evidence_to_exporter(self):
        self.supervisor.start(self.delegation,self.readiness)
        self.supervisor.poll_once()
        self.supervisor.stop()
        with tempfile.TemporaryDirectory() as directory:
            reports = Path(directory) / "reports"
            reports.mkdir(mode=0o700)
            reports.chmod(0o700)
            output = reports / "report.pdf"
            with patch("quantum_ai.meeting_supervisor.export_report", return_value="private-report.pdf") as exporter:
                result = self.supervisor.export_founder_report(
                    meeting_title="Discovery", ended_at=self.now,
                    ai_disclosure="AI disclosed.", output_path=str(output),
                    file_format="pdf",
                )
            self.assertEqual(result, "private-report.pdf")
            report = exporter.call_args.args[0]
            self.assertIn("Hi", report.summary[0])
            self.assertEqual(exporter.call_args.args[1:], (str(output), "pdf"))
            sources = list(reports.glob("*.json"))
            self.assertEqual(len(sources), 1)
            self.assertEqual(sources[0].stat().st_mode & 0o777, 0o600)

    def test_runtime_rejects_a_different_delegation_mode_before_join(self):
        from dataclasses import replace
        mismatched = replace(self.delegation, mode=MeetingMode.FULL_DELEGATION)
        with self.assertRaisesRegex(MeetingCaptureError, "exact delegation"):
            self.supervisor.start(mismatched, self.readiness)
        self.client.join_google_meet.assert_not_called()

    def test_mismatched_pipeline_meeting_blocks_before_join(self):
        other_pipeline = MeetingEvidencePipeline("different-meeting")
        other_pipeline.grant_consent()
        supervisor = MeetingCaptureSupervisor(
            client=self.client, runtime=self.runtime, pipeline=other_pipeline,
            meeting_url="https://meet.google.com/abc-defg-hij",
            meeting_started_at=self.now,
        )
        with self.assertRaisesRegex(MeetingCaptureError, "same meeting"):
            supervisor.start(self.delegation, self.readiness)
        self.client.join_google_meet.assert_not_called()

    def test_naive_or_invalid_timezone_meeting_start_blocks(self):
        from datetime import tzinfo
        class InvalidTimezone(tzinfo):
            def utcoffset(self, dt): return None
        for invalid in (datetime(2026,12,10,10), datetime(2026,12,10,10,tzinfo=InvalidTimezone())):
            supervisor = MeetingCaptureSupervisor(
                client=self.client, runtime=self.runtime, pipeline=self.pipeline,
                meeting_url="https://meet.google.com/abc-defg-hij",
                meeting_started_at=invalid,
            )
            with self.assertRaisesRegex(MeetingCaptureError, "timezone-aware"):
                supervisor.start(self.delegation, self.readiness)
        self.client.join_google_meet.assert_not_called()

    def test_requires_consent_before_join(self):
        runtime=MeetingRuntime(self.delegation)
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

    def test_unconfirmed_remote_leave_purges_evidence_and_blocks_report(self):
        self.supervisor.start(self.delegation,self.readiness)
        self.supervisor.poll_once()
        self.client.leave_google_meet.side_effect = RuntimeError("network")
        with self.assertRaisesRegex(MeetingCaptureError, "evidence was purged"):
            self.supervisor.stop()
        self.assertFalse(self.pipeline.consent_active)
        self.assertEqual(self.pipeline._evidence, [])
        with self.assertRaises(MeetingCaptureError):
            self.supervisor.build_founder_report_draft(
                meeting_title="Discovery", ended_at=self.now, ai_disclosure="AI disclosed."
            )

    def test_remote_leave_can_be_retried_after_first_failure(self):
        self.supervisor.start(self.delegation,self.readiness)
        self.supervisor.poll_once()
        self.client.leave_google_meet.side_effect = [RuntimeError("temporary"), {"left": True}]
        with self.assertRaises(MeetingCaptureError):
            self.supervisor.stop()
        self.supervisor.stop()
        self.assertEqual(self.client.leave_google_meet.call_count, 2)
        self.assertFalse(self.pipeline.consent_active)


if __name__=="__main__": unittest.main()
