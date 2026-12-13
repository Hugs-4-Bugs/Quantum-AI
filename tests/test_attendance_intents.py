import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from quantum_ai.attendance_intents import AttendanceIntentError, AttendanceIntentStore
from quantum_ai.meeting_invitations import MeetingInvitation, MeetingRegistry


class AttendanceIntentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.calendar = Path(self.tmp.name) / "calendar.sqlite3"
        self.intents = Path(self.tmp.name) / "attendance.sqlite3"
        self.meetings = Path(self.tmp.name) / "meetings.sqlite3"
        db = sqlite3.connect(self.calendar)
        db.execute("""CREATE TABLE calendar_events (
            event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT,
            recurring_event_id TEXT, original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT,
            ends_at TEXT, timezone TEXT, organizer_email TEXT, attendees_json TEXT,
            meet_url TEXT, updated TEXT)""")
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        start = self.now + timedelta(hours=2)
        end = start + timedelta(minutes=45)
        self.start, self.end = start.isoformat(), end.isoformat()
        db.execute("""INSERT INTO calendar_events VALUES
            ('primary:event-1','primary','event-1',NULL,NULL,NULL,'confirmed','Client discovery',
             ?,?,'UTC','mailtoprabhat72@gmail.com','[]','https://meet.google.com/abc-defg-hij',?)""",
             (self.start, self.end, self.now.isoformat()))
        db.execute("""INSERT INTO calendar_events VALUES
            ('primary:event-2','primary','event-2',NULL,NULL,NULL,'confirmed','Second call',
             ?,?,'UTC','mailtoprabhat72@gmail.com','[]','https://meet.google.com/xyz-abcd-efg',?)""",
             ((self.now + timedelta(hours=2, minutes=15)).isoformat(),
              (self.now + timedelta(hours=3)).isoformat(), self.now.isoformat()))
        db.execute("""INSERT INTO calendar_events VALUES
            ('primary:event-3','primary','event-3',NULL,NULL,NULL,'cancelled','Cancelled call',
             ?,?,'UTC','mailtoprabhat72@gmail.com','[]','https://meet.google.com/jkl-mnop-qrs',?)""",
             ((self.now + timedelta(hours=4)).isoformat(),
              (self.now + timedelta(hours=5)).isoformat(), self.now.isoformat()))
        db.commit()
        db.close()
        self.store = AttendanceIntentStore(
            calendar_db_path=self.calendar, database_path=self.intents,
            meeting_registry_path=self.meetings,
        )

    def add_mail_invitation(self, *, event_key="mail-event-1", start=None,
                            attendees=("mailtoprabhat72@gmail.com",), ends_at=True):
        starts = start or (self.now + timedelta(hours=5))
        end = starts + timedelta(minutes=45) if ends_at else None
        invitation = MeetingInvitation(
            event_key=event_key,
            calendar_uid=event_key + "@example.com",
            sequence=0,
            meeting_url="https://meet.google.com/abc-defg-hij",
            meeting_id="abc-defg-hij",
            starts_at=starts.isoformat(),
            ends_at=end.isoformat() if end else None,
            title="Mail-only client meeting",
            organizer="client@example.com",
            sender="contact@prabhat.online",
            mailbox="contact@prabhat.online",
            source_uid="400",
            source_folder="INBOX.Sent",
            attendees=tuple(attendees),
        )
        MeetingRegistry(self.meetings).upsert(invitation)
        return invitation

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
        self.assertEqual(intent["status"], "event_changed")
        self.assertIn("time or Meet link changed", intent["blocker"])

    def test_calendar_cancellation_invalidates_existing_attendance_intent(self):
        self.store.delegate("event-1", "ON_BEHALF", now=self.now)
        db = sqlite3.connect(self.calendar)
        db.execute("UPDATE calendar_events SET status='cancelled' WHERE event_id='event-1'")
        db.commit()
        db.close()
        intent = self.store.list()[0]
        self.assertEqual(intent["status"], "event_changed")
        self.assertIn("no longer current", intent["blocker"])



    def test_mail_only_invitation_stays_blocked_even_if_ics_lists_google_account(self):
        self.add_mail_invitation()
        result = self.store.delegate_mail("mail-event-1", "ON_BEHALF", now=self.now)
        self.assertEqual(result["event_id"], "mail:mail-event-1")
        self.assertEqual(result["calendar_id"], "mailbox:contact@prabhat.online")
        self.assertEqual(result["mode"], "ON_BEHALF")
        self.assertEqual(result["status"], "queued_blocked_access")
        self.assertIn("cannot prove Google Meet access", result["blocker"])
        self.assertEqual(self.store.list()[0]["status"], "queued_blocked_access")

    def test_mail_only_invitation_without_google_identity_is_queued_blocked_access(self):
        self.add_mail_invitation(attendees=("client@example.com",))
        result = self.store.delegate_mail("mail-event-1", "WITH_FOUNDER", now=self.now)
        self.assertEqual(result["status"], "queued_blocked_access")
        self.assertIn("cannot prove Google Meet access", result["blocker"])
        self.assertEqual(self.store.list()[0]["status"], "queued_blocked_access")

    def test_mail_only_invitation_requires_complete_timed_event_and_meet_link(self):
        self.add_mail_invitation(ends_at=False)
        with self.assertRaisesRegex(AttendanceIntentError, "valid end time"):
            self.store.delegate_mail("mail-event-1", "ON_BEHALF", now=self.now)

    def test_mail_invitation_reschedule_invalidates_existing_delegation(self):
        first = self.add_mail_invitation()
        self.store.delegate_mail(first.event_key, "ON_BEHALF", now=self.now)
        changed_start = self.now + timedelta(hours=7)
        changed = MeetingInvitation(
            event_key=first.event_key,
            calendar_uid=first.calendar_uid,
            sequence=1,
            meeting_url=first.meeting_url,
            meeting_id=first.meeting_id,
            starts_at=changed_start.isoformat(),
            ends_at=(changed_start + timedelta(minutes=45)).isoformat(),
            title=first.title,
            organizer=first.organizer,
            sender=first.sender,
            mailbox=first.mailbox,
            source_uid="401",
            source_folder="INBOX",
            attendees=("mailtoprabhat72@gmail.com",),
        )
        MeetingRegistry(self.meetings).upsert(changed)
        intent = self.store.list()[0]
        self.assertEqual(intent["status"], "event_changed")
        self.assertIn("time or Meet link changed", intent["blocker"])

    def test_mail_only_event_overlapping_calendar_delegation_is_blocked(self):
        self.store.delegate("event-1", "WITH_FOUNDER", now=self.now)
        start = datetime.fromisoformat(self.start)
        self.add_mail_invitation(start=start)
        with self.assertRaisesRegex(AttendanceIntentError, "overlaps"):
            self.store.delegate_mail("mail-event-1", "ON_BEHALF", now=self.now)



    def test_calendar_attendee_must_accept_invitation_before_access_preflight_passes(self):
        self.assertTrue(self.store._account_is_invited({
            "organizer_email": "mailtoprabhat72@gmail.com", "attendees_json": "[]",
        }))
        self.assertTrue(self.store._account_is_invited({
            "organizer_email": "client@example.com",
            "attendees_json": '[["mailtoprabhat72@gmail.com","accepted"]]',
        }))
        self.assertFalse(self.store._account_is_invited({
            "organizer_email": "client@example.com",
            "attendees_json": '[["mailtoprabhat72@gmail.com","needsAction"]]',
        }))
        self.assertFalse(self.store._account_is_invited({
            "organizer_email": "client@example.com",
            "attendees_json": '[["mailtoprabhat72@gmail.com","declined"]]',
        }))
        self.assertFalse(self.store._account_is_invited({
            "organizer_email": "client@example.com",
            "attendees_json": '["mailtoprabhat72@gmail.com"]',
        }))



    def test_mail_only_invitation_with_exact_calendar_occurrence_must_use_calendar_queue(self):
        invitation = self.add_mail_invitation()
        db = sqlite3.connect(self.calendar)
        db.execute("""UPDATE calendar_events
            SET calendar_uid=?,starts_at=?,ends_at=?,meet_url=?
            WHERE event_id='event-1'""",
            (invitation.calendar_uid, invitation.starts_at,
             invitation.ends_at, invitation.meeting_url))
        db.commit()
        db.close()
        with self.assertRaisesRegex(AttendanceIntentError, "already matches a Google Calendar event"):
            self.store.delegate_mail(invitation.event_key, "ON_BEHALF", now=self.now)

    def test_mail_only_invitation_with_same_calendar_uid_but_different_time_is_blocked(self):
        invitation = self.add_mail_invitation()
        db = sqlite3.connect(self.calendar)
        db.execute("UPDATE calendar_events SET calendar_uid=? WHERE event_id='event-1'",
                   (invitation.calendar_uid,))
        db.commit()
        db.close()
        with self.assertRaisesRegex(AttendanceIntentError, "different Calendar time"):
            self.store.delegate_mail(invitation.event_key, "ON_BEHALF", now=self.now)



    def test_mail_only_invitation_with_cancelled_calendar_uid_is_blocked(self):
        invitation = self.add_mail_invitation()
        db = sqlite3.connect(self.calendar)
        db.execute("""UPDATE calendar_events
            SET calendar_uid=?,status='cancelled'
            WHERE event_id='event-1'""", (invitation.calendar_uid,))
        db.commit()
        db.close()
        with self.assertRaisesRegex(AttendanceIntentError, "iCalendar UID as cancelled"):
            self.store.delegate_mail(invitation.event_key, "ON_BEHALF", now=self.now)



if __name__ == "__main__":
    unittest.main()
