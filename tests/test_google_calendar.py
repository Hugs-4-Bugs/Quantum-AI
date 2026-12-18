import json
import tempfile
import unittest
import urllib.error
from pathlib import Path

from quantum_ai.google_calendar import GoogleCalendarSync, GoogleCalendarError


class Response:
    def __init__(self, value):
        self.body = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit=-1): return self.body[:limit]


class CalendarSyncTests(unittest.TestCase):
    def test_initial_sync_persists_event_and_sync_token(self):
        pages = [{"items": [{
            "id": "event-1", "iCalUID": "invite-uid@example.com", "status": "confirmed", "summary": "Client call",
            "start": {"dateTime": "2026-12-14T10:00:00+05:30", "timeZone": "Asia/Kolkata"},
            "end": {"dateTime": "2026-12-14T10:30:00+05:30"},
            "organizer": {"email": "mailtoprabhat72@gmail.com"},
            "attendees": [{"email": "client@example.com", "responseStatus": "accepted"}],
            "conferenceData": {"entryPoints": [{"entryPointType": "video", "uri": "https://meet.google.com/abc-defg-hij"}]},
        }], "nextSyncToken": "sync-1"}]
        requests = []
        def opener(request, timeout):
            requests.append(request)
            return Response(pages.pop(0))
        with tempfile.TemporaryDirectory() as tmp:
            client = GoogleCalendarSync(lambda: "token", database_path=Path(tmp) / "calendar.db", opener=opener)
            result = client.sync()
            self.assertTrue(result.full_sync)
            self.assertEqual(result.events_seen, 1)
            self.assertIn("singleEvents=true", requests[0].full_url)
            self.assertIn("iCalUID", requests[0].full_url)
            self.assertEqual(requests[0].get_method(), "GET")
            self.assertIsNone(requests[0].data)
            self.assertEqual(requests[0].get_header("Authorization"), "Bearer token")
            with client._connect() as db:
                row = db.execute("SELECT status,meet_url,attendees_json,calendar_uid FROM calendar_events").fetchone()
                self.assertEqual(row[0], "confirmed")
                self.assertEqual(row[1], "https://meet.google.com/abc-defg-hij")
                self.assertIn("client@example.com", row[2])
                self.assertEqual(row[3], "invite-uid@example.com")
            self.assertEqual(client._saved_token("primary"), "sync-1")

    def test_incremental_sync_uses_saved_token_and_records_cancellation(self):
        pages = [{"items": [{"id": "event-1", "status": "cancelled"}], "nextSyncToken": "sync-2"}]
        requests = []
        def opener(request, timeout):
            requests.append(request)
            return Response(pages.pop(0))
        with tempfile.TemporaryDirectory() as tmp:
            client = GoogleCalendarSync(lambda: "token", database_path=Path(tmp) / "calendar.db", opener=opener)
            with client._connect() as db:
                db.execute("INSERT INTO calendar_sync(calendar_id,sync_token) VALUES ('primary','sync-1')")
            result = client.sync()
            self.assertFalse(result.full_sync)
            self.assertEqual(requests[0].get_method(), "GET")
            self.assertIsNone(requests[0].data)
            self.assertIn("syncToken=sync-1", requests[0].full_url)
            with client._connect() as db:
                self.assertEqual(db.execute("SELECT status FROM calendar_events").fetchone()[0], "cancelled")

    def test_expired_sync_token_triggers_full_resync(self):
        calls = []
        def opener(request, timeout):
            calls.append(request.full_url)
            if len(calls) == 1:
                raise urllib.error.HTTPError(request.full_url, 410, "expired", {}, None)
            return Response({"items": [], "nextSyncToken": "fresh"})
        with tempfile.TemporaryDirectory() as tmp:
            client = GoogleCalendarSync(lambda: "token", database_path=Path(tmp) / "calendar.db", opener=opener)
            with client._connect() as db:
                db.execute("INSERT INTO calendar_sync(calendar_id,sync_token) VALUES ('primary','expired')")
            result = client.sync()
            self.assertTrue(result.full_sync)
            self.assertEqual(len(calls), 2)
            self.assertNotIn("syncToken=", calls[1])

    def test_rejects_bad_pagination_token(self):
        pages = [{"items": [], "nextPageToken": "same"}, {"items": [], "nextPageToken": "same"}]
        def opener(request, timeout): return Response(pages.pop(0))
        with tempfile.TemporaryDirectory() as tmp:
            client = GoogleCalendarSync(lambda: "token", database_path=Path(tmp) / "calendar.db", opener=opener)
            with self.assertRaises(GoogleCalendarError):
                client.sync()

    def test_rejects_bad_token_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = GoogleCalendarSync(lambda: "", database_path=Path(tmp) / "calendar.db")
            with self.assertRaises(GoogleCalendarError):
                client.sync()


    def test_existing_calendar_database_is_migrated_with_ical_uid_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "calendar.db"
            db = __import__("sqlite3").connect(path)
            db.execute("""CREATE TABLE calendar_sync (
                calendar_id TEXT PRIMARY KEY, sync_token TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("""CREATE TABLE calendar_events (
                event_key TEXT PRIMARY KEY, calendar_id TEXT NOT NULL, event_id TEXT NOT NULL,
                recurring_event_id TEXT, original_start_time TEXT, status TEXT NOT NULL,
                summary TEXT NOT NULL, starts_at TEXT, ends_at TEXT, timezone TEXT,
                organizer_email TEXT, attendees_json TEXT NOT NULL, meet_url TEXT, updated TEXT)""")
            db.commit()
            db.close()
            GoogleCalendarSync(lambda: "token", database_path=path)
            db = __import__("sqlite3").connect(path)
            columns = {row[1] for row in db.execute("PRAGMA table_info(calendar_events)")}
            db.close()
        self.assertIn("calendar_uid", columns)



if __name__ == "__main__":
    unittest.main()
