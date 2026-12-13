import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from quantum_ai.dashboard import build_dashboard_snapshot
from quantum_ai.attendance_intents import AttendanceIntentStore


class FakeMonitor:
    def dashboard_snapshot(self, *, mailbox, limit):
        return {
            "state": {"status": "healthy", "last_scan_at": "2026-12-13T10:00:00+00:00",
                      "backlog": 0, "skipped_oversize": 0},
            "folders": [{"folder": "INBOX", "last_uid": 10},
                        {"folder": "INBOX.Sent", "last_uid": 20}],
            "messages": [
                {"folder": "INBOX", "uid": "10", "role": "inbox",
                 "sender": "client@example.com", "recipients": ["contact@prabhat.online"],
                 "subject": "Meeting invitation", "message_date": "2026-12-13T09:00:00+00:00",
                 "attachments": [], "meeting_candidate": True, "scanned_at": "2026-12-13T10:00:00+00:00"},
                {"folder": "INBOX.Sent", "uid": "20", "role": "sent",
                 "sender": "contact@prabhat.online", "recipients": ["client@example.com"],
                 "subject": "Proposed meeting", "message_date": "2026-12-13T09:30:00+00:00",
                 "attachments": [], "meeting_candidate": False, "scanned_at": "2026-12-13T10:00:00+00:00"},
            ],
        }


class FakeRegistry:
    def list(self): return ()


class DashboardSnapshotTests(unittest.TestCase):
    def test_snapshot_separates_inbox_sent_and_uses_calendar_as_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, recurring_event_id TEXT,
                original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT,
                ends_at TEXT, timezone TEXT, organizer_email TEXT, attendees_json TEXT,
                meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            db.execute("""INSERT INTO calendar_sync VALUES ('primary','opaque-token','2026-12-13T10:00:00+00:00')""")
            db.execute("""INSERT INTO calendar_events VALUES
                ('primary:event-1','primary','event-1',NULL,NULL,'confirmed','Calendar meeting',
                 '2026-12-14T10:00:00+05:30','2026-12-14T10:30:00+05:30','Asia/Kolkata',
                 'mailtoprabhat72@gmail.com','[]','https://meet.google.com/abc-defg-hij',
                 '2026-12-13T09:00:00+00:00')""")
            db.commit()
            db.close()
            attendance = AttendanceIntentStore(
                calendar_db_path=path, database_path=Path(tmp) / "attendance.sqlite3",
            )
            snapshot = build_dashboard_snapshot(
                mail_monitor=FakeMonitor(), meeting_registry=FakeRegistry(),
                attendance_store=attendance, calendar_db_path=path,
            )
        self.assertEqual(snapshot["counts"]["inbox"], 1)
        self.assertEqual(snapshot["counts"]["sent"], 1)
        self.assertEqual(snapshot["counts"]["upcoming_meetings"], 1)
        self.assertEqual(snapshot["upcoming"][0]["summary"], "Calendar meeting")
        self.assertEqual(snapshot["google_account"], "mailtoprabhat72@gmail.com")
        self.assertNotIn("body_text", snapshot["mail"]["messages"][0])


    def test_dashboard_filters_calendar_history_before_future_event_limit(self):
        from datetime import datetime, timedelta, timezone
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, recurring_event_id TEXT,
                original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT,
                ends_at TEXT, timezone TEXT, organizer_email TEXT, attendees_json TEXT,
                meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            db.execute("INSERT INTO calendar_sync VALUES ('primary','sync-token','2026-12-13T10:00:00+00:00')")
            past = datetime.now(timezone.utc) - timedelta(days=10)
            rows = []
            for index in range(501):
                start = past + timedelta(minutes=index)
                end = start + timedelta(minutes=30)
                rows.append((
                    f"primary:past-{index}", "primary", f"past-{index}", None, None,
                    "confirmed", "Past meeting", start.isoformat(), end.isoformat(), "UTC",
                    "client@example.com", "[]", "https://meet.google.com/abc-defg-hij", start.isoformat(),
                ))
            future = datetime.now(timezone.utc) + timedelta(days=2)
            for index in range(2):
                start = future + timedelta(hours=index)
                end = start + timedelta(minutes=30)
                rows.append((
                    f"primary:future-{index}", "primary", f"future-{index}", None, None,
                    "confirmed", "Future meeting", start.isoformat(), end.isoformat(), "UTC",
                    "client@example.com", "[]", "https://meet.google.com/xyz-abcd-efg", start.isoformat(),
                ))
            db.executemany("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            db.commit()
            db.close()
            attendance = AttendanceIntentStore(
                calendar_db_path=path, database_path=Path(tmp) / "attendance.sqlite3",
            )
            snapshot = build_dashboard_snapshot(
                mail_monitor=FakeMonitor(), meeting_registry=FakeRegistry(),
                attendance_store=attendance, calendar_db_path=path,
            )
        self.assertEqual(snapshot["counts"]["calendar_events"], 503)
        self.assertEqual(snapshot["counts"]["upcoming_meetings"], 2)
        self.assertTrue(all(item["event_id"].startswith("future-") for item in snapshot["upcoming"]))



if __name__ == "__main__":
    unittest.main()
