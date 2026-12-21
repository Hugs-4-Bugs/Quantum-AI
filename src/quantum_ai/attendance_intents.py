"""Founder-selected, per-event attendance intents. No join side effects are performed here."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from .vexa import parse_google_meet_url, VexaError

AttendanceMode = Literal["WITH_FOUNDER", "ON_BEHALF"]
GOOGLE_JOIN_EMAIL = "mailtoprabhat72@gmail.com"
DEFAULT_MAILBOX = "contact@prabhat.online"
_BLOCKED_REASON = (
    "Queued only. Automatic join remains blocked until authenticated Vexa identity, "
    "Google meeting access, disclosure, consent and local runtime preflight are verified."
)


class AttendanceIntentError(ValueError):
    pass


class AttendanceIntentStore:
    """Record/revoke explicit founder attendance requests against exact Calendar events."""

    def __init__(self, *, calendar_db_path=None, database_path=None, meeting_registry_path=None):
        from .storage import data_path
        self.calendar_db_path = Path(
            calendar_db_path if calendar_db_path is not None else data_path("calendar.sqlite3")
        ).expanduser()
        self.meeting_registry_path = Path(
            meeting_registry_path if meeting_registry_path is not None else data_path("meetings.sqlite3")
        ).expanduser()
        self.database_path = Path(
            database_path if database_path is not None else data_path("attendance.sqlite3")
        ).expanduser()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS attendance_intents (
                event_id TEXT PRIMARY KEY, calendar_id TEXT NOT NULL, mode TEXT NOT NULL,
                title TEXT NOT NULL, starts_at TEXT NOT NULL, ends_at TEXT NOT NULL,
                meet_url TEXT NOT NULL, delegated_at TEXT NOT NULL, expires_at TEXT NOT NULL,
                status TEXT NOT NULL, blocker TEXT NOT NULL, updated_at TEXT NOT NULL
            )""")
        try:
            self.database_path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def _calendar_event(self, event_id: str, calendar_id: str):
        if not self.calendar_db_path.exists():
            raise AttendanceIntentError("Google Calendar has not been synchronized on this Mac.")
        try:
            db = sqlite3.connect(self.calendar_db_path, timeout=5)
            db.row_factory = sqlite3.Row
            try:
                row = db.execute(
                    "SELECT * FROM calendar_events WHERE calendar_id=? AND event_id=?",
                    (calendar_id, event_id),
                ).fetchone()
            finally:
                db.close()
        except sqlite3.Error:
            raise AttendanceIntentError("Google Calendar event registry is unavailable.") from None
        if not row:
            raise AttendanceIntentError("The selected event is not in the local Google Calendar index.")
        return dict(row)

    def _mail_event(self, event_key: str, mailbox: str) -> dict:
        if not self.meeting_registry_path.exists():
            raise AttendanceIntentError("The local mail meeting registry is unavailable.")
        try:
            db = sqlite3.connect(self.meeting_registry_path, timeout=5)
            db.row_factory = sqlite3.Row
            try:
                row = db.execute(
                    "SELECT * FROM meetings WHERE event_key=? AND mailbox=?",
                    (event_key, mailbox.casefold()),
                ).fetchone()
            finally:
                db.close()
        except sqlite3.Error:
            raise AttendanceIntentError("The local mail meeting registry is unavailable.") from None
        if not row:
            raise AttendanceIntentError("The selected mail invitation is no longer indexed.")
        try:
            attendees = json.loads(row["attendees_json"] or "[]")
        except (TypeError, ValueError, IndexError):
            attendees = []
        return {
            "status": "confirmed" if row["status"] in {"pending_approval", "approved"} else row["status"],
            "summary": row["title"],
            "starts_at": row["starts_at"],
            "ends_at": row["ends_at"],
            "meet_url": row["meeting_url"],
            "organizer_email": row["organizer"],
            "attendees_json": json.dumps(attendees),
            "source_folder": row["source_folder"] if "source_folder" in row.keys() else "INBOX",
            "source_uid": row["source_uid"],
            "calendar_uid": row["calendar_uid"],
        }

    def _validate_mail_calendar_consistency(self, event: dict,
                                            starts: datetime, ends: datetime) -> None:
        """Reject mail invitations that conflict with or duplicate a Calendar occurrence."""
        calendar_uid = event.get("calendar_uid")
        if not calendar_uid or not self.calendar_db_path.exists():
            return
        try:
            db = sqlite3.connect(self.calendar_db_path, timeout=5)
            try:
                columns = {row[1] for row in db.execute("PRAGMA table_info(calendar_events)").fetchall()}
                if "calendar_uid" not in columns:
                    raise AttendanceIntentError(
                        "Google Calendar index is using a legacy schema. Run Calendar sync before selecting mail-only invitations."
                    )
                rows = db.execute(
                    """SELECT event_id,starts_at,ends_at,status FROM calendar_events
                       WHERE calendar_uid=?""",
                    (calendar_uid,),
                ).fetchall()
            finally:
                db.close()
        except sqlite3.Error:
            raise AttendanceIntentError("Google Calendar could not be checked for a matching invitation.") from None
        if not rows:
            return
        active_rows = [row for row in rows if str(row[3]).casefold() != "cancelled"]
        if not active_rows:
            raise AttendanceIntentError(
                "Google Calendar marks this iCalendar UID as cancelled; review/reconfirm it in Calendar before delegation."
            )
        exact = []
        for row in active_rows:
            try:
                row_start = self._aware(row[1], "Calendar occurrence start")
                row_end = self._aware(row[2], "Calendar occurrence end")
            except AttendanceIntentError:
                continue
            if row_start == starts and row_end == ends:
                exact.append(row)
        if len(exact) == 1:
            raise AttendanceIntentError(
                "This e-mail invitation already matches a Google Calendar event. "
                "Use the Calendar entry in the Attendance Queue instead."
            )
        if len(exact) > 1:
            raise AttendanceIntentError(
                "This e-mail invitation matches multiple Calendar occurrences. Resolve the ambiguity first."
            )
        raise AttendanceIntentError(
            "This e-mail invitation shares an iCalendar UID with a different Calendar time. "
            "Resolve the reschedule/update before delegation."
        )

    def _intent_event(self, event_id: str, calendar_id: str) -> dict:
        if calendar_id.startswith("mailbox:"):
            mailbox = calendar_id[len("mailbox:"):]
            if not event_id.startswith("mail:"):
                raise AttendanceIntentError("The stored email attendance reference is invalid.")
            return self._mail_event(event_id[len("mail:"):], mailbox)
        return self._calendar_event(event_id, calendar_id)

    @staticmethod
    def _canonical_meet_url(value: str | None) -> str:
        if not value:
            raise AttendanceIntentError("The selected event has no validated Google Meet link.")
        try:
            return "https://meet.google.com/" + parse_google_meet_url(value).native_meeting_id
        except (VexaError, TypeError):
            raise AttendanceIntentError("The selected event has an invalid Google Meet link.") from None

    @staticmethod
    def _account_is_invited(event: dict) -> bool:
        organizer = event.get("organizer_email") or event.get("organizer") or ""
        if isinstance(organizer, str) and organizer.casefold() == GOOGLE_JOIN_EMAIL:
            return True
        raw = event.get("attendees_json", "[]")
        try:
            attendees = json.loads(raw) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            attendees = []
        for item in attendees if isinstance(attendees, list) else ():
            # Google Calendar responseStatus is authoritative for a Calendar
            # attendee: presence alone is not enough to treat a declined or
            # unanswered invitation as accepted.
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                if (isinstance(item[0], str) and item[0].casefold() == GOOGLE_JOIN_EMAIL
                        and str(item[1]).casefold() == "accepted"):
                    return True
            if isinstance(item, dict) and isinstance(item.get("email"), str):
                if (item["email"].casefold() == GOOGLE_JOIN_EMAIL
                        and str(item.get("responseStatus", "")).casefold() == "accepted"):
                    return True
        return False

    def _check_no_overlap(self, *, event_id: str, starts: datetime,
                          ends: datetime, current: datetime) -> None:
        with self._connect() as db:
            conflicts = db.execute("""SELECT event_id,calendar_id,starts_at,ends_at,meet_url,expires_at
                FROM attendance_intents
                WHERE status IN ('queued_blocked_preflight','queued_blocked_access')
                  AND event_id<>?""", (event_id,)).fetchall()
        for conflict in conflicts:
            try:
                if self._aware(conflict["expires_at"], "existing delegation expiry") < current:
                    continue
                old_event = self._intent_event(conflict["event_id"], conflict["calendar_id"])
                if old_event["status"] != "confirmed" or not old_event.get("starts_at") or not old_event.get("ends_at"):
                    continue
                conflict_start = self._aware(old_event["starts_at"], "existing event start")
                conflict_end = self._aware(old_event["ends_at"], "existing event end")
                old_link = self._canonical_meet_url(old_event.get("meet_url"))
                if (conflict_start.isoformat() != conflict["starts_at"]
                        or conflict_end.isoformat() != conflict["ends_at"]
                        or old_link != conflict["meet_url"]):
                    continue
            except AttendanceIntentError:
                continue
            if starts < conflict_end and ends > conflict_start:
                raise AttendanceIntentError(
                    "This meeting overlaps an already delegated meeting; concurrent attendance is disabled."
                )

    def _prepare_event(self, event: dict, current: datetime) -> tuple[datetime, datetime, str]:
        if event.get("status") != "confirmed":
            raise AttendanceIntentError("Only confirmed or explicitly selected timed invitations can be delegated.")
        canonical_url = self._canonical_meet_url(event.get("meet_url"))
        starts = self._aware(event["starts_at"], "start time") if event.get("starts_at") else None
        ends = self._aware(event["ends_at"], "end time") if event.get("ends_at") else None
        if starts is None or ends is None or ends <= starts:
            raise AttendanceIntentError("A timed event with a valid end time is required.")
        if starts <= current or starts - current > timedelta(days=365):
            raise AttendanceIntentError("Only a future event within the next year can be delegated.")
        if current + timedelta(minutes=5) >= starts:
            raise AttendanceIntentError("The meeting is too close to start for a safe new delegation.")
        return starts, ends, canonical_url

    def _save_intent(self, *, event_id: str, calendar_id: str, mode: str,
                     event: dict, current: datetime, starts: datetime,
                     ends: datetime, canonical_url: str) -> dict:
        mail_only = calendar_id.startswith("mailbox:")
        # ICS and message headers are untrusted mail content, not proof of
        # Google Meet admission. A mail-only proposal remains blocked until
        # it is independently represented by Calendar or supported membership.
        access_ok = not mail_only and self._account_is_invited(event)
        status = "queued_blocked_preflight" if access_ok else "queued_blocked_access"
        if mail_only:
            blocker = (
                "This meeting exists only in e-mail. ICS attendees and mail headers "
                "cannot prove Google Meet access. Add/accept the verified Google account "
                "in the real Calendar invitation or verify authorized meeting-space "
                "membership; Quantum-AI will not auto-invite or bypass the host."
            )
        elif access_ok:
            blocker = _BLOCKED_REASON
        else:
            blocker = (
                f"{GOOGLE_JOIN_EMAIL} is not listed as organizer or an accepted attendee. "
                "Accept the Calendar invitation or verify authorized meeting-space "
                "membership before any join; Quantum-AI will not auto-invite."
            )
        record = {
            "event_id": event_id, "calendar_id": calendar_id, "mode": mode,
            "title": str(event.get("summary") or "Meeting")[:500],
            "starts_at": starts.isoformat(), "ends_at": ends.isoformat(),
            "meet_url": canonical_url, "delegated_at": current.isoformat(),
            "expires_at": (ends + timedelta(minutes=15)).isoformat(),
            "status": status, "blocker": blocker, "updated_at": current.isoformat(),
        }
        with self._connect() as db:
            db.execute("""INSERT INTO attendance_intents VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(event_id) DO UPDATE SET calendar_id=excluded.calendar_id,
                mode=excluded.mode,title=excluded.title,starts_at=excluded.starts_at,
                ends_at=excluded.ends_at,meet_url=excluded.meet_url,
                delegated_at=excluded.delegated_at,expires_at=excluded.expires_at,
                status=excluded.status,blocker=excluded.blocker,updated_at=excluded.updated_at""",
                tuple(record[key] for key in (
                    "event_id", "calendar_id", "mode", "title", "starts_at", "ends_at",
                    "meet_url", "delegated_at", "expires_at", "status", "blocker", "updated_at",
                )))
        return record

    @staticmethod
    def _aware(value: str, field: str) -> datetime:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError):
            raise AttendanceIntentError("The Calendar event has an invalid " + field + ".") from None
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise AttendanceIntentError("The Calendar event " + field + " has no timezone.")
        return parsed.astimezone(timezone.utc)

    def delegate(self, event_id: str, mode: str, *, calendar_id="primary",
                 now: datetime | None = None) -> dict:
        if not isinstance(event_id, str) or not event_id or len(event_id) > 512:
            raise AttendanceIntentError("A valid exact Calendar event ID is required.")
        if mode not in {"WITH_FOUNDER", "ON_BEHALF"}:
            raise AttendanceIntentError("Attendance mode must be WITH_FOUNDER or ON_BEHALF.")
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None or current.utcoffset() is None:
            raise AttendanceIntentError("Delegation clock must be timezone-aware.")
        current = current.astimezone(timezone.utc)
        event = self._calendar_event(event_id, calendar_id)
        if event["status"] != "confirmed":
            raise AttendanceIntentError("Only confirmed Google Calendar events can be delegated.")
        starts, ends, canonical_url = self._prepare_event(event, current)
        self._check_no_overlap(event_id=event_id, starts=starts, ends=ends, current=current)
        return self._save_intent(
            event_id=event_id, calendar_id=calendar_id, mode=mode,
            event=event, current=current, starts=starts, ends=ends,
            canonical_url=canonical_url,
        )

    def delegate_mail(self, event_key: str, mode: str, *,
                      mailbox: str = DEFAULT_MAILBOX,
                      now: datetime | None = None) -> dict:
        if not isinstance(event_key, str) or not event_key or len(event_key) > 512:
            raise AttendanceIntentError("A valid exact mail invitation key is required.")
        if mode not in {"WITH_FOUNDER", "ON_BEHALF"}:
            raise AttendanceIntentError("Attendance mode must be WITH_FOUNDER or ON_BEHALF.")
        if not isinstance(mailbox, str) or mailbox.casefold() != DEFAULT_MAILBOX:
            raise AttendanceIntentError("Only the configured Hostinger client mailbox may provide mail event authority.")
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None or current.utcoffset() is None:
            raise AttendanceIntentError("Delegation clock must be timezone-aware.")
        current = current.astimezone(timezone.utc)
        event = self._mail_event(event_key, mailbox)
        starts, ends, canonical_url = self._prepare_event(event, current)
        self._validate_mail_calendar_consistency(event, starts, ends)
        intent_id = "mail:" + event_key
        intent_calendar = "mailbox:" + mailbox.casefold()
        self._check_no_overlap(event_id=intent_id, starts=starts, ends=ends, current=current)
        return self._save_intent(
            event_id=intent_id, calendar_id=intent_calendar, mode=mode,
            event=event, current=current, starts=starts, ends=ends,
            canonical_url=canonical_url,
        )

    def revoke(self, event_id: str, *, now: datetime | None = None) -> dict:
        if not isinstance(event_id, str) or not event_id or len(event_id) > 512:
            raise AttendanceIntentError("A valid Calendar event ID is required.")
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None or current.utcoffset() is None:
            raise AttendanceIntentError("Revocation time must be timezone-aware.")
        with self._connect() as db:
            row = db.execute("SELECT event_id,status FROM attendance_intents WHERE event_id=?",
                             (event_id,)).fetchone()
            if not row:
                raise AttendanceIntentError("No attendance delegation exists for this event.")
            if row["status"] == "revoked":
                return {"event_id": event_id, "status": "revoked"}
            db.execute("""UPDATE attendance_intents SET status='revoked',
                blocker='Founder revoked this event delegation.', updated_at=? WHERE event_id=?""",
                (current.astimezone(timezone.utc).isoformat(), event_id))
        return {"event_id": event_id, "status": "revoked"}

    def list(self) -> list[dict]:
        now = datetime.now(timezone.utc)
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM attendance_intents ORDER BY starts_at"
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            if item["status"] in {"queued_blocked_preflight", "queued_blocked_access"}:
                try:
                    expiry = self._aware(item["expires_at"], "delegation expiry")
                    if expiry < now:
                        item["status"] = "expired"
                        item["blocker"] = "The event attendance window has expired."
                    else:
                        event = self._intent_event(item["event_id"], item["calendar_id"])
                        if item["calendar_id"].startswith("mailbox:"):
                            self._validate_mail_calendar_consistency(
                                event,
                                self._aware(event["starts_at"], "mail event start"),
                                self._aware(event["ends_at"], "mail event end"),
                            )
                        if event["status"] != "confirmed":
                            item["status"] = "event_changed"
                            item["blocker"] = "The source event is no longer current; review it before delegating again."
                        else:
                            starts = self._aware(event["starts_at"], "event start") if event.get("starts_at") else None
                            ends = self._aware(event["ends_at"], "event end") if event.get("ends_at") else None
                            try:
                                canonical_link = self._canonical_meet_url(event.get("meet_url"))
                            except AttendanceIntentError:
                                canonical_link = None
                            if (starts is None or ends is None or starts.isoformat() != item["starts_at"]
                                    or ends.isoformat() != item["ends_at"] or canonical_link != item["meet_url"]):
                                item["status"] = "event_changed"
                                item["blocker"] = "The event time or Meet link changed; revoke and issue a fresh delegation."
                            elif item["calendar_id"].startswith("mailbox:"):
                                item["status"] = "queued_blocked_access"
                                item["blocker"] = (
                                    "This meeting is present only in e-mail. E-mail/ICS attendee "
                                    "metadata cannot prove Meet access; Calendar attendance or "
                                    "authorized meeting-space membership must be independently verified."
                                )
                            elif not self._account_is_invited(event):
                                item["status"] = "queued_blocked_access"
                                item["blocker"] = (
                                    f"{GOOGLE_JOIN_EMAIL} is not listed as organizer or an accepted attendee. "
                                    "Authorized meeting-space membership is not currently verified."
                                )
                            else:
                                item["status"] = "queued_blocked_preflight"
                                item["blocker"] = _BLOCKED_REASON
                except AttendanceIntentError:
                    item["status"] = "event_unavailable"
                    item["blocker"] = "The source event could not be revalidated. Joining is blocked."
            result.append(item)
        return result
