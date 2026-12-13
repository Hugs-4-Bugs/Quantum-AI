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



if __name__ == "__main__":
    unittest.main()
