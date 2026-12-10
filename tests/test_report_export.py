import tempfile
import unittest
from pathlib import Path

from quantum_ai.report_export import ReportExportError, export_report, report_from_dict


SAMPLE = {
    "meeting_title": "Client discovery",
    "platform": "google_meet",
    "started_at": "2026-12-10T10:00:00+05:30",
    "ended_at": "2026-12-10T10:30:00+05:30",
    "ai_disclosure": "Quantum-AI disclosed its identity.",
    "consent_status": "Granted by all required participants.",
    "participants": ["Client representative", "Quantum-AI"],
    "summary": ["Client needs a workflow assessment."],
    "decisions": [{"source_ref": "transcript:00:12", "statement": "Schedule a technical review.", "confidence": "medium"}],
    "action_items": [{"description": "Share requirements", "owner": "Client", "due_date": "2026-12-12", "status": "Open"}],
    "risks": ["Budget not confirmed."],
    "open_questions": ["Who approves procurement?"],
    "transcript_limitations": ["One speaker label was uncertain."],
}


class ReportExportTests(unittest.TestCase):
    def test_report_payload_is_validated(self):
        report = report_from_dict(SAMPLE)
        self.assertEqual(report.meeting_title, "Client discovery")
        self.assertEqual(len(report.decisions), 1)
        self.assertEqual(len(report.action_items), 1)

    def test_rejects_unknown_fields(self):
        with self.assertRaises(ReportExportError):
            report_from_dict({**SAMPLE, "send_email": True})

    def test_rejects_naive_timestamps(self):
        invalid = {**SAMPLE, "started_at": "2026-12-10T10:00:00"}
        with self.assertRaises(ReportExportError):
            report_from_dict(invalid)

    def test_rejects_end_before_start(self):
        invalid = {**SAMPLE, "ended_at": "2026-12-10T09:00:00+05:30"}
        with self.assertRaises(ReportExportError):
            report_from_dict(invalid)

    def test_exports_docx_without_overwriting(self):
        report = report_from_dict(SAMPLE)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "meeting.docx"
            export_report(report, output, "docx")
            self.assertTrue(output.is_file())
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ReportExportError):
                export_report(report, output, "docx")

    def test_exports_pdf_without_overwriting(self):
        report = report_from_dict(SAMPLE)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "meeting.pdf"
            export_report(report, output, "pdf")
            self.assertTrue(output.is_file())
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ReportExportError):
                export_report(report, output, "pdf")


if __name__ == "__main__":
    unittest.main()
