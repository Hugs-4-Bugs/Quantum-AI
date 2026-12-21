"""Email-driven, founder-approved Google Meet invitation registry.

Only bounded metadata is persisted. Email content is untrusted and never causes
an automatic join: every event requires explicit founder approval.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


_MEET_URL = re.compile(r"https://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}(?:\?[^\s<>\"']*)?", re.I)
_ISO_START = re.compile(r"(?im)^\s*(?:meeting\s+start|starts?\s+at|start\s+time)\s*:\s*(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2}))\s*$")
_BOOKING_DATE = re.compile(
    r"(?i)^\s*(?:📅\s*)?New Meeting:\s*.+?\s*[—-]\s*(\d{4}-\d{2}-\d{2})\s*$"
)
_BOOKING_DATETIME = re.compile(
    r"(?i)Date\s*&\s*Time\s*[:：]\s*"
    r"(?:[A-Za-z]+,?\s+)?([A-Za-z]+\s+\d{1,2},\s+\d{4})\s+at\s+"
    r"(\d{1,2}:\d{2}\s*[AP]M)"
)
_BOOKING_TIMEZONE = re.compile(r"(?im)\bTimezone\s*[:：]\s*([A-Za-z0-9_+./-]+)")
_BOOKING_DURATION = re.compile(r"(?im)\bDuration\s*[:：]\s*(\d{1,3})\s+minutes?\b")
_BOOKING_ID = re.compile(r"(?im)\bMeeting\s+ID\s*[:：]\s*([A-Za-z0-9_-]{1,120})\b")



class MeetingInvitationError(ValueError):
    """Invalid or incomplete meeting invitation metadata."""


@dataclass(frozen=True, slots=True)
class MeetingInvitation:
    event_key: str
    calendar_uid: str
    sequence: int
    meeting_url: str
    meeting_id: str
    starts_at: str | None
    ends_at: str | None
    title: str
    organizer: str
    sender: str
    mailbox: str
    source_uid: str
    cancelled: bool = False
    source_folder: str = "INBOX"
    attendees: tuple[str, ...] = ()

    @property
    def needs_review(self) -> bool:
        return not self.starts_at


@dataclass(frozen=True, slots=True)
class StoredMeeting:
    event_key: str
    meeting_id: str
    meeting_url: str
    starts_at: str | None
    ends_at: str | None
    title: str
    organizer: str
    sender: str
    status: str
    approval_state: str
    source_uid: str
    calendar_uid: str = ""
    sequence: int = 0
    mailbox: str = ""
    source_folder: str = "INBOX"
    attendees: tuple[str, ...] = ()


def _clean_url(value: str) -> str:
    value = value.replace("&amp;", "&").strip().rstrip(".,);]}>")
    parts = urlsplit(value)
    if parts.scheme != "https" or parts.hostname != "meet.google.com" or parts.username or parts.password:
        raise MeetingInvitationError("Only canonical HTTPS Google Meet URLs are accepted.")
    code = parts.path.strip("/")
    if not re.fullmatch(r"[a-z]{3}-[a-z]{4}-[a-z]{3}", code, re.I):
        raise MeetingInvitationError("Google Meet URL does not contain a valid meeting code.")
    return f"https://meet.google.com/{code}"


def _meet_url(text: str) -> str:
    for match in _MEET_URL.findall(text or ""):
        try:
            return _clean_url(match)
        except MeetingInvitationError:
            continue
    raise MeetingInvitationError("No valid Google Meet URL was found in the invitation.")


def _unescape_ical(value: str) -> str:
    return (value.replace(r"\n", "\n").replace(r"\,", ",")
            .replace(r"\;", ";").replace(r"\\", "\\"))


def _ical_events(text: str) -> list[dict[str, object]]:
    unfolded: list[str] = []
    for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.startswith((" ", "\t")) and unfolded:
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line)
    events: list[dict[str, object]] = []
    current = None
    for line in unfolded:
        upper = line.upper()
        if upper == "BEGIN:VEVENT":
            current = {}
            continue
        if upper == "END:VEVENT":
            if current is not None:
                events.append(current)
            current = None
            continue
        if current is None or ":" not in line:
            continue
        left, value = line.split(":", 1)
        parts = left.split(";")
        name = parts[0].upper()
        params: dict[str, str] = {}
        for item in parts[1:]:
            if "=" in item:
                key, val = item.split("=", 1)
                params[key.upper()] = val.strip('"')
        if name == "ATTENDEE":
            current.setdefault("_ATTENDEES", []).append((value, params))
        else:
            current[name] = (value, params)
    return events


def _ical_datetime(raw: str, params: dict[str, str]) -> datetime:
    value = raw.strip()
    if value.endswith("Z"):
        try:
            return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            raise MeetingInvitationError("Calendar event contains an invalid UTC date-time.") from None
    if "T" not in value:
        raise MeetingInvitationError("All-day calendar events are not meeting start times.")
    fmt = "%Y%m%dT%H%M%S" if len(value) == 15 else "%Y%m%dT%H%M"
    try:
        parsed = datetime.strptime(value, fmt)
    except ValueError:
        raise MeetingInvitationError("Calendar event contains an invalid date-time.") from None
    tzid = params.get("TZID")
    if not tzid:
        raise MeetingInvitationError("Calendar event time has no timezone; founder review is required.")
    try:
        return parsed.replace(tzinfo=ZoneInfo(tzid))
    except ZoneInfoNotFoundError:
        raise MeetingInvitationError("Calendar event uses an unknown timezone.") from None


def _event_value(event: dict, key: str, default: str = "") -> tuple[str, dict[str, str]]:
    return event.get(key, (default, {}))


def _event_attendees(event: dict) -> tuple[str, ...]:
    values = []
    for raw, _params in event.get("_ATTENDEES", []):
        address = _unescape_ical(str(raw)).strip()
        if address.casefold().startswith("mailto:"):
            address = address[7:]
        if "@" in address:
            values.append(address.casefold()[:254])
    return tuple(dict.fromkeys(values))[:200]


def _message_attendees(message) -> tuple[str, ...]:
    values = []
    for address in getattr(message, "recipients", ()) or ():
        if isinstance(address, str) and "@" in address:
            values.append(address.casefold()[:254])
    return tuple(dict.fromkeys(values))[:200]


def _booking_datetime(subject: str, body: str) -> tuple[datetime | None, datetime | None, str]:
    """Parse structured QuantumAI booking fields without inferring from mail receipt time."""
    subject_match = _BOOKING_DATE.match(subject or "")
    datetime_match = _BOOKING_DATETIME.search(body or "")
    timezone_match = _BOOKING_TIMEZONE.search(body or "")
    duration_match = _BOOKING_DURATION.search(body or "")
    booking_id_match = _BOOKING_ID.search(body or "")
    booking_id = booking_id_match.group(1) if booking_id_match else ""
    if not (subject_match and datetime_match and timezone_match):
        return None, None, booking_id
    date_text, time_text = datetime_match.groups()
    try:
        parsed_date = datetime.strptime(date_text, "%B %d, %Y").date()
        if parsed_date.isoformat() != subject_match.group(1):
            return None, None, booking_id
        local_naive = datetime.strptime(f"{date_text} {time_text}", "%B %d, %Y %I:%M %p")
        zone = ZoneInfo(timezone_match.group(1))
        start = local_naive.replace(tzinfo=zone)
        duration = int(duration_match.group(1)) if duration_match else 60
        if not 1 <= duration <= 240:
            return None, None, booking_id
        return start, start + timedelta(minutes=duration), booking_id
    except (ValueError, OverflowError, ZoneInfoNotFoundError):
        return None, None, booking_id


def extract_meeting_invitations(message, mailbox: str) -> tuple[MeetingInvitation, ...]:
    """Extract VEVENT invitations and explicit ISO-8601 plain-text meeting times."""
    if not mailbox or "@" not in mailbox:
        raise ValueError("A valid mailbox address is required.")
    calendar_texts = [a.extracted_text for a in getattr(message, "attachments", ())
                      if a.extracted_text and (a.filename.lower().endswith(".ics")
                      or a.content_type.lower() == "text/calendar")]
    body = getattr(message, "body_text", "") or ""
    events = [event for text in calendar_texts for event in _ical_events(text)]
    output: list[MeetingInvitation] = []
    sender = str(getattr(message, "sender", ""))[:254]
    source_uid = str(getattr(message, "uid", ""))[:128]
    subject = str(getattr(message, "subject", ""))[:500]

    if events:
        for event in events:
            raw_uid, _ = _event_value(event, "UID")
            if not raw_uid.strip():
                continue
            uid = _unescape_ical(raw_uid).strip()[:500]
            raw_url, _ = _event_value(event, "URL")
            raw_desc, _ = _event_value(event, "DESCRIPTION")
            search_text = "\n".join((raw_url, _unescape_ical(raw_desc), body))
            cancelled = _event_value(event, "STATUS")[0].strip().upper() == "CANCELLED"
            try:
                meeting_url = _clean_url(raw_url) if raw_url else _meet_url(search_text)
            except MeetingInvitationError:
                if not cancelled:
                    continue
                meeting_url = ""
            meeting_id = urlsplit(meeting_url).path.strip("/") if meeting_url else ""
            start_raw, start_params = _event_value(event, "DTSTART")
            end_raw, end_params = _event_value(event, "DTEND")
            try:
                start = _ical_datetime(start_raw, start_params) if start_raw else None
                end = _ical_datetime(end_raw, end_params) if end_raw else None
            except MeetingInvitationError:
                start = end = None
            if start and end and end <= start:
                start = end = None
            raw_sequence, _ = _event_value(event, "SEQUENCE", "0")
            try:
                sequence = max(0, int(raw_sequence))
            except ValueError:
                sequence = 0
            raw_status, _ = _event_value(event, "STATUS")
            raw_title, _ = _event_value(event, "SUMMARY", subject)
            raw_org, _ = _event_value(event, "ORGANIZER")
            organizer = _unescape_ical(raw_org).removeprefix("mailto:")[:254]
            key = hashlib.sha256((mailbox.casefold() + "\0" + uid).encode()).hexdigest()
            output.append(MeetingInvitation(
                key, uid, sequence, meeting_url, meeting_id,
                start.isoformat() if start else None, end.isoformat() if end else None,
                _unescape_ical(raw_title)[:500] or subject, organizer, sender,
                mailbox.casefold(), source_uid, cancelled,
                str(getattr(message, "folder", "INBOX"))[:255],
                tuple(dict.fromkeys(_event_attendees(event) + _message_attendees(message)))[:200],
            ))
        return tuple(output)

    try:
        meeting_url = _meet_url(body)
    except MeetingInvitationError:
        return ()
    match = _ISO_START.search(body)
    start = None
    if match:
        raw = match.group(1).replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(raw)
            if parsed.tzinfo is not None and parsed.utcoffset() is not None:
                start = parsed
        except ValueError:
            pass
    booking_start, booking_end, booking_id = _booking_datetime(subject, body)
    if booking_start is not None:
        start = booking_start
    end_value = booking_end.isoformat() if booking_end else None
    meeting_id = urlsplit(meeting_url).path.strip("/")
    key_material = "\0".join((
        mailbox.casefold(), booking_id or meeting_id,
        start.isoformat() if start else "",
    ))
    key = hashlib.sha256(key_material.encode()).hexdigest()
    output.append(MeetingInvitation(
        key, booking_id, 0, meeting_url, meeting_id,
        start.isoformat() if start else None, end_value, subject, "", sender,
        mailbox.casefold(), source_uid, False,
        str(getattr(message, "folder", "INBOX"))[:255],
        _message_attendees(message),
    ))
    return tuple(output)




def _canonical_utc(value: str | None) -> str | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise MeetingInvitationError("Meeting times must include an explicit timezone.")
    return parsed.astimezone(timezone.utc).isoformat()

class MeetingRegistry:
    """Small local SQLite registry with idempotent calendar updates and approval gates."""

    def __init__(self, path: str | Path | None = None) -> None:
        if path is None:
            from .storage import data_path
            path = data_path("meetings.sqlite3")
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS meetings (
                    event_key TEXT PRIMARY KEY,
                    calendar_uid TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    meeting_id TEXT NOT NULL,
                    meeting_url TEXT NOT NULL,
                    starts_at TEXT,
                    ends_at TEXT,
                    title TEXT NOT NULL,
                    organizer TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    mailbox TEXT NOT NULL,
                    source_uid TEXT NOT NULL,
                    source_folder TEXT NOT NULL DEFAULT 'INBOX',
                    attendees_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL,
                    approval_state TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(meetings)").fetchall()}
            if "source_folder" not in columns:
                db.execute("ALTER TABLE meetings ADD COLUMN source_folder TEXT NOT NULL DEFAULT 'INBOX'")
            if "attendees_json" not in columns:
                db.execute("ALTER TABLE meetings ADD COLUMN attendees_json TEXT NOT NULL DEFAULT '[]'")
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def upsert(self, invitation: MeetingInvitation) -> str:
        now = datetime.now(timezone.utc).isoformat()
        starts_at = _canonical_utc(invitation.starts_at)
        ends_at = _canonical_utc(invitation.ends_at)
        with self._connect() as db:
            old = db.execute("SELECT * FROM meetings WHERE event_key=?", (invitation.event_key,)).fetchone()
            if old and invitation.sequence < old["sequence"]:
                return "stale"
            changed = bool(old and (old["meeting_url"] != invitation.meeting_url
                         or old["starts_at"] != starts_at
                         or old["ends_at"] != ends_at))
            if invitation.cancelled:
                status, approval = "cancelled", "revoked"
            elif not invitation.starts_at:
                status, approval = "needs_review", "pending"
            elif changed or not old:
                status, approval = "pending_approval", "pending"
            else:
                status, approval = old["status"], old["approval_state"]
            meeting_id = invitation.meeting_id or (old["meeting_id"] if old else "")
            meeting_url = invitation.meeting_url or (old["meeting_url"] if old else "")
            starts_at = starts_at or (old["starts_at"] if old else None)
            ends_at = ends_at or (old["ends_at"] if old else None)
            title = invitation.title or (old["title"] if old else "")
            organizer = invitation.organizer or (old["organizer"] if old else "")
            sender = invitation.sender or (old["sender"] if old else "")
            db.execute("""
                INSERT INTO meetings
                    (event_key,calendar_uid,sequence,meeting_id,meeting_url,starts_at,ends_at,
                     title,organizer,sender,mailbox,source_uid,source_folder,attendees_json,
                     status,approval_state,updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(event_key) DO UPDATE SET
                    calendar_uid=excluded.calendar_uid, sequence=excluded.sequence,
                    meeting_id=excluded.meeting_id, meeting_url=excluded.meeting_url,
                    starts_at=excluded.starts_at, ends_at=excluded.ends_at,
                    title=excluded.title, organizer=excluded.organizer, sender=excluded.sender,
                    mailbox=excluded.mailbox, source_uid=excluded.source_uid,
                    source_folder=excluded.source_folder,
                    attendees_json=excluded.attendees_json,
                    status=excluded.status, approval_state=excluded.approval_state,
                    updated_at=excluded.updated_at
            """, (invitation.event_key, invitation.calendar_uid, invitation.sequence,
                  meeting_id, meeting_url, starts_at,
                  ends_at, title, organizer, sender,
                  invitation.mailbox, invitation.source_uid,
                  invitation.source_folder,
                  json.dumps(invitation.attendees or (json.loads(old["attendees_json"] or "[]") if old else ())),
                  status, approval, now))
        return status

    def approve(self, event_key: str, *, now: datetime | None = None) -> None:
        with self._connect() as db:
            row = db.execute("SELECT starts_at,status FROM meetings WHERE event_key=?", (event_key,)).fetchone()
            if not row:
                raise KeyError("Meeting record was not found.")
            if row["status"] not in {"pending_approval", "approved"} or not row["starts_at"]:
                raise MeetingInvitationError("Only a pending, scheduled meeting can be approved.")
            start = datetime.fromisoformat(row["starts_at"].replace("Z", "+00:00"))
            approval_time = now or datetime.now(timezone.utc)
            if approval_time.tzinfo is None or approval_time.utcoffset() is None:
                raise ValueError("Approval time must be timezone-aware.")
            if start < approval_time.astimezone(timezone.utc) - timedelta(minutes=10):
                raise MeetingInvitationError("This meeting has already passed its attendance window.")
            db.execute("UPDATE meetings SET status='approved', approval_state='approved', updated_at=? WHERE event_key=?",
                       (datetime.now(timezone.utc).isoformat(), event_key))

    def list(self) -> tuple[StoredMeeting, ...]:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM meetings ORDER BY starts_at IS NULL, starts_at").fetchall()
        return tuple(StoredMeeting(
            r["event_key"], r["meeting_id"], r["meeting_url"], r["starts_at"], r["ends_at"],
            r["title"], r["organizer"], r["sender"], r["status"], r["approval_state"], r["source_uid"],
            r["calendar_uid"], r["sequence"], r["mailbox"], r["source_folder"],
            tuple(json.loads(r["attendees_json"] or "[]"))
        ) for r in rows)

    def upcoming(
        self, now: datetime | None = None,
    ) -> tuple[tuple[StoredMeeting, ...], tuple[StoredMeeting, ...], int]:
        """Partition records into future scheduled events, time-review candidates, and hidden history.

        All comparisons use timezone-aware instants. Events without a reliable
        timezone-aware start are never labelled upcoming or made schedulable.
        """
        now = now or datetime.now().astimezone()
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Upcoming-meeting reference time must be timezone-aware.")
        now_utc = now.astimezone(timezone.utc)
        upcoming: list[StoredMeeting] = []
        needs_review: list[StoredMeeting] = []
        records = self.list()
        terminal = {"completed", "failed", "cancelled"}
        for item in records:
            if item.status in terminal:
                continue
            if not item.starts_at:
                needs_review.append(item)
                continue
            try:
                start = datetime.fromisoformat(item.starts_at.replace("Z", "+00:00"))
            except ValueError:
                needs_review.append(item)
                continue
            if start.tzinfo is None or start.utcoffset() is None:
                needs_review.append(item)
                continue
            if item.status in {"pending_approval", "approved"}:
                if start.astimezone(timezone.utc) > now_utc:
                    upcoming.append(item)
                # Known scheduled events whose start has passed are historical,
                # not "needs review" and not part of the upcoming view.
                continue
            needs_review.append(item)
        upcoming.sort(key=lambda item: datetime.fromisoformat(
            item.starts_at.replace("Z", "+00:00")
        ).astimezone(timezone.utc))
        needs_review.sort(key=lambda item: (item.starts_at is None, item.starts_at or "", item.title.casefold()))
        hidden_history = len(records) - len(upcoming) - len(needs_review)
        return tuple(upcoming), tuple(needs_review), hidden_history

    def claim_due(self, now: datetime | None = None, grace_minutes: int = 10) -> StoredMeeting | None:
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Scheduler clock must be timezone-aware.")
        now = now.astimezone(timezone.utc)
        lower = (now - timedelta(minutes=grace_minutes)).isoformat()
        upper = now.isoformat()
        with self._connect() as db:
            row = db.execute("""
                SELECT * FROM meetings
                WHERE status='approved' AND approval_state='approved'
                  AND starts_at IS NOT NULL AND starts_at>=? AND starts_at<=?
                ORDER BY starts_at LIMIT 1
            """, (lower, upper)).fetchone()
            if not row:
                return None
            updated = db.execute("""
                UPDATE meetings SET status='running', updated_at=?
                WHERE event_key=? AND status='approved' AND approval_state='approved'
            """, (now.isoformat(), row["event_key"]))
            if updated.rowcount != 1:
                return None
        return StoredMeeting(
            row["event_key"], row["meeting_id"], row["meeting_url"], row["starts_at"], row["ends_at"],
            row["title"], row["organizer"], row["sender"], "running", row["approval_state"], row["source_uid"],
            row["calendar_uid"], row["sequence"], row["mailbox"], row["source_folder"],
            tuple(json.loads(row["attendees_json"] or "[]"))
        )

    def set_status(self, event_key: str, status: str) -> None:
        if status not in {"completed", "failed", "cancelled"}:
            raise ValueError("Unsupported terminal meeting status.")
        with self._connect() as db:
            db.execute("UPDATE meetings SET status=?, updated_at=? WHERE event_key=?",
                       (status, datetime.now(timezone.utc).isoformat(), event_key))
