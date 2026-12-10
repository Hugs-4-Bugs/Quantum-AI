import unittest
from datetime import datetime, timezone

from quantum_ai.report import ActionItem, Evidence, MeetingReport, render_markdown


class ReportTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
