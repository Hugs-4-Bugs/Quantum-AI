import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from quantum_ai.attendance_intents import AttendanceIntentError, AttendanceIntentStore


class AttendanceIntentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.calendar = Path(self.tmp.name) / "calendar.sqlite3"
        self.intents = Path(self.tmp.name) / "attendance.sqlite3"
        db = sqlite3.connect(self.calendar)
        db.execute("""CREATE TABLE calendar_events (
            event_key TEXT, calendar_id TEXT, event_id TEXT, recurring_event_id TEXT,
            original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT,
            ends_at TEXT, timezone TEXT, organizer_email TEXT, attendees_json TEXT,
            meet_url TEXT, updated TEXT)""")
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        start = self.now + timedelta(hours=2)
        end = start + timedelta(minutes=45)
        self.start, self.end = start.isoformat(), end.isoformat()
        db.execute("""INSERT INTO calendar_events VALUES
            ('primary:event-1','primary','event-1',NULL,NULL,'confirmed','Client discovery',
             ?,?,'UTC','mailtoprabhat72@gmail.com','[]','https://meet.google.com/abc-defg-hij',?)""",
             (self.start, self.end, self.now.isoformat()))
        db.execute("""INSERT INTO calendar_events VALUES
            ('primary:event-2','primary','event-2',NULL,NULL,'confirmed','Second call',
             ?,?,'UTC','mailtoprabhat72@gmail.com','[]','https://meet.google.com/xyz-abcd-efg',?)""",
             ((self.now + timedelta(hours=2, minutes=15)).isoformat(),
              (self.now + timedelta(hours=3)).isoformat(), self.now.isoformat()))
        db.execute("""INSERT INTO calendar_events VALUES
            ('primary:event-3','primary','event-3',NULL,NULL,'cancelled','Cancelled call',
             ?,?,'UTC','mailtoprabhat72@gmail.com','[]','https://meet.google.com/jkl-mnop-qrs',?)""",
             ((self.now + timedelta(hours=4)).isoformat(),
              (self.now + timedelta(hours=5)).isoformat(), self.now.isoformat()))
        db.commit()
        db.close()
        self.store = AttendanceIntentStore(calendar_db_path=self.calendar, database_path=self.intents)

    def test_delegates_exact_calendar_event_without_starting_a_bot(self):
        result = self.store.delegate("event-1", "WITH_FOUNDER", now=self.now)
        self.assertEqual(result["status"], "queued_blocked_preflight")
        self.assertEqual(result["mode"], "WITH_FOUNDER")
        self.assertIn("authenticated Vexa", result["blocker"])
        self.assertEqual(self.store.list()[0]["event_id"], "event-1")

    def test_supports_on_behalf_mode_as_capture_only_queue_item(self):
        result = self.store.delegate("event-1", "ON_BEHALF", now=self.now)
        self.assertEqual(result["mode"], "ON_BEHALF")
        self.assertEqual(result["status"], "queued_blocked_preflight")

    def test_rejects_unconfirmed_calendar_event(self):
        with self.assertRaises(AttendanceIntentError):
            self.store.delegate("event-3", "ON_BEHALF", now=self.now)

    def test_rejects_unknown_event_and_invalid_mode(self):
        with self.assertRaises(AttendanceIntentError):
            self.store.delegate("missing", "ON_BEHALF", now=self.now)
        with self.assertRaises(AttendanceIntentError):
            self.store.delegate("event-1", "AUTOMATIC", now=self.now)

    def test_blocks_overlapping_delegated_meetings(self):
        self.store.delegate("event-1", "WITH_FOUNDER", now=self.now)
        with self.assertRaisesRegex(AttendanceIntentError, "overlaps"):
            self.store.delegate("event-2", "ON_BEHALF", now=self.now)

    def test_revocation_is_persisted(self):
        self.store.delegate("event-1", "ON_BEHALF", now=self.now)
        result = self.store.revoke("event-1", now=self.now + timedelta(minutes=1))
        self.assertEqual(result["status"], "revoked")
        self.assertEqual(self.store.list()[0]["status"], "revoked")


    def test_calendar_reschedule_invalidates_existing_attendance_intent(self):
        self.store.delegate("event-1", "WITH_FOUNDER", now=self.now)
        changed_start = self.now + timedelta(hours=4)
        changed_end = changed_start + timedelta(minutes=45)
        db = sqlite3.connect(self.calendar)
        db.execute("UPDATE calendar_events SET starts_at=?,ends_at=? WHERE event_id='event-1'",
                   (changed_start.isoformat(), changed_end.isoformat()))
        db.commit()
        db.close()
        intent = self.store.list()[0]
        self.assertEqual(intent["status"], "calendar_changed")
        self.assertIn("time or Meet link changed", intent["blocker"])

    def test_calendar_cancellation_invalidates_existing_attendance_intent(self):
        self.store.delegate("event-1", "ON_BEHALF", now=self.now)
        db = sqlite3.connect(self.calendar)
        db.execute("UPDATE calendar_events SET status='cancelled' WHERE event_id='event-1'")
        db.commit()
        db.close()
        intent = self.store.list()[0]
        self.assertEqual(intent["status"], "calendar_changed")
        self.assertIn("no longer confirmed", intent["blocker"])



if __name__ == "__main__":
    unittest.main()
