"""Read-only incremental Google Calendar synchronization."""
from __future__ import annotations

import json
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

API_ROOT = "https://www.googleapis.com/calendar/v3"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_PAGES = 100
MEET_URL = re.compile(r"^https://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}(?:[?#].*)?$", re.I)


class GoogleCalendarError(RuntimeError):
    def __init__(self, message: str, *, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class CalendarSyncResult:
    events_seen: int
    active_events: int
    cancelled_events: int
    full_sync: bool


def _date_time(value):
    if not isinstance(value, dict):
        return None, None
    raw = value.get("dateTime") or value.get("date")
    zone = value.get("timeZone")
    return (raw if isinstance(raw, str) else None,
            zone if isinstance(zone, str) else None)


def _parse_event(raw):
    event_id = raw.get("id")
    if not isinstance(event_id, str) or not event_id or len(event_id) > 512:
        return None
    start, zone = _date_time(raw.get("start"))
    end, end_zone = _date_time(raw.get("end"))
    organizer = raw.get("organizer")
    organizer_email = organizer.get("email") if isinstance(organizer, dict) else None
    attendees = []
    for item in (raw.get("attendees") or [])[:500]:
        if isinstance(item, dict) and isinstance(item.get("email"), str):
            status = item.get("responseStatus", "needsAction")
            attendees.append((item["email"].casefold()[:254], str(status)[:32]))
    meet_url = None
    conference = raw.get("conferenceData")
    points = conference.get("entryPoints", []) if isinstance(conference, dict) else []
    for point in points if isinstance(points, list) else []:
        if isinstance(point, dict) and point.get("entryPointType") == "video":
            uri = point.get("uri")
            if isinstance(uri, str) and MEET_URL.fullmatch(uri):
                meet_url = uri.split("?", 1)[0].split("#", 1)[0]
                break
    if not meet_url:
        uri = raw.get("hangoutLink")
        if isinstance(uri, str) and MEET_URL.fullmatch(uri):
            meet_url = uri.split("?", 1)[0].split("#", 1)[0]
    original = raw.get("originalStartTime")
    original_start = None
    if isinstance(original, dict):
        original_start = original.get("dateTime") or original.get("date")
    return {
        "event_id": event_id,
        "calendar_uid": raw.get("iCalUID")[:512] if isinstance(raw.get("iCalUID"), str) else None,
        "recurring_event_id": raw.get("recurringEventId"),
        "original_start_time": original_start,
        "status": raw.get("status", "confirmed"),
        "summary": raw.get("summary", "")[:500] if isinstance(raw.get("summary", ""), str) else "",
        "starts_at": start, "ends_at": end, "timezone": zone or end_zone,
        "organizer_email": organizer_email.casefold() if isinstance(organizer_email, str) else None,
        "attendees_json": json.dumps(attendees),
        "meet_url": meet_url,
        "updated": raw.get("updated"),
    }


class GoogleCalendarSync:
    """Persist bounded event metadata and sync tokens; never mutates Calendar or joins meetings."""

    def __init__(self, token_provider: Callable[[], str], *, database_path=None,
                 opener=urllib.request.urlopen, timeout=20):
        if not callable(token_provider):
            raise ValueError("A Google access-token provider is required.")
        if not 1 <= timeout <= 60:
            raise ValueError("timeout must be between 1 and 60 seconds.")
        self.token_provider, self.opener, self.timeout = token_provider, opener, timeout
        if database_path is None:
            from .storage import data_path
            database_path = data_path("calendar.sqlite3")
        self.database_path = Path(database_path).expanduser()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS calendar_sync (
                calendar_id TEXT PRIMARY KEY, sync_token TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("""CREATE TABLE IF NOT EXISTS calendar_events (
                event_key TEXT PRIMARY KEY, calendar_id TEXT NOT NULL, event_id TEXT NOT NULL,
                calendar_uid TEXT, recurring_event_id TEXT, original_start_time TEXT, status TEXT NOT NULL,
                summary TEXT NOT NULL, starts_at TEXT, ends_at TEXT, timezone TEXT,
                organizer_email TEXT, attendees_json TEXT NOT NULL, meet_url TEXT, updated TEXT)""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(calendar_events)").fetchall()}
            if "calendar_uid" not in columns:
                db.execute("ALTER TABLE calendar_events ADD COLUMN calendar_uid TEXT")
        try:
            self.database_path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=10)
        try:
            yield db
            db.commit()
        finally:
            db.close()

    def _saved_token(self, calendar_id):
        with self._connect() as db:
            row = db.execute("SELECT sync_token FROM calendar_sync WHERE calendar_id=?", (calendar_id,)).fetchone()
        return row[0] if row else None

    def _get_page(self, calendar_id, params):
        token = self.token_provider()
        if not isinstance(token, str) or not token.strip() or len(token) > 16384:
            raise GoogleCalendarError("Google access token is unavailable.")
        url = API_ROOT + "/calendars/" + urllib.parse.quote(calendar_id, safe="") + "/events?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + token, "Accept": "application/json",
        }, method="GET")
        try:
            with self.opener(request, timeout=self.timeout) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise GoogleCalendarError("Google Calendar response exceeded the size limit.")
            payload = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            exc.close()
            raise GoogleCalendarError("Google Calendar API request failed (HTTP %d)." % exc.code,
                                      status_code=exc.code) from None
        except GoogleCalendarError:
            raise
        except Exception as exc:
            raise GoogleCalendarError("Google Calendar API unavailable (%s)." % type(exc).__name__) from None
        if not isinstance(payload, dict):
            raise GoogleCalendarError("Google Calendar returned an invalid response.")
        return payload

    def sync(self, calendar_id="primary"):
        if not isinstance(calendar_id, str) or not calendar_id or len(calendar_id) > 512:
            raise ValueError("A valid Calendar ID is required.")
        sync_token = self._saved_token(calendar_id)
        full_sync = sync_token is None
        for attempt in range(2):
            params = {
                "maxResults": "2500", "showDeleted": "true", "singleEvents": "true",
                "fields": "items(id,iCalUID,status,summary,start,end,organizer(email),attendees(email,responseStatus),conferenceData(entryPoints(entryPointType,uri)),hangoutLink,recurringEventId,originalStartTime,updated),nextPageToken,nextSyncToken",
            }
            if sync_token:
                params["syncToken"] = sync_token
            events, page_token, seen_pages = [], None, set()
            final_token = None
            try:
                for _ in range(MAX_PAGES):
                    if page_token:
                        params["pageToken"] = page_token
                    page = self._get_page(calendar_id, params)
                    batch = page.get("items", [])
                    if not isinstance(batch, list):
                        raise GoogleCalendarError("Google Calendar event list has an invalid shape.")
                    events.extend(item for item in (_parse_event(x) for x in batch if isinstance(x, dict)) if item)
                    next_page = page.get("nextPageToken")
                    if next_page is None:
                        final_token = page.get("nextSyncToken")
                        break
                    if not isinstance(next_page, str) or not next_page or next_page in seen_pages:
                        raise GoogleCalendarError("Google Calendar returned an invalid or repeated page token.")
                    seen_pages.add(next_page)
                    page_token = next_page
                else:
                    raise GoogleCalendarError("Google Calendar pagination exceeded the configured page bound.")
            except GoogleCalendarError as exc:
                if exc.status_code == 410 and sync_token and attempt == 0:
                    sync_token, full_sync = None, True
                    continue
                raise
            if not isinstance(final_token, str) or not final_token:
                raise GoogleCalendarError("Google Calendar did not return a sync token.")
            try:
                with self._connect() as db:
                    for event in events:
                        key = calendar_id + ":" + event["event_id"]
                        db.execute("""INSERT INTO calendar_events
                            (event_key,calendar_id,event_id,calendar_uid,recurring_event_id,
                             original_start_time,status,summary,starts_at,ends_at,timezone,
                             organizer_email,attendees_json,meet_url,updated)
                            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                            ON CONFLICT(event_key) DO UPDATE SET
                            calendar_uid=excluded.calendar_uid,
                            recurring_event_id=excluded.recurring_event_id,
                            original_start_time=excluded.original_start_time,status=excluded.status,
                            summary=excluded.summary,starts_at=excluded.starts_at,ends_at=excluded.ends_at,
                            timezone=excluded.timezone,organizer_email=excluded.organizer_email,
                            attendees_json=excluded.attendees_json,meet_url=excluded.meet_url,updated=excluded.updated""",
                            (key, calendar_id, event["event_id"], event["calendar_uid"],
                             event["recurring_event_id"], event["original_start_time"],
                             event["status"], event["summary"], event["starts_at"],
                             event["ends_at"], event["timezone"], event["organizer_email"],
                             event["attendees_json"], event["meet_url"], event["updated"]))
                    db.execute("""INSERT INTO calendar_sync(calendar_id,sync_token) VALUES (?,?)
                        ON CONFLICT(calendar_id) DO UPDATE SET sync_token=excluded.sync_token,
                        updated_at=CURRENT_TIMESTAMP""", (calendar_id, final_token))
            except sqlite3.Error as exc:
                raise GoogleCalendarError("Local Calendar registry update failed (%s)." % type(exc).__name__) from None
            active = sum(event["status"] != "cancelled" for event in events)
            return CalendarSyncResult(len(events), active, len(events) - active, full_sync)
        raise GoogleCalendarError("Calendar synchronization could not recover from an expired sync token.")


@dataclass(frozen=True, slots=True)
class CalendarSyncResult:
    events_seen: int
    active_events: int
    cancelled_events: int
    full_sync: bool
