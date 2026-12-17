import json
import unittest
import urllib.error
from urllib.parse import parse_qs, urlsplit

from quantum_ai.google_calendar_event import fetch_google_calendar_event


class Response:
    def __init__(self, value):
        self.raw = json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, limit=-1):
        return self.raw[:limit]


class FreshCalendarEventTests(unittest.TestCase):
    def event(self, **overrides):
        value = {
            "id": "event-123",
            "status": "confirmed",
            "summary": "Founder-approved meeting",
            "start": {"dateTime": "2026-12-17T10:00:00Z"},
            "end": {"dateTime": "2026-12-17T11:00:00Z"},
            "hangoutLink": "https://meet.google.com/abc-defg-hij",
            "updated": "2026-12-17T09:00:00Z",
        }
        value.update(overrides)
        return value

    def test_fetches_exact_event_from_calendar_api(self):
        seen = []

        def opener(request, timeout):
            seen.append(request)
            return Response(self.event())

        event = fetch_google_calendar_event(
            lambda: "synthetic-token", calendar_id="primary",
            event_id="event-123", opener=opener,
        )
        self.assertEqual(event["event_id"], "event-123")
        self.assertEqual(event["status"], "confirmed")
        self.assertEqual(seen[0].get_method(), "GET")
        self.assertEqual(seen[0].get_header("Authorization"), "Bearer synthetic-token")
        parsed = urlsplit(seen[0].full_url)
        self.assertEqual(parsed.path, "/calendar/v3/calendars/primary/events/event-123")
        fields = parse_qs(parsed.query)["fields"][0]
        self.assertIn("status", fields)
        self.assertIn("conferenceData", fields)
        self.assertNotIn("attendees", fields)

    def test_returns_cancellation_from_live_calendar(self):
        event = fetch_google_calendar_event(
            lambda: "token", calendar_id="primary", event_id="event-123",
            opener=lambda request, timeout: Response(self.event(status="cancelled")),
        )
        self.assertEqual(event["status"], "cancelled")

    def test_rejects_mismatched_event_id(self):
        with self.assertRaisesRegex(RuntimeError, "different or invalid"):
            fetch_google_calendar_event(
                lambda: "token", calendar_id="primary", event_id="event-123",
                opener=lambda request, timeout: Response(self.event(id="other-event")),
            )

    def test_reports_deleted_event_as_blocked(self):
        def opener(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 404, "not found", {}, None)

        with self.assertRaisesRegex(RuntimeError, "no longer exists"):
            fetch_google_calendar_event(
                lambda: "token", calendar_id="primary",
                event_id="event-123", opener=opener,
            )

    def test_rejects_missing_token(self):
        with self.assertRaisesRegex(RuntimeError, "access token"):
            fetch_google_calendar_event(
                lambda: "", calendar_id="primary", event_id="event-123",
                opener=lambda request, timeout: Response(self.event()),
            )


    def test_rejects_missing_live_event_status(self):
        payload = self.event()
        payload.pop("status")
        with self.assertRaisesRegex(RuntimeError, "omitted or returned an unsupported event status"):
            fetch_google_calendar_event(
                lambda: "token", calendar_id="primary", event_id="event-123",
                opener=lambda request, timeout: Response(payload),
            )



if __name__ == "__main__":
    unittest.main()
