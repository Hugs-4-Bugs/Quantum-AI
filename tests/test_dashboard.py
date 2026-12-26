import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from quantum_ai.dashboard import _PAGE, LocalDashboardServer, build_dashboard_snapshot, list_report_metadata, resolve_private_report
from quantum_ai.attendance_intents import AttendanceIntentStore


class FakeMonitor:
    def scan_until_caught_up(self, *, mailbox, max_scans):
        from types import SimpleNamespace
        return SimpleNamespace(
            scans=1, folders_scanned=2, messages_scanned=0, meeting_candidates=0,
            skipped_oversize=0, skipped_size_unavailable=0, backlog=False,
        )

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
    def __init__(self, items=()):
        self.items = tuple(items)
    def list(self): return self.items


class DashboardSnapshotTests(unittest.TestCase):
    def test_live_roster_panel_is_wired_to_local_ephemeral_api(self):
        self.assertIn('id="live-roster"', _PAGE)
        self.assertIn("/api/participant-roster", _PAGE)
        self.assertIn("not proof of who spoke", _PAGE)

    def test_snapshot_exposes_verified_audit_activity_without_identifiers(self):
        from quantum_ai.audit import AuditEventType, new_audit_event
        from quantum_ai.audit_ledger import AppendOnlyAuditLedger
        with tempfile.TemporaryDirectory() as tmp:
            audit_path = Path(tmp) / "audit.jsonl"
            AppendOnlyAuditLedger(audit_path).append(new_audit_event(
                AuditEventType.CONSENT_GRANTED, "private-delegation-id",
                "private-meeting-id", "founder", "capture_consent_active",
            ))
            calendar_path = Path(tmp) / "calendar.sqlite3"
            attendance = AttendanceIntentStore(
                calendar_db_path=calendar_path, database_path=Path(tmp) / "attendance.sqlite3",
            )
            snapshot = build_dashboard_snapshot(
                mail_monitor=FakeMonitor(), meeting_registry=FakeRegistry(),
                attendance_store=attendance, calendar_db_path=calendar_path, audit_path=audit_path,
            )
        self.assertEqual(snapshot["audit"]["status"], "verified")
        self.assertEqual(snapshot["audit"]["event_count"], 1)
        self.assertEqual(snapshot["audit"]["events"][0]["event_type"], "consent.granted")
        self.assertEqual(set(snapshot["audit"]["events"][0]), {"event_type", "occurred_at", "reason_code"})
        self.assertNotIn("private-meeting-id", str(snapshot["audit"]))

    def test_snapshot_does_not_infer_completed_meetings_from_elapsed_calendar_events(self):
        from types import SimpleNamespace
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        completed = SimpleNamespace(
            event_key="completed-key", calendar_uid="uid-completed", sequence=0,
            mailbox="", source_uid="", source_folder="INBOX", attendees=(), meeting_id="meet-1",
            meeting_url="", starts_at=(now-timedelta(days=2)).isoformat(),
            ends_at=(now-timedelta(days=2)+timedelta(minutes=30)).isoformat(),
            title="Truly completed", organizer="", sender="", status="completed", approval_state="done",
        )
        running = SimpleNamespace(
            event_key="running-key", calendar_uid="uid-running", sequence=0,
            mailbox="", source_uid="", source_folder="INBOX", attendees=(), meeting_id="meet-2",
            meeting_url="", starts_at=None, ends_at=None,
            title="Still running", organizer="", sender="", status="running", approval_state="approved",
        )
        with tempfile.TemporaryDirectory() as tmp:
            calendar_path = Path(tmp) / "calendar.sqlite3"
            db=sqlite3.connect(calendar_path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT, recurring_event_id TEXT,
                original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT, ends_at TEXT,
                timezone TEXT, organizer_email TEXT, attendees_json TEXT, meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            db.execute("INSERT INTO calendar_sync VALUES ('primary','token',?)",(now.isoformat(),))
            past_start=(now-timedelta(days=3)).isoformat()
            past_end=(now-timedelta(days=3)+timedelta(minutes=30)).isoformat()
            db.execute("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("key","primary","calendar-past","uid-past",None,None,"confirmed","Calendar past",past_start,past_end,"UTC","client@example.com","[]",None,now.isoformat()))
            db.commit();db.close()
            registry=FakeRegistry((completed,running))
            attendance=AttendanceIntentStore(
                calendar_db_path=calendar_path,database_path=Path(tmp)/"attendance.sqlite3",
            )
            snapshot=build_dashboard_snapshot(
                mail_monitor=FakeMonitor(),meeting_registry=registry,
                attendance_store=attendance,calendar_db_path=calendar_path,
                audit_path=Path(tmp)/"audit.jsonl",
            )
        self.assertEqual(snapshot["counts"]["past_meetings"], 1)
        self.assertEqual(snapshot["counts"]["completed_meetings"], 1)
        self.assertEqual(snapshot["counts"]["running_meetings"], 1)
        self.assertEqual(snapshot["tasks"]["completed"][0]["title"], "Truly completed")
        self.assertTrue(any(item["status"] == "running" for item in snapshot["tasks"]["pending"]))

    def test_snapshot_separates_inbox_sent_and_uses_calendar_as_schedule(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT, recurring_event_id TEXT,
                original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT,
                ends_at TEXT, timezone TEXT, organizer_email TEXT, attendees_json TEXT,
                meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            db.execute("""INSERT INTO calendar_sync VALUES ('primary','opaque-token','2026-12-13T10:00:00+00:00')""")
            from datetime import datetime, timedelta, timezone
            start = datetime.now(timezone.utc) + timedelta(days=1)
            end = start + timedelta(minutes=30)
            db.execute(
                "INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("primary:event-1", "primary", "event-1", "invite-uid@example.com", None, None,
                 "confirmed", "Calendar meeting", start.isoformat(), end.isoformat(), "Asia/Kolkata",
                 "mailtoprabhat72@gmail.com", "[]", "https://meet.google.com/abc-defg-hij",
                 datetime.now(timezone.utc).isoformat()),
            )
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
        self.assertEqual(snapshot["participant_context"], [])
        self.assertEqual(snapshot["counts"]["verified_participants"], 0)
        self.assertNotIn("body_text", snapshot["mail"]["messages"][0])



    def test_snapshot_classifies_all_day_calendar_events(self):
        from datetime import timedelta, datetime, timezone
        from zoneinfo import ZoneInfo
        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        upcoming_day = today + timedelta(days=2)
        past_day = today - timedelta(days=3)
        rows = [
            ("primary:all-day-future", "primary", "all-day-future", None, None, None,
             "confirmed", "All-day future", upcoming_day.isoformat(),
             (upcoming_day + timedelta(days=1)).isoformat(), "Asia/Kolkata",
             "client@example.com", "[]", None, datetime.now(timezone.utc).isoformat()),
            ("primary:all-day-past", "primary", "all-day-past", None, None, None,
             "confirmed", "All-day past", past_day.isoformat(),
             (past_day + timedelta(days=1)).isoformat(), "Asia/Kolkata",
             "client@example.com", "[]", None, datetime.now(timezone.utc).isoformat()),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT, recurring_event_id TEXT,
                original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT,
                ends_at TEXT, timezone TEXT, organizer_email TEXT, attendees_json TEXT,
                meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            db.execute("INSERT INTO calendar_sync VALUES ('primary','sync-token',?)",
                       (datetime.now(timezone.utc).isoformat(),))
            db.executemany("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
            db.commit(); db.close()
            attendance = AttendanceIntentStore(
                calendar_db_path=path, database_path=Path(tmp) / "attendance.sqlite3",
            )
            snapshot = build_dashboard_snapshot(
                mail_monitor=FakeMonitor(), meeting_registry=FakeRegistry(),
                attendance_store=attendance, calendar_db_path=path,
            )
        self.assertEqual([event["event_id"] for event in snapshot["upcoming"]], ["all-day-future"])
        self.assertEqual([event["event_id"] for event in snapshot["past"]], ["all-day-past"])
        self.assertTrue(snapshot["upcoming"][0]["all_day"])
        self.assertFalse(snapshot["upcoming"][0]["delegation_allowed"])

    def test_all_day_events_require_event_or_explicit_calendar_timezone(self):
        import os
        from datetime import timedelta, datetime, timezone
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from zoneinfo import ZoneInfo

        today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        event_day = today + timedelta(days=2)
        row = (
            "primary:all-day-no-zone", "primary", "all-day-no-zone", None, None, None,
            "confirmed", "All-day without timezone", event_day.isoformat(),
            (event_day + timedelta(days=1)).isoformat(), None,
            "client@example.com", "[]", None, datetime.now(timezone.utc).isoformat(),
        )
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT,
                recurring_event_id TEXT, original_start_time TEXT, status TEXT, summary TEXT,
                starts_at TEXT, ends_at TEXT, timezone TEXT, organizer_email TEXT,
                attendees_json TEXT, meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            db.execute("INSERT INTO calendar_sync VALUES ('primary','sync-token',?)",
                       (datetime.now(timezone.utc).isoformat(),))
            db.execute("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", row)
            db.commit()
            db.close()
            attendance = AttendanceIntentStore(
                calendar_db_path=path, database_path=Path(tmp) / "attendance.sqlite3",
            )
            with patch.dict(os.environ, {"QUANTUM_CALENDAR_TIMEZONE": ""}):
                unknown = build_dashboard_snapshot(
                    mail_monitor=FakeMonitor(), meeting_registry=FakeRegistry(),
                    attendance_store=attendance, calendar_db_path=path,
                )
            with patch.dict(os.environ, {"QUANTUM_CALENDAR_TIMEZONE": "Asia/Kolkata"}):
                configured = build_dashboard_snapshot(
                    mail_monitor=FakeMonitor(), meeting_registry=FakeRegistry(),
                    attendance_store=attendance, calendar_db_path=path,
                )

        self.assertEqual(unknown["calendar"]["events"][0]["lifecycle"], "timezone_unknown")
        self.assertEqual(unknown["upcoming"], [])
        self.assertEqual(unknown["ongoing"], [])
        self.assertEqual(unknown["past"], [])
        self.assertEqual([item["event_id"] for item in configured["upcoming"]], ["all-day-no-zone"])

    def test_dashboard_filters_calendar_history_before_future_event_limit(self):
        from datetime import datetime, timedelta, timezone
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT, recurring_event_id TEXT,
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
                    f"primary:past-{index}", "primary", f"past-{index}", f"past-uid-{index}@example.com", None, None,
                    "confirmed", "Past meeting", start.isoformat(), end.isoformat(), "UTC",
                    "client@example.com", "[]", "https://meet.google.com/abc-defg-hij", start.isoformat(),
                ))
            future = datetime.now(timezone.utc) + timedelta(days=2)
            for index in range(2):
                start = future + timedelta(hours=index)
                end = start + timedelta(minutes=30)
                rows.append((
                    f"primary:future-{index}", "primary", f"future-{index}", f"future-uid-{index}@example.com", None, None,
                    "confirmed", "Future meeting", start.isoformat(), end.isoformat(), "UTC",
                    "client@example.com", "[]", "https://meet.google.com/xyz-abcd-efg", start.isoformat(),
                ))
            db.executemany("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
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



    def test_email_ics_invitation_matches_exact_calendar_uid_and_time(self):
        from datetime import datetime, timedelta, timezone
        from types import SimpleNamespace
        now = datetime.now(timezone.utc).replace(microsecond=0)
        start = now + timedelta(days=3)
        end = start + timedelta(minutes=45)
        proposal = SimpleNamespace(
            event_key="hostinger:inbox:uid-12",
            meeting_id="abc-defg-hij",
            meeting_url="https://meet.google.com/abc-defg-hij",
            starts_at=start.isoformat(),
            ends_at=end.isoformat(),
            title="Client discovery",
            organizer="client@example.com",
            sender="client@example.com",
            status="pending_approval",
            approval_state="pending",
            source_uid="12",
            source_folder="INBOX",
            attendees=("mailtoprabhat72@gmail.com", "client@example.com"),
            calendar_uid="invite-uid@example.com",
            sequence=0,
            mailbox="contact@prabhat.online",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT,
                recurring_event_id TEXT, original_start_time TEXT, status TEXT,
                summary TEXT, starts_at TEXT, ends_at TEXT, timezone TEXT,
                organizer_email TEXT, attendees_json TEXT, meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            db.execute("INSERT INTO calendar_sync VALUES ('primary','token','2026-12-13T10:00:00+00:00')")
            db.execute("""INSERT INTO calendar_events VALUES
                ('primary:event-9','primary','event-9','invite-uid@example.com',NULL,NULL,
                 'confirmed','Client discovery',?,?, 'UTC','client@example.com','[]',
                 'https://meet.google.com/abc-defg-hij',?)""",
                (start.isoformat(), end.isoformat(), now.isoformat()))
            db.commit()
            db.close()
            attendance = AttendanceIntentStore(
                calendar_db_path=path, database_path=Path(tmp) / "attendance.sqlite3",
            )
            snapshot = build_dashboard_snapshot(
                mail_monitor=FakeMonitor(), meeting_registry=FakeRegistry((proposal,)),
                attendance_store=attendance, calendar_db_path=path,
            )
        self.assertEqual(snapshot["mail_proposals"][0]["calendar_match_status"], "matched_calendar")
        self.assertEqual(snapshot["mail_proposals"][0]["calendar_event_id"], "event-9")
        self.assertIn("mailtoprabhat72@gmail.com", snapshot["mail_proposals"][0]["attendees"])
        self.assertEqual(snapshot["upcoming"][0]["mail_sources"][0]["uid"], "12")
        self.assertEqual(snapshot["upcoming"][0]["mail_sources"][0]["folder"], "INBOX")

    def test_same_calendar_uid_with_different_time_is_not_matched(self):
        from datetime import datetime, timedelta, timezone
        from types import SimpleNamespace
        now = datetime.now(timezone.utc).replace(microsecond=0)
        start = now + timedelta(days=3)
        end = start + timedelta(minutes=45)
        proposal = SimpleNamespace(
            event_key="hostinger:inbox:uid-13", meeting_id="abc-defg-hij",
            meeting_url="https://meet.google.com/abc-defg-hij", starts_at=start.isoformat(),
            ends_at=end.isoformat(), title="Client discovery", organizer="client@example.com",
            sender="client@example.com", status="pending_approval", approval_state="pending",
            source_uid="13", source_folder="INBOX.Sent",
            attendees=("client@example.com",),
            calendar_uid="invite-uid@example.com", sequence=0,
            mailbox="contact@prabhat.online",
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT,
                recurring_event_id TEXT, original_start_time TEXT, status TEXT,
                summary TEXT, starts_at TEXT, ends_at TEXT, timezone TEXT,
                organizer_email TEXT, attendees_json TEXT, meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            different = start + timedelta(hours=1)
            db.execute("""INSERT INTO calendar_events VALUES
                ('primary:event-9','primary','event-9','invite-uid@example.com',NULL,NULL,
                 'confirmed','Client discovery',?,?, 'UTC','client@example.com','[]',
                 'https://meet.google.com/abc-defg-hij',?)""",
                (different.isoformat(), (different+timedelta(minutes=45)).isoformat(), now.isoformat()))
            db.commit()
            db.close()
            attendance = AttendanceIntentStore(
                calendar_db_path=path, database_path=Path(tmp) / "attendance.sqlite3",
            )
            snapshot = build_dashboard_snapshot(
                mail_monitor=FakeMonitor(), meeting_registry=FakeRegistry((proposal,)),
                attendance_store=attendance, calendar_db_path=path,
            )
        self.assertEqual(snapshot["mail_proposals"][0]["calendar_match_status"], "calendar_time_mismatch")
        self.assertIsNone(snapshot["mail_proposals"][0]["calendar_event_id"])
        self.assertIn("client@example.com", snapshot["mail_proposals"][0]["attendees"])



    def test_report_metadata_lists_only_private_docx_pdf_without_reading_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reports"
            root.mkdir(mode=0o700)
            docx = root / "founder-report.docx"
            pdf = root / "founder-report.pdf"
            txt = root / "notes.txt"
            docx.write_bytes(b"private-docx")
            pdf.write_bytes(b"private-pdf")
            txt.write_text("not a report", encoding="utf-8")
            docx.chmod(0o600)
            pdf.chmod(0o600)
            txt.chmod(0o600)
            records = list_report_metadata(root)
        self.assertEqual({item["name"] for item in records}, {"founder-report.docx", "founder-report.pdf"})
        self.assertTrue(all(item["private"] for item in records))
        self.assertTrue(all(item["size_bytes"] > 0 for item in records))


    def test_report_metadata_rejects_shared_report_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reports"
            root.mkdir(mode=0o755)
            root.chmod(0o755)
            report = root / "private.pdf"
            report.write_bytes(b"private")
            report.chmod(0o600)
            self.assertEqual(list_report_metadata(root), [])

    def test_private_report_resolver_rejects_shared_report_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reports"
            root.mkdir(mode=0o755)
            root.chmod(0o755)
            report = root / "private.pdf"
            report.write_bytes(b"private")
            report.chmod(0o600)
            self.assertIsNone(resolve_private_report(root, report.name))

    def test_private_report_resolver_accepts_only_private_basename_docx_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reports"
            root.mkdir(mode=0o700)
            report = root / "client report.pdf"
            report.write_bytes(b"private report")
            report.chmod(0o600)
            outside = Path(tmp) / "outside.pdf"
            outside.write_bytes(b"outside")
            outside.chmod(0o600)
            (root / "linked.pdf").symlink_to(outside)
            self.assertEqual(resolve_private_report(root, report.name), report.resolve())
            self.assertIsNone(resolve_private_report(root, "../outside.pdf"))
            self.assertIsNone(resolve_private_report(root, "linked.pdf"))
            self.assertIsNone(resolve_private_report(root, "notes.txt"))
            report.chmod(0o644)
            self.assertIsNone(resolve_private_report(root, report.name))

    def test_report_dashboard_has_download_link_and_safe_endpoint(self):
        self.assertIn('/api/reports/download?name=', _PAGE)
        import inspect
        source = inspect.getsource(LocalDashboardServer)
        self.assertIn('path == "/api/reports/download"', source)
        self.assertIn("resolve_private_report(", source)
        self.assertIn("O_NOFOLLOW", source)
        self.assertIn("Sec-Fetch-Site", source)
        self.assertIn("request_origin", source)

    def test_report_metadata_omits_symlinks_and_non_private_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "reports"
            root.mkdir(mode=0o700)
            secret = Path(tmp) / "outside.pdf"
            secret.write_bytes(b"outside")
            secret.chmod(0o600)
            link = root / "linked.pdf"
            link.symlink_to(secret)
            loose = root / "world-readable.pdf"
            loose.write_bytes(b"public")
            loose.chmod(0o644)
            self.assertEqual(list_report_metadata(root), [])

    def test_dashboard_wires_mail_view_and_mail_only_attendance_controls(self):
        self.assertIn('quantumFetch("/api/message?"', _PAGE)
        self.assertIn('data-view-mail="1"', _PAGE)
        self.assertIn('data-delegate-email-mode="WITH_FOUNDER"', _PAGE)
        self.assertIn("d.upcoming.filter(event=>!event.all_day&&event.delegation_allowed!==false)", _PAGE)
        self.assertIn('"/api/attendance/delegate-email"', _PAGE)
        self.assertIn('delegateEmail=event.target.closest("[data-delegate-email-mode]")', _PAGE)
        import inspect
        server_source = inspect.getsource(LocalDashboardServer)
        self.assertEqual(server_source.count('path == "/api/message"'), 1)
        self.assertIn('fetch_message(', server_source)
        self.assertIn('delegate_mail(', server_source)
        self.assertLess(_PAGE.index("const attendeeSummary="), _PAGE.index("const mailMeet="))
        self.assertIn('data-delegate-email-mode="ON_BEHALF"', _PAGE)
        self.assertIn('mailDelegatable=d.mail_proposals.filter(x=>x.calendar_match_status==="email_only_proposal")', _PAGE)


    def test_dashboard_exposes_manual_refresh_voice_and_meeting_lifecycle(self):
        self.assertIn('id="refresh-all"', _PAGE)
        self.assertIn('data-refresh-scope="mail"', _PAGE)
        self.assertIn('data-refresh-scope="calendar"', _PAGE)
        self.assertIn('id="voice-toggle"', _PAGE)
        self.assertIn('window.SpeechRecognition||window.webkitSpeechRecognition', _PAGE)
        self.assertIn('speechSynthesis.speak(utterance)', _PAGE)
        self.assertIn('Live meeting joining is not enabled in this dashboard', _PAGE)
        self.assertIn('/api/refresh', _PAGE)
        self.assertIn('setInterval(refresh,15000)', _PAGE)
        self.assertIn('/api/sync-status', _PAGE)
        import inspect
        self.assertIn('path == "/api/sync-status"', inspect.getsource(LocalDashboardServer))
        self.assertIn('id="ongoing-table"', _PAGE)
        self.assertIn('id="past-table"', _PAGE)
        self.assertIn('id="cancelled-table"', _PAGE)
        self.assertIn('id="attendance-summary"', _PAGE)

    def test_snapshot_classifies_past_ongoing_upcoming_and_cancelled_events(self):
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc).replace(microsecond=0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.sqlite3"
            db = sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT, recurring_event_id TEXT,
                original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT,
                ends_at TEXT, timezone TEXT, organizer_email TEXT, attendees_json TEXT,
                meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            db.execute("INSERT INTO calendar_sync VALUES ('primary','token',?)",(now.isoformat(),))
            records = [
                ("past", "confirmed", now-timedelta(days=2), now-timedelta(days=2)+timedelta(minutes=30)),
                ("ongoing", "confirmed", now-timedelta(minutes=10), now+timedelta(minutes=20)),
                ("upcoming", "confirmed", now+timedelta(days=1), now+timedelta(days=1,minutes=30)),
                ("cancelled", "cancelled", now+timedelta(days=2), now+timedelta(days=2,minutes=30)),
            ]
            for event_id,status,start,end in records:
                db.execute("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(
                    "primary:"+event_id,"primary",event_id,event_id+"@example.com",None,None,status,
                    event_id,start.isoformat(),end.isoformat(),"UTC","organizer@example.com","[]",None,now.isoformat()))
            db.commit();db.close()
            attendance=AttendanceIntentStore(calendar_db_path=path,database_path=Path(tmp)/"attendance.sqlite3")
            snapshot=build_dashboard_snapshot(mail_monitor=FakeMonitor(),meeting_registry=FakeRegistry(),
                attendance_store=attendance,calendar_db_path=path)
        self.assertEqual([x["event_id"] for x in snapshot["upcoming"]],["upcoming"])
        self.assertTrue(snapshot["upcoming"][0]["delegation_allowed"])
        self.assertEqual([x["event_id"] for x in snapshot["ongoing"]],["ongoing"])
        self.assertEqual([x["event_id"] for x in snapshot["past"]],["past"])
        self.assertEqual([x["event_id"] for x in snapshot["cancelled"]],["cancelled"])
        self.assertEqual(snapshot["ongoing"][0]["priority"],"P0")
        self.assertEqual(snapshot["upcoming"][0]["priority"],"P1")
        self.assertEqual(snapshot["past"][0]["priority"],"P4")


    def test_dashboard_sync_service_runs_selected_sources_and_serializes_refresh(self):
        from types import SimpleNamespace
        class SyncMonitor(FakeMonitor):
            def scan_until_caught_up(self, *, mailbox, max_scans):
                return SimpleNamespace(scans=max_scans - 1, messages_scanned=7, meeting_candidates=2, backlog=False)
        with tempfile.TemporaryDirectory() as tmp:
            server=LocalDashboardServer(mail_monitor=SyncMonitor(),calendar_db_path=Path(tmp)/"calendar.sqlite3",
                reports_dir=Path(tmp)/"reports",mailbox="contact@prabhat.online")
            result=server._sync_sources("mail")
            self.assertEqual(result["mail"]["status"],"ok")
            self.assertEqual(result["mail"]["messages_scanned"],7)
            self.assertEqual(result["mail"]["scans"],2)
            self.assertNotIn("calendar",result)
            server._sync_lock.acquire()
            try:
                busy=server._sync_sources("mail")
            finally:
                server._sync_lock.release()
        self.assertIn("busy",busy)

    def test_dashboard_mail_refresh_reports_unfinished_backfill_as_partial(self):
        from types import SimpleNamespace
        class BacklogMonitor(FakeMonitor):
            def scan_until_caught_up(self, *, mailbox, max_scans):
                return SimpleNamespace(scans=max_scans, messages_scanned=3000,
                    meeting_candidates=1, backlog=True)
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=BacklogMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            sources = server._sync_sources("mail")
        self.assertEqual(sources["mail"]["status"], "partial")
        self.assertTrue(sources["mail"]["backlog"])
        self.assertIn("quantum-ai mail catch-up", sources["mail"]["message"])
        self.assertEqual(server._sync_status["status"], "partial")

    def test_dashboard_background_sync_interval_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=LocalDashboardServer(mail_monitor=FakeMonitor(),calendar_db_path=Path(tmp)/"calendar.sqlite3",
                reports_dir=Path(tmp)/"reports",port=8766)
            self.assertGreaterEqual(server.sync_interval_seconds,60)
            self.assertLessEqual(server.sync_interval_seconds,3600)
            import inspect
            self.assertIn("_background_sync_loop",inspect.getsource(LocalDashboardServer))
            self.assertIn("threading.Thread",inspect.getsource(LocalDashboardServer))


    def test_cancelled_calendar_event_without_start_time_is_retained(self):
        from datetime import datetime, timezone
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"calendar.sqlite3"
            db=sqlite3.connect(path)
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT, calendar_id TEXT, event_id TEXT, calendar_uid TEXT, recurring_event_id TEXT,
                original_start_time TEXT, status TEXT, summary TEXT, starts_at TEXT,
                ends_at TEXT, timezone TEXT, organizer_email TEXT, attendees_json TEXT,
                meet_url TEXT, updated TEXT)""")
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT, sync_token TEXT, updated_at TEXT)""")
            now=datetime.now(timezone.utc).isoformat()
            db.execute("INSERT INTO calendar_sync VALUES ('primary','token',?)",(now,))
            db.execute("INSERT INTO calendar_events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(
                "primary:cancelled-1","primary","cancelled-1",None,None,None,"cancelled",
                "Cancelled without dates",None,None,None,None,"[]",None,now))
            db.commit();db.close()
            attendance=AttendanceIntentStore(calendar_db_path=path,database_path=Path(tmp)/"attendance.sqlite3")
            snapshot=build_dashboard_snapshot(mail_monitor=FakeMonitor(),meeting_registry=FakeRegistry(),
                attendance_store=attendance,calendar_db_path=path)
        self.assertEqual(len(snapshot["cancelled"]),1)
        self.assertEqual(snapshot["cancelled"][0]["lifecycle"],"cancelled")




    def test_dashboard_calendar_refresh_uses_keyring_vault_without_shell_secrets(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            provider = SimpleNamespace(verify_identity=lambda: {"email": "mailtoprabhat72@gmail.com"},
                                       access_token=lambda: "test-access-token")
            result = SimpleNamespace(events_seen=4, active_events=3, cancelled_events=1)
            with (
                patch.dict("os.environ", {}, clear=True),
                patch("quantum_ai.google_oauth.GoogleTokenProvider.from_vault", return_value=provider) as vault,
                patch("quantum_ai.google_calendar.GoogleCalendarSync") as sync,
            ):
                sync.return_value.sync.return_value = result
                sources = server._sync_sources("calendar")
            vault.assert_called_once_with()
            sync.assert_called_once()
        self.assertEqual(sources["calendar"], {
            "status": "ok", "events_seen": 4, "active_events": 3, "cancelled_events": 1,
        })

    def test_dashboard_mail_refresh_surfaces_sanitized_adapter_error(self):
        from quantum_ai.mail_intelligence import MailIntelligenceError
        class BrokenMonitor(FakeMonitor):
            def scan_until_caught_up(self, *, mailbox, max_scans):
                raise MailIntelligenceError("Mailbox credentials are not configured.")
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=BrokenMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            sources = server._sync_sources("mail")
        self.assertEqual(sources["mail"]["status"], "blocked")
        self.assertEqual(sources["mail"]["code"], "MailIntelligenceError")
        self.assertEqual(sources["mail"]["message"], "Mailbox credentials are not configured.")

    def test_dashboard_mail_refresh_does_not_expose_untrusted_exception_text(self):
        class BrokenMonitor(FakeMonitor):
            def scan_until_caught_up(self, *, mailbox, max_scans):
                raise RuntimeError("password=do-not-leak")
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=BrokenMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            sources = server._sync_sources("mail")
        self.assertEqual(sources["mail"]["status"], "blocked")
        self.assertNotIn("do-not-leak", sources["mail"]["message"])


    def test_snapshot_preserves_mail_store_failure_as_redacted_health_error(self):
        class BrokenMonitor:
            def dashboard_snapshot(self, *, mailbox, limit):
                raise RuntimeError("password=must-not-leak")
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = build_dashboard_snapshot(
                mail_monitor=BrokenMonitor(), meeting_registry=FakeRegistry(),
                attendance_store=AttendanceIntentStore(
                    calendar_db_path=Path(tmp) / "calendar.sqlite3",
                    database_path=Path(tmp) / "attendance.sqlite3",
                ),
                calendar_db_path=Path(tmp) / "calendar.sqlite3",
            )
        self.assertEqual(snapshot["mail"]["state"]["status"], "failed")
        self.assertEqual(snapshot["mail"]["error"]["code"], "RuntimeError")
        self.assertIn("redacted logs", snapshot["mail"]["error"]["message"])
        self.assertNotIn("must-not-leak", json.dumps(snapshot["mail"]))

    def test_snapshot_exposes_only_sanitized_mail_adapter_error(self):
        from quantum_ai.mail_intelligence import MailIntelligenceError
        class BrokenMonitor:
            def dashboard_snapshot(self, *, mailbox, limit):
                raise MailIntelligenceError("Mailbox credentials are not configured.")
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = build_dashboard_snapshot(
                mail_monitor=BrokenMonitor(), meeting_registry=FakeRegistry(),
                attendance_store=AttendanceIntentStore(
                    calendar_db_path=Path(tmp) / "calendar.sqlite3",
                    database_path=Path(tmp) / "attendance.sqlite3",
                ),
                calendar_db_path=Path(tmp) / "calendar.sqlite3",
            )
        self.assertEqual(snapshot["mail"]["error"]["message"], "Mailbox credentials are not configured.")
        self.assertEqual(snapshot["mail"]["state"]["error_code"], "MailIntelligenceError")



    def test_calendar_refresh_exposes_sanitized_oauth_setup_guidance_and_partial_status(self):
        from unittest.mock import patch
        from quantum_ai.google_oauth import GoogleOAuthError
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            with patch("quantum_ai.google_oauth.GoogleTokenProvider.from_vault",
                       side_effect=GoogleOAuthError(
                           "Google account is not connected; run quantum-ai google auth-login."
                       )):
                sources = server._sync_sources("calendar")
        self.assertEqual(sources["calendar"]["status"], "blocked")
        self.assertEqual(sources["calendar"]["code"], "GoogleOAuthError")
        self.assertIn("quantum-ai google auth-login", sources["calendar"]["message"])
        self.assertEqual(server._sync_status["status"], "partial")

    def test_calendar_refresh_redacts_untrusted_exception_text(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            with patch("quantum_ai.google_oauth.GoogleTokenProvider.from_vault",
                       side_effect=ValueError("client_secret=do-not-leak")):
                sources = server._sync_sources("calendar")
        self.assertEqual(sources["calendar"]["status"], "blocked")
        self.assertNotIn("do-not-leak", sources["calendar"]["message"])
        self.assertEqual(server._sync_status["status"], "partial")


    def test_dashboard_exposes_integration_setup_without_secret_echo(self):
        for marker in (
            'data-tab="integrations"', 'id="hostinger-form"', 'id="hostinger-password"',
            'id="google-form"', 'id="google-client-secret"', '/api/integrations/status',
            '/api/integrations/hostinger/connect', '/api/integrations/google/connect',
            'saved only in the macOS Keychain',
        ):
            self.assertIn(marker, _PAGE)

    def test_integration_status_contains_only_non_secret_metadata(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports", mailbox="ops@example.com",
            )
            server._mail_connect_status = {"status": "backfill_pending", "messages_scanned": 50}
            server._google_connect_status = {"status": "connected", "connected": True}
            with patch("quantum_ai.mail_intelligence.mailbox_settings_from_vault",
                       return_value={"mailbox": "ops@example.com", "username": "ops-user"}), \
                 patch("quantum_ai.mail_intelligence.mailbox_credential_is_configured", return_value=True), \
                 patch("quantum_ai.google_oauth.google_connection_status",
                       return_value={"connected": True, "email": "mailtoprabhat72@gmail.com"}):
                status = server._integration_status()
        self.assertEqual(status["mail"]["mailbox"], "ops@example.com")
        self.assertEqual(status["mail"]["username"], "ops-user")
        self.assertTrue(status["mail"]["credential_saved"])
        self.assertEqual(status["mail"]["status"], "backfill_pending")
        self.assertTrue(status["google_calendar"]["connected"])
        rendered = json.dumps(status)
        for secret_field in ("password", "client_secret", "access_token", "refresh_token"):
            self.assertNotIn(secret_field, rendered)

    def test_integration_status_cache_avoids_repeated_keychain_reads_and_returns_copies(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            with patch("quantum_ai.mail_intelligence.mailbox_settings_from_vault",
                       return_value={"mailbox": "ops@example.com", "username": "ops-user"}) as settings:
                with patch("quantum_ai.mail_intelligence.mailbox_credential_is_configured", return_value=True) as credential:
                    with patch("quantum_ai.google_oauth.google_connection_status",
                               return_value={"connected": True, "email": "founder@example.com"}) as google:
                        server = LocalDashboardServer(
                            mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                            reports_dir=Path(tmp) / "reports", mailbox="ops@example.com",
                        )
                        first = server._integration_status()
                        first["mail"]["mailbox"] = "mutated-by-caller"
                        second = server._integration_status()
                        self.assertEqual(second["mail"]["mailbox"], "ops@example.com")
                        settings.assert_called_once()
                        credential.assert_called_once()
                        google.assert_called_once()
                        server._invalidate_integration_status_cache()
                        server._integration_status()
                        self.assertEqual(settings.call_count, 2)
                        self.assertEqual(credential.call_count, 2)
                        self.assertEqual(google.call_count, 2)

    def test_integration_status_serializes_concurrent_cache_misses(self):
        import threading
        import time
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports", mailbox="ops@example.com",
            )
            entered = threading.Event()
            release = threading.Event()
            calls = {"settings": 0, "credential": 0, "google": 0}

            def settings():
                calls["settings"] += 1
                entered.set()
                if not release.wait(timeout=2):
                    raise RuntimeError("test did not release the first cache miss")
                return {"mailbox": "ops@example.com", "username": "ops-user"}

            def credential(_mailbox):
                calls["credential"] += 1
                return True

            def google():
                calls["google"] += 1
                return {"connected": True, "email": "founder@example.com"}

            results = []
            errors = []

            def read_status():
                try:
                    results.append(server._integration_status())
                except Exception as exc:
                    errors.append(exc)

            with patch("quantum_ai.mail_intelligence.mailbox_settings_from_vault", side_effect=settings), \
                 patch("quantum_ai.mail_intelligence.mailbox_credential_is_configured", side_effect=credential), \
                 patch("quantum_ai.google_oauth.google_connection_status", side_effect=google):
                first = threading.Thread(target=read_status)
                second = threading.Thread(target=read_status)
                first.start()
                self.assertTrue(entered.wait(timeout=2), "first cache miss did not reach Keychain lookup")
                second.start()
                time.sleep(0.05)
                release.set()
                first.join(timeout=2)
                second.join(timeout=2)

            self.assertFalse(first.is_alive())
            self.assertFalse(second.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(len(results), 2)
            self.assertEqual(calls, {"settings": 1, "credential": 1, "google": 1})

    def test_google_connection_status_reads_keyring_but_never_returns_tokens(self):
        import json
        from unittest.mock import patch
        from quantum_ai.google_oauth import SERVICE, ACCOUNT, EXPECTED_GOOGLE_EMAIL, google_connection_status
        record = {
            "client_id": "desktop.apps.googleusercontent.com", "client_secret": "secret-value",
            "access_token": "access-value", "refresh_token": "refresh-value",
            "email": EXPECTED_GOOGLE_EMAIL, "sub": "google-subject",
        }
        with patch("quantum_ai.google_oauth._secure_vault"), \
             patch("keyring.get_password", return_value=json.dumps(record)):
            status = google_connection_status()
        self.assertTrue(status["connected"])
        self.assertEqual(status["email"], EXPECTED_GOOGLE_EMAIL)
        self.assertNotIn("client_secret", json.dumps(status))
        self.assertNotIn("access-value", json.dumps(status))
        self.assertNotIn("refresh-value", json.dumps(status))


    def test_hostinger_dashboard_connection_check_reports_successful_read_only_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports", mailbox="contact@prabhat.online",
            )
            self.assertTrue(server._integration_connect_lock.acquire(blocking=False))
            server._run_hostinger_connection_check()
        self.assertEqual(server._mail_connect_status["status"], "connected")
        self.assertNotIn("password", json.dumps(server._mail_connect_status))

    def test_hostinger_dashboard_connection_check_exposes_partial_backfill(self):
        from types import SimpleNamespace
        class PartialMonitor(FakeMonitor):
            def scan_until_caught_up(self, *, mailbox, max_scans):
                return SimpleNamespace(scans=max_scans, messages_scanned=3000,
                    meeting_candidates=2, backlog=True)
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=PartialMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            self.assertTrue(server._integration_connect_lock.acquire(blocking=False))
            server._run_hostinger_connection_check()
        self.assertEqual(server._mail_connect_status["status"], "backfill_pending")
        self.assertTrue(server._mail_connect_status["backlog"])

    def test_google_dashboard_connection_runs_identity_and_calendar_sync(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            server._sync_sources = lambda scope: {"calendar": {"status": "ok", "events_seen": 4}}
            provider = SimpleNamespace(
                login=lambda timeout_seconds: "verified",
                verify_identity=lambda: {"email": "mailtoprabhat72@gmail.com"},
            )
            self.assertTrue(server._google_connect_lock.acquire(blocking=False))
            with patch("quantum_ai.google_oauth.GoogleTokenProvider", return_value=provider):
                server._run_google_connection("desktop-client-id.apps.googleusercontent.com", "client-secret")
        self.assertEqual(server._google_connect_status["status"], "connected")
        self.assertEqual(server._google_connect_status["events_seen"], 4)
        self.assertNotIn("client-secret", json.dumps(server._google_connect_status))

    def test_google_dashboard_connection_fails_closed_on_oauth_error(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            server = LocalDashboardServer(
                mail_monitor=FakeMonitor(), calendar_db_path=Path(tmp) / "calendar.sqlite3",
                reports_dir=Path(tmp) / "reports",
            )
            self.assertTrue(server._google_connect_lock.acquire(blocking=False))
            with patch("quantum_ai.google_oauth.GoogleTokenProvider", side_effect=RuntimeError("client_secret=private")):
                server._run_google_connection("desktop-client-id.apps.googleusercontent.com", "client-secret")
        self.assertEqual(server._google_connect_status["status"], "failed")
        self.assertNotIn("private", json.dumps(server._google_connect_status))



class DashboardNativeAuthorizationTests(unittest.TestCase):
    def _server(self, tmp, verifier=None):
        return LocalDashboardServer(
            mail_monitor=FakeMonitor(),
            calendar_db_path=Path(tmp) / "calendar.sqlite3",
            reports_dir=Path(tmp) / "reports",
            authorization_verifier=verifier,
        )

    def test_protected_dashboard_request_fails_closed_without_native_broker(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = self._server(tmp)
            self.assertFalse(server._request_is_authorized(
                method="GET", target="/api/snapshot", body=b"", authorization="",
            ))
            self.assertFalse(server._request_is_authorized(
                method="POST", target="/api/attendance/delegate",
                body=b'{"event_id":"event","mode":"WITH_FOUNDER"}', authorization="",
            ))

    def test_dashboard_authorization_accepts_one_exact_request_and_rejects_replay(self):
        import time
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        from quantum_ai.dashboard_auth import (
            DashboardRequestVerifier, canonical_request_bytes, encode_authorization_envelope,
        )

        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        verifier = DashboardRequestVerifier(public_key)
        body = b'{"scope":"mail"}'
        target = "/api/refresh?source=dashboard-test"
        issued_at = int(time.time())
        nonce = bytes.fromhex("00112233445566778899aabbccddeeff")
        signature = private_key.sign(canonical_request_bytes(
            "POST", target, body, issued_at, nonce,
        ))
        authorization = encode_authorization_envelope(
            issued_at=issued_at, nonce=nonce, signature=signature,
        )
        with tempfile.TemporaryDirectory() as tmp:
            server = self._server(tmp, verifier)
            args = dict(
                method="POST", target=target, body=body, authorization=authorization,
            )
            self.assertTrue(server._request_is_authorized(**args))
            self.assertFalse(server._request_is_authorized(**args))

    def test_dashboard_authorization_rejects_request_body_or_query_changes(self):
        import time
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        from quantum_ai.dashboard_auth import (
            DashboardRequestVerifier, canonical_request_bytes, encode_authorization_envelope,
        )

        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        body = b'{"scope":"mail"}'
        target = "/api/refresh?source=dashboard-test"
        issued_at = int(time.time())
        nonce = bytes.fromhex("10112233445566778899aabbccddeeff")
        signature = private_key.sign(canonical_request_bytes(
            "POST", target, body, issued_at, nonce,
        ))
        authorization = encode_authorization_envelope(
            issued_at=issued_at, nonce=nonce, signature=signature,
        )
        with tempfile.TemporaryDirectory() as tmp:
            server = self._server(tmp, DashboardRequestVerifier(public_key))
            self.assertFalse(server._request_is_authorized(
                method="POST", target=target, body=b'{"scope":"all"}',
                authorization=authorization,
            ))
            self.assertFalse(server._request_is_authorized(
                method="POST", target="/api/refresh?source=other", body=body,
                authorization=authorization,
            ))


    def test_real_loopback_http_routes_deny_direct_get_and_post_before_data_or_side_effects(self):
        import http.client
        import threading
        import time
        from unittest.mock import Mock, patch
        from quantum_ai.dashboard_auth import DashboardRequestVerifier

        with tempfile.TemporaryDirectory() as tmp:
            server = self._server(tmp, DashboardRequestVerifier(bytes(32)))
            server.port = 0
            delegate = Mock(return_value={"status": "delegated"})
            server.attendance_store.delegate = delegate
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            with patch("quantum_ai.dashboard.build_dashboard_snapshot",
                       side_effect=AssertionError("snapshot must not execute before authorization")):
                thread.start()
                try:
                    deadline = time.monotonic() + 5
                    while not hasattr(server, "_http_server") and time.monotonic() < deadline:
                        time.sleep(0.01)
                    self.assertTrue(hasattr(server, "_http_server"), "loopback server did not start")
                    port = server.port
                    self.assertGreaterEqual(port, 1024)

                    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
                    connection.request(
                        "GET", "/api/snapshot",
                        headers={"Host": f"127.0.0.1:{port}"},
                    )
                    get_response = connection.getresponse()
                    get_response.read()
                    self.assertEqual(get_response.status, 403)

                    body = b'{"event_id":"unapproved-event","mode":"WITH_FOUNDER"}'
                    connection.request(
                        "POST", "/api/attendance/delegate", body=body,
                        headers={
                            "Host": f"127.0.0.1:{port}",
                            "Origin": f"http://127.0.0.1:{port}",
                            "Content-Type": "application/json",
                            "Content-Length": str(len(body)),
                        },
                    )
                    post_response = connection.getresponse()
                    post_response.read()
                    self.assertEqual(post_response.status, 403)
                    connection.close()
                    delegate.assert_not_called()
                finally:
                    if hasattr(server, "_http_server"):
                        server._http_server.shutdown()
                        server._http_server.server_close()
                    thread.join(timeout=3)
                    self.assertFalse(thread.is_alive(), "loopback dashboard server failed to stop")

    def test_native_authorization_route_inventory_matches_dashboard_dispatch(self):
        import inspect
        from quantum_ai.dashboard_auth import PROTECTED_ROUTES

        source = inspect.getsource(LocalDashboardServer.serve_forever)
        for method, routes in PROTECTED_ROUTES.items():
            for route in routes:
                with self.subTest(method=method, route=route):
                    self.assertIn(route, source)



if __name__ == "__main__":
    unittest.main()
