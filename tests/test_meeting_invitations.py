import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from quantum_ai.mail_intelligence import MailAttachment, MailMessage
from quantum_ai.meeting_invitations import (
    MeetingInvitationError, MeetingRegistry, extract_meeting_invitations,
)


class MeetingInvitationTests(unittest.TestCase):
    def _message(self, ics, uid="11", folder="INBOX"):
        attachment = MailAttachment("invite.ics", "text/calendar", len(ics), ics, "extracted_text")
        return MailMessage(uid, "client@example.com", "Project discussion", "", "", (attachment,), folder)

    def test_extracts_distinct_meet_links_and_timezone_from_calendar_events(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:client-a-1@example.com
SEQUENCE:0
DTSTART;TZID=Asia/Kolkata:20261212T110000
DTEND;TZID=Asia/Kolkata:20261212T113000
SUMMARY:Client A discovery
ORGANIZER:mailto:client-a@example.com
DESCRIPTION:Join https://meet.google.com/abc-defg-hij
END:VEVENT
BEGIN:VEVENT
UID:client-b-1@example.com
SEQUENCE:0
DTSTART:20261212T060000Z
DTEND:20261212T063000Z
SUMMARY:Client B discovery
DESCRIPTION:Join https://meet.google.com/xyz-abcd-efg
END:VEVENT
END:VCALENDAR"""
        invitations = extract_meeting_invitations(self._message(ics), "contact@example.com")
        self.assertEqual(len(invitations), 2)
        self.assertEqual({item.meeting_id for item in invitations}, {"abc-defg-hij", "xyz-abcd-efg"})
        self.assertEqual(invitations[0].starts_at, "2026-12-12T11:00:00+05:30")
        self.assertEqual(invitations[1].starts_at, "2026-12-12T06:00:00+00:00")

    def test_missing_timezone_requires_review_not_automatic_schedule(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:no-zone@example.com
DTSTART:20261212T110000
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        item = extract_meeting_invitations(self._message(ics), "contact@example.com")[0]
        self.assertTrue(item.needs_review)
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            registry.upsert(item)
            with self.assertRaises(MeetingInvitationError):
                registry.approve(item.event_key, now=datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc))

    def test_duplicate_invitation_is_idempotent_and_requires_approval(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:dedupe@example.com
SEQUENCE:0
DTSTART:20261212T060000Z
DTEND:20261212T063000Z
SUMMARY:Client meeting
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        item = extract_meeting_invitations(self._message(ics), "contact@example.com")[0]
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            self.assertEqual(registry.upsert(item), "pending_approval")
            self.assertEqual(registry.upsert(item), "pending_approval")
            rows = registry.list()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].approval_state, "pending")
            registry.approve(item.event_key, now=datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc))
            self.assertEqual(registry.list()[0].status, "approved")

    def test_higher_sequence_reschedule_resets_founder_approval(self):
        base = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:reschedule@example.com
SEQUENCE:{sequence}
DTSTART:{start}
DTEND:{end}
SUMMARY:Rescheduled meeting
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        first = extract_meeting_invitations(self._message(base.format(
            sequence=0, start="20261212T060000Z", end="20261212T063000Z")), "contact@example.com")[0]
        changed = extract_meeting_invitations(self._message(base.format(
            sequence=1, start="20261212T070000Z", end="20261212T073000Z")), "contact@example.com")[0]
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            registry.upsert(first)
            registry.approve(first.event_key, now=datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc))
            registry.upsert(changed)
            self.assertEqual(registry.list()[0].status, "pending_approval")
            self.assertEqual(registry.list()[0].approval_state, "pending")

    def test_cancelled_invitation_revokes_approval(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:cancel@example.com
SEQUENCE:2
STATUS:CANCELLED
DTSTART:20261212T060000Z
DTEND:20261212T063000Z
SUMMARY:Cancelled
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        item = extract_meeting_invitations(self._message(ics), "contact@example.com")[0]
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            registry.upsert(item)
            self.assertEqual(registry.list()[0].status, "cancelled")
            with self.assertRaises(MeetingInvitationError):
                registry.approve(item.event_key, now=datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc))

    def test_all_day_calendar_event_is_not_scheduled(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:all-day@example.com
DTSTART;VALUE=DATE:20261212
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        item = extract_meeting_invitations(self._message(ics), "contact@example.com")[0]
        self.assertTrue(item.needs_review)

    def test_cancellation_without_meet_url_revokes_existing_event(self):
        original = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:cancel-no-link@example.com
SEQUENCE:0
DTSTART:20261212T060000Z
DTEND:20261212T063000Z
SUMMARY:Client meeting
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        cancelled = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:cancel-no-link@example.com
SEQUENCE:1
STATUS:CANCELLED
SUMMARY:Client meeting cancelled
END:VEVENT
END:VCALENDAR"""
        first = extract_meeting_invitations(self._message(original), "contact@example.com")[0]
        second = extract_meeting_invitations(self._message(cancelled), "contact@example.com")[0]
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            registry.upsert(first)
            registry.approve(first.event_key, now=datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc))
            registry.upsert(second)
            stored = registry.list()[0]
            self.assertEqual(stored.status, "cancelled")
            self.assertEqual(stored.approval_state, "revoked")
            self.assertEqual(stored.meeting_id, "abc-defg-hij")

    def test_plain_text_requires_explicit_timezone_aware_start(self):
        message = MailMessage("2", "client@example.com", "Invite", "",
            "Join https://meet.google.com/abc-defg-hij\nMeeting start: 2026-12-12T11:00:00+05:30", ())
        item = extract_meeting_invitations(message, "contact@example.com")[0]
        self.assertEqual(item.starts_at, "2026-12-12T11:00:00+05:30")

    def test_quantumai_booking_email_extracts_local_datetime_timezone_duration_and_id(self):
        message = MailMessage(
            "632",
            "booking@example.com",
            "📅 New Meeting: Preethi Pandey — 2026-12-12",
            "2026-12-11T16:00:00+00:00",
            """New meeting scheduled
Name: Preethi Pandey
Email: guest@example.com
Date & Time: Saturday, December 12, 2026 at 04:30 PM
Timezone: Asia/Kolkata
Duration: 60 minutes
Meeting ID: sess_1795707109525_49d09
https://meet.google.com/ztx-ewqj-ffk""",
            (),
        )
        item = extract_meeting_invitations(message, "contact@example.com")[0]
        self.assertEqual(item.starts_at, "2026-12-12T16:30:00+05:30")
        self.assertEqual(item.ends_at, "2026-12-12T17:30:00+05:30")
        self.assertEqual(item.calendar_uid, "sess_1795707109525_49d09")
        self.assertEqual(item.meeting_url, "https://meet.google.com/ztx-ewqj-ffk")
        self.assertEqual(item.meeting_id, "ztx-ewqj-ffk")

    def test_quantumai_booking_parser_rejects_date_mismatch_and_bad_timezone(self):
        base = """New meeting scheduled
Date & Time: Saturday, December 12, 2026 at 04:30 PM
Timezone: Asia/Kolkata
Duration: 60 minutes
Meeting ID: sess_123
https://meet.google.com/ztx-ewqj-ffk"""
        mismatch = MailMessage(
            "632", "booking@example.com",
            "New Meeting: Preethi — 2026-12-13", "", base, (),
        )
        no_timezone = MailMessage(
            "633", "booking@example.com",
            "New Meeting: Preethi — 2026-12-12", "",
            base.replace("Timezone: Asia/Kolkata", "Timezone: Unknown/Zone"), (),
        )
        self.assertIsNone(extract_meeting_invitations(mismatch, "contact@example.com")[0].starts_at)
        self.assertIsNone(extract_meeting_invitations(no_timezone, "contact@example.com")[0].starts_at)

    def test_registry_claims_only_approved_due_meetings(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:due@example.com
DTSTART:20261211T113000Z
DTEND:20261211T120000Z
SUMMARY:Due now
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        item = extract_meeting_invitations(self._message(ics), "contact@example.com")[0]
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            registry.upsert(item)
            self.assertIsNone(registry.claim_due(datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc)))
            registry.approve(item.event_key, now=datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc))
            claimed = registry.claim_due(datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc))
            self.assertIsNotNone(claimed)
            self.assertEqual(claimed.meeting_id, "abc-defg-hij")
            self.assertIsNone(registry.claim_due(datetime(2026, 12, 11, 11, 31, tzinfo=timezone.utc)))


    def test_meeting_registry_preserves_actual_inbox_or_sent_source_folder(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:source-folder@example.com
SEQUENCE:0
DTSTART:20261214T060000Z
DTEND:20261214T063000Z
SUMMARY:Sent client meeting
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        item = extract_meeting_invitations(
            self._message(ics, uid="77", folder="INBOX.Sent"), "contact@prabhat.online",
        )[0]
        self.assertEqual(item.source_folder, "INBOX.Sent")
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            registry.upsert(item)
            stored = registry.list()[0]
        self.assertEqual(stored.source_folder, "INBOX.Sent")
        self.assertEqual(stored.source_uid, "77")

    def test_meeting_registry_migrates_existing_database_without_losing_rows(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy-meetings.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE meetings (
                event_key TEXT PRIMARY KEY, calendar_uid TEXT NOT NULL,
                sequence INTEGER NOT NULL, meeting_id TEXT NOT NULL, meeting_url TEXT NOT NULL,
                starts_at TEXT, ends_at TEXT, title TEXT NOT NULL, organizer TEXT NOT NULL,
                sender TEXT NOT NULL, mailbox TEXT NOT NULL, source_uid TEXT NOT NULL,
                status TEXT NOT NULL, approval_state TEXT NOT NULL, updated_at TEXT NOT NULL)""")
            db.execute("""INSERT INTO meetings VALUES
                ('legacy','legacy@example.com',0,'abc-defg-hij',
                 'https://meet.google.com/abc-defg-hij','2026-12-14T06:00:00+00:00',
                 '2026-12-14T06:30:00+00:00','Legacy meeting','client@example.com',
                 'client@example.com','contact@prabhat.online','1',
                 'pending_approval','pending','2026-12-13T00:00:00+00:00')""")
            db.commit()
            db.close()
            registry = MeetingRegistry(path)
            stored = registry.list()[0]
            self.assertEqual(stored.event_key, "legacy")
            self.assertEqual(stored.source_folder, "INBOX")
            self.assertEqual(stored.attendees, ())



    def test_extracts_ics_attendee_emails_and_persists_them(self):
        ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:attendees@example.com
SEQUENCE:0
DTSTART:20261214T060000Z
DTEND:20261214T063000Z
SUMMARY:AI representative test
ORGANIZER:mailto:client@example.com
ATTENDEE;CN="AI Representative";ROLE=REQ-PARTICIPANT:mailto:mailtoprabhat72@gmail.com
ATTENDEE;CN="Client";ROLE=REQ-PARTICIPANT:mailto:client@example.com
DESCRIPTION:https://meet.google.com/abc-defg-hij
END:VEVENT
END:VCALENDAR"""
        item = extract_meeting_invitations(
            self._message(ics, uid="80", folder="INBOX.Sent"), "contact@prabhat.online",
        )[0]
        self.assertEqual(
            item.attendees,
            ("mailtoprabhat72@gmail.com", "client@example.com"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            registry.upsert(item)
            stored = registry.list()[0]
        self.assertIn("mailtoprabhat72@gmail.com", stored.attendees)
        self.assertEqual(stored.source_folder, "INBOX.Sent")



if __name__ == "__main__":
    unittest.main()
