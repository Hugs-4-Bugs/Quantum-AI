import unittest
from datetime import datetime, timezone

from quantum_ai.report import ActionItem, Evidence, MeetingReport, render_markdown


class ReportTests(unittest.TestCase):
    def test_markdown_keeps_platform_roster_separate_from_speaker_identity(self):
        now = datetime.now(timezone.utc)
        report = MeetingReport(
            meeting_title="Roster display",
            platform="google_meet",
            started_at=now,
            ended_at=now,
            ai_disclosure="Delivered",
            consent_status="Granted",
            participants=("Unverified speaker",),
            participant_context=(),
            platform_roster=({
                "participant_resource_name": "conferenceRecords/abc/participants/p1",
                "display_label": "Client",
                "identity_kind": "anonymous",
                "google_user_resource_id": None,
                "identity_verified": False,
            },),
        )
        output = render_markdown(report)
        self.assertIn("Google Meet participant roster (platform display labels; not speaker attribution)", output)
        self.assertIn("Client — kind: anonymous; signed-in Google user resource present: no", output)
        self.assertIn("Unverified speaker", output)
        self.assertNotIn("Client: transcript", output)

    def test_report_is_private_and_evidence_linked(self):
        now = datetime.now(timezone.utc)
        report = MeetingReport(
            meeting_title="Synthetic discovery call",
            platform="test",
            started_at=now,
            ended_at=now,
            ai_disclosure="Delivered",
            consent_status="Granted",
            summary=("Client described onboarding bottleneck",),
            decisions=(Evidence("transcript:segment-12", "Explore workflow integration", "medium"),),
            action_items=(ActionItem("Send draft scope", "Founder", "Pending approval"),),
        )
        output = render_markdown(report)
        self.assertIn("Founder-only", output)
        self.assertIn("transcript:segment-12", output)
        self.assertIn("Pending approval", output)
        self.assertIn("Unverified statements", output)


    def test_markdown_shows_classified_evidence_and_founder_review_status(self):
        from quantum_ai.report import EvidenceKind
        now = datetime.now(timezone.utc)
        report = MeetingReport(
            meeting_title="Evidence review", platform="test",
            started_at=now, ended_at=now, ai_disclosure="Delivered",
            consent_status="Granted",
            evidence_register=(Evidence(
                "transcript:1", "Client asked for a proposal.",
                "0.95", EvidenceKind.PARTICIPANT_ASSERTION, "Client", False,
            ),),
            review_status="PENDING_FOUNDER_REVIEW",
            review_history=("No correction yet",),
        )
        output = render_markdown(report)
        self.assertIn("[participant_assertion]", output)
        self.assertIn("Review status:** PENDING_FOUNDER_REVIEW", output)
        self.assertIn("Founder correction history", output)



if __name__ == "__main__":
    unittest.main()
