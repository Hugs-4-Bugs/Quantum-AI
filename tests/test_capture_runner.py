import unittest
from datetime import datetime, timezone
from quantum_ai.capture_runner import CaptureCommandError, parse_aware_datetime, run_capture_command

class CaptureRunnerTests(unittest.TestCase):
    def test_parse_timezone_aware_datetime(self):
        value = parse_aware_datetime("2026-12-10T10:00:00+05:30")
        self.assertEqual(value.utcoffset().total_seconds(), 19800)

    def test_parse_rejects_naive_datetime(self):
        with self.assertRaises(CaptureCommandError):
            parse_aware_datetime("2026-12-10T10:00:00")

    def test_parse_rejects_invalid_datetime(self):
        with self.assertRaises(CaptureCommandError):
            parse_aware_datetime("not-a-date")

    def test_capture_refuses_without_operator_consent_confirmation(self):
        with self.assertRaisesRegex(CaptureCommandError, "cancelled"):
            run_capture_command(
                meeting_url="https://meet.google.com/abc-defg-hij",
                meeting_title="Test meeting",
                meeting_started_at="2026-12-10T10:00:00+00:00",
                duration_minutes=10,
                poll_interval_seconds=3,
                output_path="unused.pdf",
                file_format="pdf",
                confirm=lambda _prompt: "NO",
                write=lambda _message: None,
                clock=lambda: datetime(2026, 12, 10, 10, 0, tzinfo=timezone.utc),
            )

if __name__ == "__main__":
    unittest.main()
