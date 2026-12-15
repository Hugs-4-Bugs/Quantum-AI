import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from quantum_ai.mail_intelligence import MailAttachment, MailMessage
from quantum_ai.meeting_invitations import MeetingRegistry, extract_meeting_invitations
from quantum_ai.meeting_scheduler import MeetingEmailScheduler


class MeetingEmailSchedulerTests(unittest.TestCase):
    def _invitation(self, uid, code):
        ics = f"""BEGIN:VCALENDAR
BEGIN:VEVENT
UID:{uid}
DTSTART:20261211T113000Z
DTEND:20261211T120000Z
SUMMARY:{uid}
DESCRIPTION:https://meet.google.com/{code}
END:VEVENT
END:VCALENDAR"""
        attachment = MailAttachment("invite.ics", "text/calendar", len(ics), ics, "extracted_text")
        message = MailMessage(uid, f"{uid}@client.example", uid, "", "", (attachment,))
        return extract_meeting_invitations(message, "contact@example.com")[0]

    def test_two_clients_keep_distinct_meeting_links_and_approval_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            first = self._invitation("client-a", "abc-defg-hij")
            second = self._invitation("client-b", "xyz-abcd-efg")
            registry.upsert(first)
            registry.upsert(second)
            rows = registry.list()
            self.assertEqual(len(rows), 2)
            self.assertEqual({r.meeting_url for r in rows},
                {"https://meet.google.com/abc-defg-hij", "https://meet.google.com/xyz-abcd-efg"})
            self.assertTrue(all(r.approval_state == "pending" for r in rows))

    def test_upcoming_view_prioritizes_future_and_separates_unknown_time_from_past(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            future_later = replace(
                self._invitation("future-later", "xyz-abcd-efg"),
                starts_at="2026-12-13T10:00:00+05:30",
            )
            future_soon = replace(
                self._invitation("future-soon", "abc-defg-hij"),
                starts_at="2026-12-12T09:00:00+05:30",
            )
            no_time = replace(
                self._invitation("unknown-time", "pqr-stuv-wxy"),
                starts_at=None, ends_at=None,
            )
            past = replace(
                self._invitation("past-event", "lmn-opqr-stu"),
                starts_at="2026-12-11T10:00:00+05:30",
            )
            completed = replace(
                self._invitation("completed-event", "def-ghij-klm"),
                starts_at="2026-12-11T09:00:00+05:30",
            )

            for item in (future_later, future_soon, no_time, past, completed):
                registry.upsert(item)
            registry.set_status(completed.event_key, "completed")

            now = datetime.fromisoformat("2026-12-12T07:40:00+05:30")
            upcoming, needs_review, hidden = registry.upcoming(now=now)

            self.assertEqual(
                [item.event_key for item in upcoming],
                [future_soon.event_key, future_later.event_key],
            )
            self.assertEqual([item.event_key for item in needs_review], [no_time.event_key])
            self.assertEqual(hidden, 2)  # past scheduled and completed history

    def test_upcoming_view_requires_timezone_aware_reference_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            with self.assertRaises(ValueError):
                registry.upcoming(now=datetime(2026, 12, 12, 7, 40))

    def test_scheduler_passes_the_claimed_invitation_url_not_a_constant(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            item = self._invitation("client-a", "abc-defg-hij")
            registry.upsert(item)
            now = datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc)
            registry.approve(item.event_key, now=now)
            capture = Mock()
            scheduler = MeetingEmailScheduler(
                registry=registry, mailbox=Mock(), capture=capture,
                clock=lambda: now, reports_dir=Path(tmp) / "reports",
            )
            result = scheduler.run_due_once()
            self.assertEqual(result, (item.event_key, "completed"))
            self.assertEqual(capture.call_args.kwargs["meeting_url"], "https://meet.google.com/abc-defg-hij")
            self.assertEqual(registry.list()[0].status, "completed")

    def test_scheduler_uses_owner_private_reports_directory(self):
        import stat
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            item = self._invitation("client-private", "abc-defg-hij")
            registry.upsert(item)
            now = datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc)
            registry.approve(item.event_key, now=now)
            reports = Path(tmp) / "reports"
            capture = Mock()
            scheduler = MeetingEmailScheduler(
                registry=registry, mailbox=Mock(), capture=capture,
                clock=lambda: now, reports_dir=reports,
            )
            self.assertEqual(scheduler.run_due_once(), (item.event_key, "completed"))
            self.assertEqual(stat.S_IMODE(reports.stat().st_mode), 0o700)
            self.assertEqual(Path(capture.call_args.kwargs["output_path"]).parent, reports)

    def test_scheduler_fails_closed_for_non_private_reports_directory(self):
        import stat
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            item = self._invitation("client-shared", "abc-defg-hij")
            registry.upsert(item)
            now = datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc)
            registry.approve(item.event_key, now=now)
            reports = Path(tmp) / "shared-reports"
            reports.mkdir(mode=0o755)
            reports.chmod(0o755)
            capture = Mock()
            scheduler = MeetingEmailScheduler(
                registry=registry, mailbox=Mock(), capture=capture,
                clock=lambda: now, reports_dir=reports,
            )
            self.assertEqual(scheduler.run_due_once(), (item.event_key, "failed"))
            capture.assert_not_called()
            self.assertEqual(stat.S_IMODE(reports.stat().st_mode), 0o755)

    def test_failed_capture_is_recorded_and_not_retried_automatically(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = MeetingRegistry(Path(tmp) / "meetings.sqlite3")
            item = self._invitation("client-a", "abc-defg-hij")
            registry.upsert(item)
            now = datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc)
            registry.approve(item.event_key, now=now)
            capture = Mock(side_effect=RuntimeError("test failure"))
            scheduler = MeetingEmailScheduler(
                registry=registry, mailbox=Mock(), capture=capture,
                clock=lambda: datetime(2026, 12, 11, 11, 30, tzinfo=timezone.utc),
                reports_dir=Path(tmp) / "reports",
            )
            self.assertEqual(scheduler.run_due_once(), (item.event_key, "failed"))
            self.assertIsNone(scheduler.run_due_once())
            self.assertEqual(capture.call_count, 1)


if __name__ == "__main__":
    unittest.main()
