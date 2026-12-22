import tempfile
import unittest
from pathlib import Path

from quantum_ai.mail_intelligence import MailMessage, MailboxFolder, FolderScanBatch
from quantum_ai.mailbox_monitor import HostingerMailboxMonitor


class FakeMailbox:
    def __init__(self):
        self.batches = {}
    def list_relevant_folders(self, mailbox, username, password):
        return (MailboxFolder("INBOX", "inbox"), MailboxFolder("INBOX.Sent", "sent"))
    def fetch_after_uid(self, mailbox, username, password, *, folder, after_uid, limit,
                        expected_uidvalidity=None):
        if folder.name == "INBOX" and expected_uidvalidity == "old-validity":
            return FolderScanBatch("INBOX", "inbox", "new-validity", (), 0, False)
        key = (folder.name, after_uid)
        return self.batches.get(key, FolderScanBatch(
            folder.name, folder.role, "uidvalidity-1", (), after_uid, False,
        ))


class FakeRegistry:
    def __init__(self): self.items = []
    def upsert(self, invitation): self.items.append(invitation)


class MailboxMonitorTests(unittest.TestCase):
    def test_scans_inbox_and_sent_and_persists_per_folder_uid_cursors(self):
        mailbox = FakeMailbox()
        registry = FakeRegistry()
        inbox_message = MailMessage(
            "10", "client@example.com", "Meet invite", "", 
            "Join https://meet.google.com/abc-defg-hij\nMeeting start: 2026-12-14T10:00:00+05:30",
            (), "INBOX", ("contact@prabhat.online",),
        )
        sent_message = MailMessage(
            "20", "contact@prabhat.online", "Meeting proposal", "",
            "Join https://meet.google.com/xyz-abcd-efg\nMeeting start: 2026-12-15T10:00:00+05:30",
            (), "INBOX.Sent", ("client@example.com",),
        )
        mailbox.batches[("INBOX", 0)] = FolderScanBatch(
            "INBOX", "inbox", "uidvalidity-1", (inbox_message,), 10, False,
        )
        mailbox.batches[("INBOX.Sent", 0)] = FolderScanBatch(
            "INBOX.Sent", "sent", "uidvalidity-1", (sent_message,), 20, False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=mailbox, meeting_registry=registry,
                database_path=Path(tmp) / "monitor.sqlite3",
                clock=lambda: __import__("datetime").datetime(2026,12,13,tzinfo=__import__("datetime").timezone.utc),
            )
            result = monitor.scan_once(
                mailbox="contact@prabhat.online", username="user", password="password",
            )
            self.assertEqual(result.folders_scanned, 2)
            self.assertEqual(result.messages_scanned, 2)
            self.assertEqual(result.meeting_candidates, 2)
            snapshot = monitor.dashboard_snapshot()
            self.assertEqual({item["folder"] for item in snapshot["messages"]}, {"INBOX", "INBOX.Sent"})
            self.assertEqual({item["role"] for item in snapshot["messages"]}, {"inbox", "sent"})
            self.assertEqual({item["last_uid"] for item in snapshot["folders"]}, {10, 20})
            self.assertEqual(len(registry.items), 2)
            inbox_page = monitor.list_messages(folder_role="inbox", page=1, per_page=1)
            sent_search = monitor.list_messages(folder_role="sent", query="proposal", page=1)
            self.assertEqual(inbox_page["total"], 1)
            self.assertEqual(inbox_page["messages"][0]["uid"], "10")
            self.assertEqual(sent_search["total"], 1)
            self.assertEqual(sent_search["messages"][0]["uid"], "20")
            self.assertEqual(snapshot["total_counts"]["messages"], 2)

    def test_scan_until_caught_up_resumes_saved_cursors_across_passes(self):
        mailbox = FakeMailbox()
        first = MailMessage("10", "client@example.com", "First", "", "Hello", (), "INBOX")
        second = MailMessage("20", "client@example.com", "Second", "", "Hello", (), "INBOX")
        mailbox.batches[("INBOX", 0)] = FolderScanBatch(
            "INBOX", "inbox", "uidvalidity-1", (first,), 10, True,
        )
        mailbox.batches[("INBOX", 10)] = FolderScanBatch(
            "INBOX", "inbox", "uidvalidity-1", (second,), 20, False,
        )
        mailbox.batches[("INBOX.Sent", 0)] = FolderScanBatch(
            "INBOX.Sent", "sent", "uidvalidity-1", (), 0, False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=mailbox, meeting_registry=FakeRegistry(),
                database_path=Path(tmp) / "monitor.sqlite3", max_batches_per_folder=1,
            )
            result = monitor.scan_until_caught_up(
                mailbox="contact@prabhat.online", username="user", password="password",
                max_scans=3,
            )
            self.assertEqual(result.scans, 2)
            self.assertEqual(result.messages_scanned, 2)
            self.assertFalse(result.backlog)
            snapshot = monitor.dashboard_snapshot()
            self.assertEqual(snapshot["total_counts"]["messages"], 2)
            self.assertFalse(snapshot["state"]["backlog"])
            self.assertEqual(snapshot["state"]["messages_scanned"], 2)

    def test_scan_until_caught_up_stops_on_unchanged_cursors(self):
        mailbox = FakeMailbox()
        mailbox.batches[("INBOX", 0)] = FolderScanBatch(
            "INBOX", "inbox", "uidvalidity-1", (), 0, True,
        )
        mailbox.batches[("INBOX.Sent", 0)] = FolderScanBatch(
            "INBOX.Sent", "sent", "uidvalidity-1", (), 0, False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=mailbox, meeting_registry=FakeRegistry(),
                database_path=Path(tmp) / "monitor.sqlite3", max_batches_per_folder=1,
            )
            result = monitor.scan_until_caught_up(
                mailbox="contact@prabhat.online", username="user", password="password",
                max_scans=20,
            )
            self.assertEqual(result.scans, 2)
            self.assertTrue(result.backlog)

    def test_scan_until_caught_up_validates_scan_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=FakeMailbox(), meeting_registry=FakeRegistry(),
                database_path=Path(tmp) / "monitor.sqlite3",
            )
            for invalid in (0, 26, True, 1.5):
                with self.subTest(invalid=invalid):
                    with self.assertRaises(ValueError):
                        monitor.scan_until_caught_up(
                            mailbox="contact@prabhat.online", username="u", password="p",
                            max_scans=invalid,
                        )

    def test_uidvalidity_change_restarts_folder_scan_without_deleting_history(self):
        mailbox = FakeMailbox()
        registry = FakeRegistry()
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=mailbox, meeting_registry=registry,
                database_path=Path(tmp) / "monitor.sqlite3",
            )
            with monitor._connect() as db:
                db.execute(
                    "INSERT INTO mailbox_cursors VALUES (?,?,?,?,?)",
                    ("contact@prabhat.online", "INBOX", "old-validity", 900, "2026-12-12T00:00:00+00:00"),
                )
            mailbox.batches[("INBOX", 0)] = FolderScanBatch(
                "INBOX", "inbox", "new-validity", (), 0, False,
            )
            mailbox.batches[("INBOX.Sent", 0)] = FolderScanBatch(
                "INBOX.Sent", "sent", "uidvalidity-1", (), 0, False,
            )
            monitor.scan_once(mailbox="contact@prabhat.online", username="u", password="p")
            with monitor._connect() as db:
                cursor = db.execute(
                    "SELECT uidvalidity,last_uid FROM mailbox_cursors WHERE mailbox=? AND folder='INBOX'",
                    ("contact@prabhat.online",),
                ).fetchone()
            self.assertEqual(tuple(cursor), ("new-validity", 0))


    def test_failed_uid_fetch_is_reported_as_backlog_and_cursor_is_not_advanced(self):
        mailbox = FakeMailbox()
        mailbox.batches[("INBOX", 0)] = FolderScanBatch(
            "INBOX", "inbox", "uidvalidity-1", (), 0, True,
        )
        mailbox.batches[("INBOX.Sent", 0)] = FolderScanBatch(
            "INBOX.Sent", "sent", "uidvalidity-1", (), 0, False,
        )
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=mailbox, meeting_registry=FakeRegistry(),
                database_path=Path(tmp) / "monitor.sqlite3",
            )
            result = monitor.scan_once(mailbox="contact@prabhat.online", username="u", password="p")
            self.assertTrue(result.backlog)
            with monitor._connect() as db:
                cursor = db.execute(
                    "SELECT last_uid FROM mailbox_cursors WHERE mailbox=? AND folder='INBOX'",
                    ("contact@prabhat.online",),
                ).fetchone()
            self.assertEqual(cursor[0], 0)



    def test_mailbox_failure_is_visible_without_persisting_exception_text(self):
        class BrokenMailbox(FakeMailbox):
            def list_relevant_folders(self, mailbox, username, password):
                raise RuntimeError("sensitive-server-detail")
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=BrokenMailbox(), meeting_registry=FakeRegistry(),
                database_path=Path(tmp) / "monitor.sqlite3",
            )
            with self.assertRaisesRegex(RuntimeError, "sensitive-server-detail"):
                monitor.scan_once(mailbox="contact@prabhat.online", username="u", password="p")
            snapshot = monitor.dashboard_snapshot()
            self.assertEqual(snapshot["state"]["status"], "failed")
            self.assertEqual(snapshot["state"]["error_code"], "RuntimeError")
            self.assertNotIn("sensitive-server-detail", str(snapshot))



    def test_on_demand_fetch_uses_indexed_uidvalidity_and_does_not_write_message_body(self):
        from unittest.mock import Mock, patch
        from quantum_ai.mail_intelligence import MailAttachment, MailMessage
        fake_mailbox = Mock()
        fake_mailbox.fetch_uid.return_value = MailMessage(
            "10", "client@example.com", "Selected message", "2026-12-13T10:00:00+00:00",
            "Private message body", (
                MailAttachment("agenda.txt", "text/plain", 12, "Meeting agenda", "extracted_text"),
            ),
            "INBOX", ("contact@prabhat.online",),
        )
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=fake_mailbox, meeting_registry=FakeRegistry(),
                database_path=Path(tmp) / "monitor.sqlite3",
            )
            with monitor._connect() as db:
                db.execute("""INSERT INTO mailbox_messages
                    (mailbox,folder,uidvalidity,uid,role,sender,recipients_json,subject,
                     message_date,attachments_json,meeting_candidate,scanned_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    ("contact@prabhat.online","INBOX","12345","10","inbox",
                     "client@example.com",'["contact@prabhat.online"]',"Selected message",
                     "2026-12-13T10:00:00+00:00","[]",0,"2026-12-13T10:00:00+00:00"))
            with patch("quantum_ai.mailbox_monitor.mailbox_from_environment",
                       return_value=("contact@prabhat.online","contact@prabhat.online","runtime-secret")):
                message = monitor.fetch_message(folder="INBOX", uid="10")
            self.assertEqual(message["body_text"], "Private message body")
            self.assertEqual(message["attachments"][0]["extracted_text"], "Meeting agenda")
            fake_mailbox.fetch_uid.assert_called_once()
            args = fake_mailbox.fetch_uid.call_args.kwargs
            self.assertEqual(args["uid"], "10")
            self.assertEqual(args["expected_uidvalidity"], "12345")
            with monitor._connect() as db:
                row = db.execute("SELECT * FROM mailbox_messages WHERE uid='10'").fetchone()
            self.assertNotIn("Private message body", str(tuple(row)))
            self.assertNotIn("Meeting agenda", str(tuple(row)))



    def test_forget_mailbox_index_deletes_only_selected_mailbox_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "monitor.sqlite3"
            monitor = HostingerMailboxMonitor(
                mailbox_client=FakeMailbox(), meeting_registry=FakeRegistry(), database_path=path,
            )
            with monitor._connect() as db:
                for mailbox, uid in (("founder@example.com", "10"), ("other@example.com", "20")):
                    db.execute(
                        """INSERT INTO mailbox_messages
                        (mailbox,folder,uidvalidity,uid,role,sender,recipients_json,subject,
                         message_date,attachments_json,meeting_candidate,scanned_at)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (mailbox, "INBOX", "1", uid, "inbox", "sender@example.com", "[]",
                         "Private subject", "2026-12-22T00:00:00+00:00", "[]", 0,
                         "2026-12-22T00:00:00+00:00"),
                    )
                    db.execute(
                        "INSERT INTO mailbox_cursors VALUES (?,?,?,?,?)",
                        (mailbox, "INBOX", "1", 10, "2026-12-22T00:00:00+00:00"),
                    )
                    db.execute(
                        "INSERT INTO mailbox_monitor_state VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (mailbox, "2026-12-22T00:00:00+00:00", "ok", 1, 1, 0, 0, 0, 0, ""),
                    )
            result = monitor.forget_mailbox_index("FOUNDER@example.com")
            self.assertEqual(result, {
                "messages_deleted": 1, "cursors_deleted": 1, "states_deleted": 1,
            })
            with monitor._connect() as db:
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM mailbox_messages WHERE mailbox='founder@example.com'"
                ).fetchone()[0], 0)
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM mailbox_cursors WHERE mailbox='founder@example.com'"
                ).fetchone()[0], 0)
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM mailbox_monitor_state WHERE mailbox='founder@example.com'"
                ).fetchone()[0], 0)
                self.assertEqual(db.execute(
                    "SELECT COUNT(*) FROM mailbox_messages WHERE mailbox='other@example.com'"
                ).fetchone()[0], 1)
            self.assertTrue(path.exists())

    def test_forget_mailbox_index_rejects_invalid_mailbox_without_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=FakeMailbox(), meeting_registry=FakeRegistry(),
                database_path=Path(tmp) / "monitor.sqlite3",
            )
            for invalid in ("", "  ", "x" * 255, "founder@example.com\\n"):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    monitor.forget_mailbox_index(invalid)

    def test_persistent_mail_index_schema_contains_metadata_only_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            monitor = HostingerMailboxMonitor(
                mailbox_client=FakeMailbox(), meeting_registry=FakeRegistry(),
                database_path=Path(tmp) / "monitor.sqlite3",
            )
            with monitor._connect() as db:
                columns = {
                    row["name"] for row in db.execute("PRAGMA table_info(mailbox_messages)")
                }
            self.assertEqual(columns, {
                "mailbox", "folder", "uidvalidity", "uid", "role", "sender",
                "recipients_json", "subject", "message_date", "attachments_json",
                "meeting_candidate", "scanned_at",
            })
            self.assertNotIn("body_text", columns)
            self.assertNotIn("extracted_text", columns)


if __name__ == "__main__":
    unittest.main()
