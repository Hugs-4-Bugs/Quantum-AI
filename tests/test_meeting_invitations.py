import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from quantum_ai.mail_intelligence import MailAttachment, MailMessage
from quantum_ai.meeting_invitations import (
    MeetingInvitationError, MeetingRegistry, extract_meeting_invitations,
)


class MeetingInvitationTests(unittest.TestCase):
    def _message(self, ics, uid="11"):
        attachment = MailAttachment("invite.ics", "text/calendar", len(ics), ics, "extracted_text")
        return MailMessage(uid, "client@example.com", "Project discussion", "", "", (attachment,))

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


if __name__ == "__main__":
    unittest.main()
