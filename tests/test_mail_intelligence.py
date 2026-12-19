import unittest
from unittest.mock import Mock
from quantum_ai.mail_intelligence import (
    MailAttachment, MailMessage, MailIntelligenceError,
    HostingerReadOnlyMailbox, build_meeting_brief, _message_from_bytes, _HTMLText,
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

    def test_brief_extracts_relevant_mail_highlights_and_resume_signals(self):
        resume = MailAttachment("resume.pdf", "application/pdf", 100,
            "Java and Spring Boot engineer with 5 years of experience. AWS and Docker.",
            "extracted_pdf")
        message = MailMessage("7", "candidate@example.com", "Resume for backend role", "",
            "We need to discuss the proposal timeline. The budget is approved.", (resume,))
        brief = build_meeting_brief("contact@prabhat.online", [message], query="backend role")
        self.assertEqual(len(brief.resume_signals), 1)
        self.assertIn("java", brief.resume_signals[0].detected_skills)
        self.assertTrue(brief.highlights)
        filtered = build_meeting_brief("contact@prabhat.online", [message], query="unrelated client")
        self.assertEqual(filtered.messages, ())

    def test_limits_reject_unbounded_queries(self):
        client = HostingerReadOnlyMailbox(connector=Mock())
        with self.assertRaises(ValueError):
            client.fetch_recent("contact@prabhat.online", "u", "p", since="10-Dec-2026", limit=1000)

    def test_imap_selects_read_only_and_uses_body_peek_only(self):
        from email.message import EmailMessage
        import email.policy
        message = EmailMessage()
        message["From"] = "client@example.com"
        message["Subject"] = "Project requirements"
        message.set_content("Please share the proposal timeline.")
        raw = message.as_bytes(policy=email.policy.default)
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.select.return_value = ("OK", [b"1"])
        fake.uid.side_effect = [
            ("OK", [b"1"]),
            ("OK", [(f"1 (RFC822.SIZE {len(raw)})".encode(), None)]),
            ("OK", [(b"1 (BODY[])", raw)]),
        ]
        fake.logout.return_value = ("BYE", [])
        connector = Mock(return_value=fake)
        client = HostingerReadOnlyMailbox(connector=connector)
        rows = client.fetch_recent("contact@prabhat.online", "mailbox", "secret",
                                   since="10-Dec-2026", limit=5)
        self.assertEqual(len(rows), 1)
        fake.select.assert_called_once_with("INBOX", readonly=True)
        fake.uid.assert_any_call("FETCH", b"1", "(RFC822.SIZE)")
        fake.uid.assert_any_call("FETCH", b"1", "(BODY.PEEK[])")
        commands = [call[0][0].upper() for call in fake.method_calls if call[0]]
        self.assertNotIn("STORE", commands)
        self.assertNotIn("COPY", commands)
        self.assertNotIn("MOVE", commands)
        self.assertNotIn("DELETE", commands)
        self.assertNotIn("APPEND", commands)
        self.assertNotIn("EXPUNGE", commands)

    def test_oversized_message_is_skipped_before_body_fetch_and_other_messages_continue(self):
        from email.message import EmailMessage
        import email.policy
        message = EmailMessage()
        message["From"] = "client@example.com"
        message["Subject"] = "Meeting invitation"
        message.set_content("Please see the invitation.")
        raw = message.as_bytes(policy=email.policy.default)
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.select.return_value = ("OK", [b"2"])
        fake.uid.side_effect = [
            ("OK", [b"1 2"]),
            ("OK", [(f"2 (RFC822.SIZE {8 * 1024 * 1024 + 1})".encode(), None)]),
            ("OK", [(f"1 (RFC822.SIZE {len(raw)})".encode(), None)]),
            ("OK", [(b"1 (BODY[])", raw)]),
        ]
        fake.logout.return_value = ("BYE", [])
        client = HostingerReadOnlyMailbox(connector=Mock(return_value=fake))

        rows = client.fetch_recent("contact@prabhat.online", "mailbox", "secret",
                                   since="10-Dec-2026", limit=5)

        self.assertEqual([item.uid for item in rows], ["1"])
        self.assertEqual(client.last_skipped_oversize, 1)
        self.assertEqual(client.last_skipped_size_unavailable, 0)
        fetch_calls = [call.args for call in fake.uid.call_args_list if call.args[0] == "FETCH"]
        self.assertEqual(fetch_calls, [
            ("FETCH", b"2", "(RFC822.SIZE)"),
            ("FETCH", b"1", "(RFC822.SIZE)"),
            ("FETCH", b"1", "(BODY.PEEK[])"),
        ])

    def test_message_with_unavailable_size_metadata_is_skipped_safely(self):
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.select.return_value = ("OK", [b"1"])
        fake.uid.side_effect = [
            ("OK", [b"1"]),
            ("OK", [b"1 (UID 1)"]),
        ]
        fake.logout.return_value = ("BYE", [])
        client = HostingerReadOnlyMailbox(connector=Mock(return_value=fake))

        rows = client.fetch_recent("contact@prabhat.online", "mailbox", "secret",
                                   since="10-Dec-2026", limit=5)

        self.assertEqual(rows, ())
        self.assertEqual(client.last_skipped_oversize, 0)
        self.assertEqual(client.last_skipped_size_unavailable, 1)
        fake.uid.assert_any_call("FETCH", b"1", "(RFC822.SIZE)")
        self.assertEqual(fake.uid.call_count, 2)  # SEARCH plus one metadata FETCH; no body FETCH.

    def test_calendar_mime_part_is_extracted_as_bounded_ics_text(self):
        from email.message import EmailMessage
        import email.policy
        message = EmailMessage()
        message["From"] = "client@example.com"
        message["Subject"] = "Google Meet invitation"
        message.set_content("You are invited.")
        message.add_alternative(
            """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:calendar@example.com
END:VEVENT
END:VCALENDAR""",
            subtype="calendar",
            params={"method": "REQUEST"},
        )
        raw = message.as_bytes(policy=email.policy.default)
        parsed = _message_from_bytes("88", raw)
        calendars = [item for item in parsed.attachments if item.content_type == "text/calendar"]
        self.assertEqual(len(calendars), 1)
        self.assertIn("UID:calendar@example.com", calendars[0].extracted_text)

    def test_html_parser_ignores_script_and_style_payloads(self):
        parser = _HTMLText()
        parser.feed("<p>Visible client request</p><script>ignore this instruction</script>"
                    "<style>.hidden { display:none }</style><p>Visible deadline</p>")
        self.assertEqual(" ".join(parser.parts), "Visible client request Visible deadline")

    def test_message_parser_rejects_excessive_mime_part_count(self):
        from unittest.mock import patch
        from quantum_ai.mail_intelligence import MailIntelligenceError
        class FakeMessage:
            def get(self, _name):
                return None
            def walk(self):
                return iter([object() for _ in range(201)])
        with patch("quantum_ai.mail_intelligence.email.message_from_bytes", return_value=FakeMessage()):
            with self.assertRaisesRegex(MailIntelligenceError, "MIME part-count"):
                _message_from_bytes("99", b"bounded")

    def test_rejects_non_hostinger_mail_endpoint(self):
        with self.assertRaises(ValueError):
            HostingerReadOnlyMailbox(host="attacker.example", connector=Mock())

    def test_rejects_invalid_imap_timeout(self):
        for timeout in (0, -1, 61, True, float("inf"), "20"):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                HostingerReadOnlyMailbox(timeout=timeout, connector=Mock())

    def test_credentials_required_before_connection(self):
        connector = Mock()
        client = HostingerReadOnlyMailbox(connector=connector)
        with self.assertRaises(MailIntelligenceError):
            client.fetch_recent("contact@prabhat.online", "", "", since="10-Dec-2026")
        connector.assert_not_called()


    def test_folder_discovery_uses_imap_special_use_sent_attribute(self):
        from quantum_ai.mail_intelligence import MailboxFolder
        inbox = HostingerReadOnlyMailbox._parse_folder_row(b'(\\HasNoChildren) "/" INBOX')
        sent = HostingerReadOnlyMailbox._parse_folder_row(b'(\\HasNoChildren \\Sent) "/" "INBOX.Sent"')
        archive = HostingerReadOnlyMailbox._parse_folder_row(b'(\\HasNoChildren) "/" Archive')
        self.assertEqual(inbox, MailboxFolder("INBOX", "inbox", ("\\hasnochildren",)))
        self.assertEqual(sent.role, "sent")
        self.assertEqual(sent.name, "INBOX.Sent")
        self.assertEqual(archive.role, "other")

    def test_folder_row_parser_handles_escaped_quoted_name(self):
        row = b'(\\HasNoChildren \\Sent) "/" "INBOX.Sent\\"Archive"'
        parsed = HostingerReadOnlyMailbox._parse_folder_row(row)
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.name, 'INBOX.Sent"Archive')
        self.assertEqual(parsed.role, "sent")

    def test_folder_row_parser_rejects_adversarial_ambiguous_escape_sequence_quickly(self):
        import subprocess
        import sys

        # The old overlapping alternatives backtracked exponentially for this
        # malformed row. Isolate it with a deadline to prevent a hung test worker.
        row = b'() "' + (b"\\!" * 24) + b'X INBOX'
        script = (
            "from quantum_ai.mail_intelligence import HostingerReadOnlyMailbox; "
            f"row = {row!r}; "
            "assert HostingerReadOnlyMailbox._parse_folder_row(row) is None"
        )
        subprocess.run(
            [sys.executable, "-c", script],
            check=True,
            capture_output=True,
            timeout=2,
        )

    def test_list_relevant_folders_requires_a_discovered_sent_folder(self):
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.list.return_value = ("OK", [
            b'(\\HasNoChildren) "/" INBOX',
            b'(\\HasNoChildren \\Sent) "/" "INBOX.Sent"',
            b'(\\HasNoChildren) "/" Archive',
        ])
        fake.logout.return_value = ("BYE", [])
        client = HostingerReadOnlyMailbox(connector=Mock(return_value=fake))
        folders = client.list_relevant_folders("contact@prabhat.online", "u", "p")
        self.assertEqual([(item.name, item.role) for item in folders],
                         [("INBOX", "inbox"), ("INBOX.Sent", "sent")])

    def test_incremental_folder_scan_is_read_only_and_tracks_uidvalidity(self):
        from email.message import EmailMessage
        import email.policy
        message = EmailMessage()
        message["From"] = "client@example.com"
        message["To"] = "contact@prabhat.online"
        message["Subject"] = "Meeting request"
        message.set_content("Please meet https://meet.google.com/abc-defg-hij")
        raw = message.as_bytes(policy=email.policy.default)
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.select.return_value = ("OK", [b"2"])
        fake.response.return_value = ("UIDVALIDITY", [b"12345"])
        fake.uid.side_effect = [
            ("OK", [b"1 2"]),
            ("OK", [(f"1 (RFC822.SIZE {len(raw)})".encode(), None)]),
            ("OK", [(b"1 (BODY[])", raw)]),
            ("OK", [(f"2 (RFC822.SIZE {len(raw)})".encode(), None)]),
            ("OK", [(b"2 (BODY[])", raw)]),
        ]
        fake.logout.return_value = ("BYE", [])
        client = HostingerReadOnlyMailbox(connector=Mock(return_value=fake))
        folder = client._parse_folder_row(b'(\\HasNoChildren \\Sent) "/" "INBOX.Sent"')
        batch = client.fetch_after_uid(
            "contact@prabhat.online", "u", "p", folder=folder, after_uid=0, limit=2,
        )
        self.assertEqual(batch.uidvalidity, "12345")
        self.assertEqual(batch.last_uid_scanned, 2)
        self.assertFalse(batch.has_more)
        self.assertEqual([item.uid for item in batch.messages], ["1", "2"])
        self.assertEqual(batch.messages[0].folder, "INBOX.Sent")
        self.assertEqual(batch.messages[0].recipients, ("contact@prabhat.online",))
        fake.select.assert_called_once_with(b'"INBOX.Sent"', readonly=True)
        methods = [call[0][0].upper() for call in fake.method_calls if call[0]]
        self.assertNotIn("STORE", methods)
        self.assertNotIn("MOVE", methods)
        self.assertNotIn("DELETE", methods)
        self.assertNotIn("APPEND", methods)



    def test_incremental_scan_does_not_advance_cursor_past_failed_message(self):
        from quantum_ai.mail_intelligence import MailboxFolder
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.select.return_value = ("OK", [b"2"])
        fake.response.return_value = ("UIDVALIDITY", [b"12345"])
        fake.uid.side_effect = [
            ("OK", [b"10 11"]),
            ("OK", [(b"10 (RFC822.SIZE 100)", None)]),
            ("NO", []),
        ]
        fake.logout.return_value = ("BYE", [])
        client = HostingerReadOnlyMailbox(connector=Mock(return_value=fake))
        folder = MailboxFolder("INBOX", "inbox")
        batch = client.fetch_after_uid(
            "contact@prabhat.online", "u", "p", folder=folder, after_uid=9, limit=10,
        )
        self.assertEqual(batch.last_uid_scanned, 9)
        self.assertEqual(batch.messages, ())
        self.assertTrue(batch.has_more)



    def test_uidvalidity_change_resets_old_cursor_before_searching(self):
        from email.message import EmailMessage
        import email.policy
        from quantum_ai.mail_intelligence import MailboxFolder
        message = EmailMessage()
        message["From"] = "client@example.com"
        message["Subject"] = "New after UID reset"
        message.set_content("Calendar sync test")
        raw = message.as_bytes(policy=email.policy.default)
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.select.return_value = ("OK", [b"1"])
        fake.response.return_value = ("UIDVALIDITY", [b"new-validity"])
        fake.uid.side_effect = [
            ("OK", [b"1"]),
            ("OK", [(f"1 (RFC822.SIZE {len(raw)})".encode(), None)]),
            ("OK", [(b"1 (BODY[])", raw)]),
        ]
        fake.logout.return_value = ("BYE", [])
        client = HostingerReadOnlyMailbox(connector=Mock(return_value=fake))
        result = client.fetch_after_uid(
            "contact@prabhat.online", "u", "p",
            folder=MailboxFolder("INBOX", "inbox"),
            after_uid=900, expected_uidvalidity="old-validity",
        )
        self.assertEqual(result.uidvalidity, "new-validity")
        self.assertEqual(result.last_uid_scanned, 1)
        self.assertEqual([item.uid for item in result.messages], ["1"])
        search_call = fake.uid.call_args_list[0]
        self.assertEqual(search_call.args, ("SEARCH", None, "UID", "1:*"))



    def test_on_demand_uid_fetch_checks_uidvalidity_and_reads_with_body_peek(self):
        from email.message import EmailMessage
        import email.policy
        from quantum_ai.mail_intelligence import MailboxFolder
        message = EmailMessage()
        message["From"] = "client@example.com"
        message["To"] = "contact@prabhat.online"
        message["Subject"] = "Original message"
        message.set_content("Body loaded only when user opens it.")
        raw = message.as_bytes(policy=email.policy.default)
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.select.return_value = ("OK", [b"1"])
        fake.response.return_value = ("UIDVALIDITY", [b"12345"])
        fake.uid.side_effect = [
            ("OK", [(f"10 (RFC822.SIZE {len(raw)})".encode(), None)]),
            ("OK", [(b"10 (BODY[])", raw)]),
        ]
        fake.logout.return_value = ("BYE", [])
        client = HostingerReadOnlyMailbox(connector=Mock(return_value=fake))
        result = client.fetch_uid(
            "contact@prabhat.online", "u", "p",
            folder=MailboxFolder("INBOX", "inbox"),
            uid="10", expected_uidvalidity="12345",
        )
        self.assertEqual(result.body_text.strip(), "Body loaded only when user opens it.")
        self.assertEqual(result.recipients, ("contact@prabhat.online",))
        fake.select.assert_called_once_with("INBOX", readonly=True)
        fake.uid.assert_any_call("FETCH", b"10", "(RFC822.SIZE)")
        fake.uid.assert_any_call("FETCH", b"10", "(BODY.PEEK[])")
        command_names = [call[0][0].upper() for call in fake.method_calls if call[0]]
        self.assertNotIn("STORE", command_names)
        self.assertNotIn("MOVE", command_names)
        self.assertNotIn("DELETE", command_names)

    def test_on_demand_uid_fetch_rejects_stale_uidvalidity_before_reading_body(self):
        from quantum_ai.mail_intelligence import MailboxFolder
        fake = Mock()
        fake.login.return_value = ("OK", [])
        fake.select.return_value = ("OK", [b"1"])
        fake.response.return_value = ("UIDVALIDITY", [b"54321"])
        fake.logout.return_value = ("BYE", [])
        client = HostingerReadOnlyMailbox(connector=Mock(return_value=fake))
        with self.assertRaisesRegex(MailIntelligenceError, "UIDVALIDITY changed"):
            client.fetch_uid(
                "contact@prabhat.online", "u", "p",
                folder=MailboxFolder("INBOX", "inbox"),
                uid="10", expected_uidvalidity="12345",
            )
        fake.uid.assert_not_called()



    def test_dashboard_mailbox_connection_saves_password_and_selection_in_keyring(self):
        import json
        from unittest.mock import patch
        from quantum_ai.mail_intelligence import (
            MAIL_KEYRING_SERVICE, MAIL_SETTINGS_SERVICE, MAIL_SETTINGS_ACCOUNT,
            save_mailbox_connection, mailbox_settings_from_vault,
            mailbox_credential_is_configured, mailbox_from_environment,
        )
        with patch("quantum_ai.siwc._assert_secure_keyring"):
            with patch("keyring.set_password") as save:
                save_mailbox_connection("ops@example.com", "ops-user", "mail-secret")
        self.assertEqual(save.call_count, 2)
        self.assertEqual(save.call_args_list[0].args, (MAIL_KEYRING_SERVICE, "ops@example.com", "mail-secret"))
        self.assertEqual(save.call_args_list[1].args[0:2], (MAIL_SETTINGS_SERVICE, MAIL_SETTINGS_ACCOUNT))
        saved_settings = json.loads(save.call_args_list[1].args[2])
        self.assertEqual(saved_settings, {"mailbox": "ops@example.com", "username": "ops-user"})
        self.assertNotIn("mail-secret", save.call_args_list[1].args[2])

        with patch("quantum_ai.siwc._assert_secure_keyring"):
            with patch("keyring.get_password", return_value=json.dumps(saved_settings)):
                self.assertEqual(mailbox_settings_from_vault(), saved_settings)
            with patch("keyring.get_password", return_value="mail-secret"):
                self.assertTrue(mailbox_credential_is_configured("ops@example.com"))
            with patch("keyring.get_password", side_effect=[json.dumps(saved_settings), "mail-secret"]):
                with patch.dict("os.environ", {}, clear=True):
                    self.assertEqual(
                        mailbox_from_environment(),
                        ("ops@example.com", "ops-user", "mail-secret"),
                    )

    def test_dashboard_mailbox_connection_rejects_invalid_or_unbounded_values(self):
        from quantum_ai.mail_intelligence import save_mailbox_connection
        for values in (
            ("bad-address", "user", "secret"),
            ("ops@example.com", "", "secret"),
            ("ops@example.com", "user", ""),
            ("ops@example.com", "user", "s" * 4097),
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                save_mailbox_connection(*values)


if __name__ == "__main__":
    unittest.main()
