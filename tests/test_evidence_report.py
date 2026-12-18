import unittest
from datetime import datetime, timezone, timedelta

from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
from quantum_ai.evidence_report import EvidenceReportError, build_report_draft


class EvidenceReportTests(unittest.TestCase):
    def setUp(self):
        self.start = datetime(2026, 12, 10, 10, tzinfo=timezone.utc)
        self.end = self.start + timedelta(minutes=30)
        self.pipeline = MeetingEvidencePipeline("meeting-1")
        self.pipeline.grant_consent()
        from quantum_ai.speaker_attribution import AttributionBasis, SpeakerAttributionRegistry
        registry = SpeakerAttributionRegistry()
        self.pipeline.map_verified_speaker(registry.confirm(
            speaker_id="spk-1", participant_resource_id="participants/founder",
            display_label="Founder", basis=AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
            confirmed_by="founder-test",
        ))
        self.pipeline.ingest(
            segment_id="seg-1", speaker_id="spk-1", text="We should review the proposal.",
            started_at=self.start, ended_at=self.start + timedelta(seconds=4),
            final=True, confidence=0.98,
        )

    def test_builds_evidence_linked_draft_without_inventing_decisions(self):
        report = build_report_draft(
            self.pipeline, meeting_title="Discovery", platform="google_meet",
            started_at=self.start, ended_at=self.end,
            ai_disclosure="I am Quantum-AI, an AI representative.",
        )
        self.assertEqual(report.participants, ("Founder",))
        self.assertEqual(len(report.participant_context), 1)
        self.assertEqual(report.participant_context[0]["participant_resource_id"], "participants/founder")
        self.assertIn("evidence: transcript:", report.summary[0])
        self.assertEqual(report.decisions, ())
        self.assertEqual(report.action_items, ())
        self.assertTrue(any("not been inferred" in item for item in report.transcript_limitations))

    def test_preserves_platform_roster_separately_from_speaker_identity(self):
        roster = ({
            "participant_resource_name": "conferenceRecords/abc/participants/p1",
            "display_label": "Client",
            "identity_kind": "signed_in_user",
            "google_user_resource_id": "users/client",
            "identity_verified": True,
        },)
        report = build_report_draft(
            self.pipeline, meeting_title="Discovery", platform="google_meet",
            started_at=self.start, ended_at=self.end, ai_disclosure="AI disclosed.",
            platform_roster=roster,
        )
        self.assertEqual(report.platform_roster, roster)
        self.assertEqual(report.participant_context[0]["display_label"], "Founder")
        self.assertNotEqual(report.platform_roster[0]["display_label"], report.participant_context[0]["display_label"])

    def test_refuses_after_consent_withdrawal(self):
        self.pipeline.withdraw_consent()
        with self.assertRaises(EvidenceReportError):
            build_report_draft(
                self.pipeline, meeting_title="Discovery", platform="google_meet",
                started_at=self.start, ended_at=self.end, ai_disclosure="AI disclosed.",
            )

    def test_rejects_timezone_without_valid_utc_offset(self):
        from datetime import tzinfo
        class InvalidTimezone(tzinfo):
            def utcoffset(self, dt): return None
        invalid = datetime(2026, 12, 10, 10, tzinfo=InvalidTimezone())
        with self.assertRaises(EvidenceReportError):
            build_report_draft(
                self.pipeline, meeting_title="Discovery", platform="google_meet",
                started_at=invalid, ended_at=self.end, ai_disclosure="AI disclosed.",
            )

    def test_rejects_naive_timestamps(self):
        with self.assertRaises(EvidenceReportError):
            build_report_draft(
                self.pipeline, meeting_title="Discovery", platform="google_meet",
                started_at=datetime(2026, 12, 10), ended_at=self.end,
                ai_disclosure="AI disclosed.",
            )


    def test_report_classifies_transcript_as_participant_assertion_with_evidence_ref(self):
        report = build_report_draft(
            self.pipeline, meeting_title="Discovery", platform="google_meet",
            started_at=self.start, ended_at=self.end,
            ai_disclosure="AI disclosed.",
        )
        self.assertEqual(len(report.evidence_register), 1)
        evidence = report.evidence_register[0]
        self.assertEqual(evidence.kind.value, "participant_assertion")
        self.assertEqual(evidence.source_ref, self.pipeline.evidence_index()[0].evidence_ref)
        self.assertFalse(evidence.verified_by_founder)
        self.assertEqual(report.review_status, "PENDING_FOUNDER_REVIEW")
        self.assertIn("not independently verified", " ".join(report.transcript_limitations))



if __name__ == "__main__":
    unittest.main()
