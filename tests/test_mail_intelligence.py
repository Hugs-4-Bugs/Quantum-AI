import unittest
from unittest.mock import Mock
from quantum_ai.mail_intelligence import (
    MailAttachment, MailMessage, MailIntelligenceError,
    HostingerReadOnlyMailbox, build_meeting_brief, _message_from_bytes,
)


class MailIntelligenceTests(unittest.TestCase):
    def test_message_parser_extracts_text_and_attachment_metadata(self):
        raw = (b"From: recruiter@example.com\r\nSubject: Candidate CV\r\n"
               b"Date: Thu, 10 Dec 2026 10:00:00 +0000\r\n"
               b"MIME-Version: 1.0\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n"
               b"Please review the attached resume.")
        item = _message_from_bytes("42", raw)
        self.assertEqual(item.uid, "42")
        self.assertIn("attached resume", item.body_text)
        self.assertEqual(item.sender, "recruiter@example.com")

    def test_brief_flags_resume_candidates_without_model_calls(self):
        attachment = MailAttachment("Prabhat_Resume.pdf", "application/pdf", 1024, "", "optional_dependency_missing:pypdf")
        message = MailMessage("1", "sender@example.com", "Candidate profile", "", "Please review", (attachment,))
        brief = build_meeting_brief("contact@prabhat.online", [message])
        self.assertEqual(brief.attachment_count, 1)
        self.assertEqual(len(brief.resume_candidates), 1)

    def test_limits_reject_unbounded_queries(self):
        client = HostingerReadOnlyMailbox(connector=Mock())
        with self.assertRaises(ValueError):
            client.fetch_recent("contact@prabhat.online", "u", "p", since="10-Dec-2026", limit=1000)

    def test_credentials_required_before_connection(self):
        connector = Mock()
        client = HostingerReadOnlyMailbox(connector=connector)
        with self.assertRaises(MailIntelligenceError):
            client.fetch_recent("contact@prabhat.online", "", "", since="10-Dec-2026")
        connector.assert_not_called()


if __name__ == "__main__":
    unittest.main()
