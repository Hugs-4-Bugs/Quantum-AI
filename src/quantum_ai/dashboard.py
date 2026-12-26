"""Loopback-only local Quantum-AI operations dashboard."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import stat
import threading
from urllib.parse import urlsplit

from .mailbox_monitor import HostingerMailboxMonitor
from .meeting_invitations import MeetingRegistry
from .mail_intelligence import mailbox_settings_from_vault
from .attendance_intents import AttendanceIntentStore, AttendanceIntentError


def _default_calendar_db() -> Path:
    from .storage import data_path
    return data_path("calendar.sqlite3")


def _default_reports_dir() -> Path:
    from .storage import reports_dir
    return reports_dir()


def list_report_metadata(directory: str | Path) -> list[dict]:
    """List owner-private report metadata; JSON is parsed only to validate and index review status."""
    import os
    import stat

    root = Path(directory).expanduser()
    try:
        if root.is_symlink():
            return []
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        root = root.resolve(strict=True)
        root_info = root.stat()
        if (
            not stat.S_ISDIR(root_info.st_mode)
            or stat.S_IMODE(root_info.st_mode) & 0o077
            or (hasattr(os, "getuid") and root_info.st_uid != os.getuid())
        ):
            return []
        records = []
        for item in root.iterdir():
            try:
                if item.is_symlink() or not item.is_file() or item.suffix.lower() not in {".docx", ".pdf", ".json"}:
                    continue
                resolved = item.resolve(strict=True)
                if resolved.parent != root:
                    continue
                info = item.stat()
                if info.st_mode & 0o077 or info.st_size > 1_000_000 and item.suffix.lower() == ".json":
                    continue
                record = {
                    "name": item.name,
                    "format": item.suffix[1:].lower(),
                    "size_bytes": info.st_size,
                    "modified_at": datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat(),
                    "path": str(resolved),
                    "private": True,
                    "reviewable": item.suffix.lower() == ".json",
                }
                if item.suffix.lower() == ".json":
                    from .report_export import report_from_dict
                    fd = os.open(resolved, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                    with os.fdopen(fd, "r", encoding="utf-8") as report_file:
                        opened = os.fstat(report_file.fileno())
                        if not stat.S_ISREG(opened.st_mode) or opened.st_mode & 0o077 or opened.st_size > 1_000_000:
                            continue
                        payload = json.load(report_file)
                    report = report_from_dict(payload)
                    record["meeting_title"] = report.meeting_title
                    record["review_status"] = report.review_status
                    record["evidence_count"] = len(report.evidence_register)
                records.append(record)
            except (OSError, RuntimeError, ValueError, TypeError):
                continue
        return sorted(records, key=lambda record: record["modified_at"], reverse=True)[:200]
    except (OSError, RuntimeError):
        return []



def resolve_private_report(directory: str | Path, name: str) -> Path | None:
    """Resolve one owner-private DOCX/PDF by basename; reject traversal and symlinks."""
    import os
    import stat

    if not isinstance(name, str) or not name or Path(name).name != name or name in {".", ".."}:
        return None
    if Path(name).suffix.lower() not in {".docx", ".pdf"}:
        return None
    root = Path(directory).expanduser()
    try:
        if root.is_symlink():
            return None
        root = root.resolve(strict=True)
        root_info = root.stat()
        if (
            not stat.S_ISDIR(root_info.st_mode)
            or stat.S_IMODE(root_info.st_mode) & 0o077
            or (hasattr(os, "getuid") and root_info.st_uid != os.getuid())
        ):
            return None
        candidate = root / name
        if candidate.is_symlink():
            return None
        resolved = candidate.resolve(strict=True)
        if resolved.parent != root:
            return None
        info = resolved.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            return None
        return resolved
    except (OSError, RuntimeError):
        return None


def resolve_private_json_report(directory: str | Path, name: str) -> Path | None:
    """Resolve one owner-private structured report by basename; reject traversal and symlinks."""
    import os
    import stat

    if not isinstance(name, str) or not name or Path(name).name != name or name in {".", ".."}:
        return None
    if Path(name).suffix.lower() != ".json":
        return None
    root = Path(directory).expanduser()
    try:
        if root.is_symlink():
            return None
        root = root.resolve(strict=True)
        root_info = root.stat()
        if (
            not stat.S_ISDIR(root_info.st_mode)
            or stat.S_IMODE(root_info.st_mode) & 0o077
            or (hasattr(os, "getuid") and root_info.st_uid != os.getuid())
        ):
            return None
        candidate = root / name
        if candidate.is_symlink():
            return None
        resolved = candidate.resolve(strict=True)
        if resolved.parent != root:
            return None
        info = resolved.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_size > 1_000_000:
            return None
        return resolved
    except (OSError, RuntimeError):
        return None


def load_private_report_json(directory: str | Path, name: str):
    """Read and validate one owner-private structured report without following links."""
    import os
    import stat
    from .report_export import ReportExportError, report_from_dict

    source = resolve_private_json_report(directory, name)
    if source is None:
        return None
    try:
        fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_mode & 0o077
                or (hasattr(os, "getuid") and info.st_uid != os.getuid())
                or info.st_size > 1_000_000
            ):
                return None
            raw = stream.read(1_000_001)
        if len(raw) > 1_000_000:
            return None
        payload = json.loads(raw.decode("utf-8"))
        report = report_from_dict(payload)
        return source, payload, report
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ReportExportError, TypeError, ValueError):
        return None


def _calendar_snapshot(path: Path) -> dict:
    if not path.exists():
        return {"connected": False, "events": [], "last_sync": None, "event_count": 0}
    try:
        db = sqlite3.connect(path, timeout=3)
        db.row_factory = sqlite3.Row
        try:
            event_count = db.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0]
            events = db.execute("""SELECT event_id,calendar_uid,recurring_event_id,original_start_time,
                status,summary,starts_at,ends_at,timezone,organizer_email,attendees_json,
                meet_url,updated FROM calendar_events
                ORDER BY julianday(starts_at) DESC, event_id LIMIT 2000""").fetchall()
            state = db.execute(
                "SELECT updated_at FROM calendar_sync WHERE calendar_id='primary'"
            ).fetchone()
            return {
                "connected": bool(state),
                "last_sync": state["updated_at"] if state else None,
                "event_count": event_count,
                "events": [{
                    "event_id": row["event_id"],
                    "calendar_uid": row["calendar_uid"],
                    "recurring_event_id": row["recurring_event_id"],
                    "original_start_time": row["original_start_time"],
                    "status": row["status"],
                    "summary": row["summary"],
                    "starts_at": row["starts_at"],
                    "ends_at": row["ends_at"],
                    "timezone": row["timezone"],
                    "organizer": row["organizer_email"],
                    "attendees": json.loads(row["attendees_json"]),
                    "meet_url": row["meet_url"],
                    "updated": row["updated"],
                } for row in events],
            }
        finally:
            db.close()
    except (sqlite3.Error, OSError, ValueError):
        return {"connected": False, "events": [], "last_sync": None, "error": "calendar_store_unavailable"}


def _default_audit_path() -> Path:
    configured = os.environ.get("QUANTUM_AUDIT_PATH", "").strip()
    return Path(configured).expanduser() if configured else (
        Path.home() / ".local/share/quantum-ai/audit.jsonl"
    )


def _audit_snapshot(path: str | Path | None = None, *, limit: int = 50) -> dict:
    target = Path(path or _default_audit_path()).expanduser()
    try:
        if target.is_symlink():
            return {"status": "unavailable", "event_count": 0, "events": [], "error": "audit_path_symlink"}
        if not target.exists():
            return {"status": "not_started", "event_count": 0, "events": [], "last_hash": None}
        info = target.stat()
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) & 0o077
            or (hasattr(os, "getuid") and info.st_uid != os.getuid())
        ):
            return {"status": "unavailable", "event_count": 0, "events": [], "error": "audit_file_not_private"}
        from .audit_ledger import AppendOnlyAuditLedger
        count, last_hash, events = AppendOnlyAuditLedger(target).read_recent(limit=limit)
        return {"status": "verified", "event_count": count, "last_hash": last_hash, "events": list(events)}
    except ValueError:
        return {"status": "unavailable", "event_count": 0, "events": [], "error": "audit_limit_invalid"}
    except Exception as exc:
        from .audit_ledger import AuditLedgerError
        if isinstance(exc, AuditLedgerError):
            return {"status": "failed", "event_count": 0, "events": [], "error": "audit_integrity_failed"}
        return {"status": "unavailable", "event_count": 0, "events": [], "error": "audit_file_unavailable"}


def build_dashboard_snapshot(*, mailbox="contact@prabhat.online",
                             mail_monitor=None, meeting_registry=None, attendance_store=None,
                             calendar_db_path=None, audit_path=None) -> dict:
    monitor = mail_monitor or HostingerMailboxMonitor()
    registry = meeting_registry or MeetingRegistry()
    intents = attendance_store or AttendanceIntentStore(calendar_db_path=calendar_db_path)
    try:
        mail = monitor.dashboard_snapshot(mailbox=mailbox, limit=500)
    except Exception as exc:
        # Preserve a visible, redacted health signal instead of making a failed
        # mailbox store look like a healthy empty inbox. Adapter errors are
        # explicitly sanitized; arbitrary connector exception text is not trusted.
        from .mail_intelligence import MailIntelligenceError
        error_code = type(exc).__name__[:80]
        error_message = (
            str(exc) if isinstance(exc, MailIntelligenceError)
            else "Mailbox snapshot unavailable; inspect local redacted logs."
        )
        mail = {
            "state": {"status": "failed", "error_code": error_code},
            "folders": [],
            "messages": [],
            "total_counts": {
                "messages": 0, "inbox": 0, "sent": 0, "meeting_candidates": 0,
            },
            "error": {"code": error_code, "message": error_message},
        }
    calendar = _calendar_snapshot(Path(calendar_db_path or _default_calendar_db()))
    meetings = [{
        "event_key": item.event_key,
        "calendar_uid": item.calendar_uid,
        "sequence": item.sequence,
        "mailbox": item.mailbox,
        "source_uid": item.source_uid,
        "source_folder": item.source_folder,
        "attendees": list(item.attendees),
        "meeting_id": item.meeting_id,
        "meeting_url": item.meeting_url,
        "starts_at": item.starts_at,
        "ends_at": item.ends_at,
        "title": item.title,
        "organizer": item.organizer,
        "sender": item.sender,
        "status": item.status,
        "approval_state": item.approval_state,
    } for item in registry.list()]
    attendance_intents = intents.list()
    audit = _audit_snapshot(audit_path, limit=50)
    pending_meeting_states = {"pending_approval", "needs_review", "approved", "running"}
    pending_attendance_states = {
        "queued_blocked_preflight", "queued_blocked_access", "event_changed", "event_unavailable",
    }
    pending_tasks = [{
        "task_type": "meeting",
        "event_key": item["event_key"],
        "title": item["title"] or item["meeting_id"] or "Untitled meeting",
        "status": item["status"],
        "starts_at": item["starts_at"],
        "blocker": (
            "Meeting is approved and awaiting its scheduled capture window."
            if item["status"] == "approved" else
            "Meeting capture is marked running."
            if item["status"] == "running" else
            "Founder review or approval is still required."
        ),
    } for item in meetings if item["status"] in pending_meeting_states]
    for item in attendance_intents:
        if item["status"] in pending_attendance_states:
            pending_tasks.append({
                "task_type": "attendance_intent",
                "event_key": item["event_id"],
                "title": item["title"],
                "status": item["status"],
                "starts_at": item["starts_at"],
                "blocker": item.get("blocker") or "Attendance preflight is pending.",
            })
    completed_tasks = [{
        "task_type": "meeting", "event_key": item["event_key"],
        "title": item["title"] or item["meeting_id"] or "Untitled meeting",
        "status": "completed", "starts_at": item["starts_at"], "blocker": "",
    } for item in meetings if item["status"] == "completed"]
    failed_tasks = [{
        "task_type": "meeting", "event_key": item["event_key"],
        "title": item["title"] or item["meeting_id"] or "Untitled meeting",
        "status": "failed", "starts_at": item["starts_at"],
        "blocker": "Meeting operation was recorded as failed.",
    } for item in meetings if item["status"] == "failed"]
    meeting_status_counts = {
        status: sum(1 for item in meetings if item["status"] == status)
        for status in {"pending_approval", "needs_review", "approved", "running", "completed", "failed", "cancelled"}
    }
    now = datetime.now(timezone.utc)
    upcoming, ongoing, past, cancelled = [], [], [], []
    for item in calendar["events"]:
        if item["status"] == "cancelled":
            item["lifecycle"] = "cancelled"; item["priority"] = "P4"
            cancelled.append(item)
            continue
        if not item["starts_at"]:
            continue
        try:
            # Google all-day events use date-only values and an exclusive end date.
            # Classify them against the event's local calendar date, not naive datetimes.
            start_raw = item["starts_at"]
            end_raw = item.get("ends_at") or start_raw
            if (len(start_raw) == 10 and len(end_raw) == 10
                    and start_raw[4:5] == "-" and end_raw[4:5] == "-"):
                start_day = date.fromisoformat(start_raw)
                end_day = date.fromisoformat(end_raw)
                # Date-only events have no intrinsic instant. Use the
                # event's timezone or an explicitly configured primary-Calendar
                # timezone; never silently reinterpret the date as UTC.
                zone_name = item.get("timezone") or os.environ.get("QUANTUM_CALENDAR_TIMEZONE", "").strip()
                if not zone_name:
                    item["lifecycle"] = "timezone_unknown"
                    item["priority"] = "P4"
                    continue
                try:
                    event_zone = ZoneInfo(zone_name)
                except (ZoneInfoNotFoundError, ValueError):
                    item["lifecycle"] = "timezone_unknown"
                    item["priority"] = "P4"
                    continue
                local_today = now.astimezone(event_zone).date()
                if start_day > local_today:
                    item["lifecycle"] = "upcoming"
                    days_until = (start_day - local_today).days
                    item["priority"] = "P1" if days_until <= 1 else ("P2" if days_until <= 7 else "P3")
                    upcoming.append(item)
                elif start_day <= local_today < end_day:
                    item["lifecycle"] = "ongoing"; item["priority"] = "P0"; ongoing.append(item)
                else:
                    item["lifecycle"] = "past"; item["priority"] = "P4"; past.append(item)
                item["all_day"] = True
                item["delegation_allowed"] = False
                continue
            starts = datetime.fromisoformat(start_raw.replace("Z", "+00:00"))
            ends = datetime.fromisoformat(end_raw.replace("Z", "+00:00"))
            if starts.tzinfo is None or ends.tzinfo is None:
                continue
            item["all_day"] = False
            item["delegation_allowed"] = True
            starts, ends = starts.astimezone(timezone.utc), ends.astimezone(timezone.utc)
            if starts > now:
                item["lifecycle"] = "upcoming"
                hours_until = (starts - now).total_seconds() / 3600
                item["priority"] = "P1" if hours_until <= 24 else ("P2" if hours_until <= 168 else "P3")
                upcoming.append(item)
            elif ends >= now:
                item["lifecycle"] = "ongoing"; item["priority"] = "P0"; ongoing.append(item)
            else:
                item["lifecycle"] = "past"; item["priority"] = "P4"; past.append(item)
        except (TypeError, ValueError):
            continue
    upcoming.sort(key=lambda item: item["starts_at"])
    ongoing.sort(key=lambda item: item["starts_at"])
    past.sort(key=lambda item: item["starts_at"], reverse=True)
    cancelled.sort(key=lambda item: item.get("updated") or "", reverse=True)
    def instant(value):
        if not isinstance(value, str) or not value:
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None
        return parsed.astimezone(timezone.utc)

    mail_proposals = []
    event_mail_sources: dict[str, list[dict]] = {}
    for item in meetings:
        if item["status"] in {"completed", "failed", "cancelled"}:
            continue
        candidates = []
        if item["calendar_uid"]:
            candidates = [
                event for event in calendar["events"]
                if event.get("calendar_uid") == item["calendar_uid"]
            ]
        exact_matches = [
            event for event in candidates
            if instant(event.get("starts_at")) == instant(item["starts_at"])
            and instant(event.get("ends_at")) == instant(item["ends_at"])
        ] if candidates and instant(item["starts_at"]) and instant(item["ends_at"]) else []
        if len(exact_matches) == 1:
            match_status = "matched_calendar"
            matched = exact_matches[0]
        elif len(exact_matches) > 1:
            match_status = "ambiguous_calendar_match"
            matched = None
        elif candidates:
            match_status = "calendar_time_mismatch"
            matched = None
        else:
            match_status = "email_only_proposal"
            matched = None
        proposal = {
            "event_key": item["event_key"],
            "calendar_uid": item["calendar_uid"],
            "title": item["title"],
            "meeting_id": item["meeting_id"],
            "meeting_url": item["meeting_url"],
            "starts_at": item["starts_at"],
            "ends_at": item["ends_at"],
            "sender": item["sender"],
            "organizer": item["organizer"],
            "attendees": item["attendees"],
            "mailbox": item["mailbox"],
            "source_uid": item["source_uid"],
            "status": item["status"],
            "calendar_match_status": match_status,
            "calendar_event_id": matched["event_id"] if matched else None,
        }
        mail_proposals.append(proposal)
        if matched:
            event_mail_sources.setdefault(matched["event_id"], []).append({
                "mailbox": item["mailbox"],
                "folder": item["source_folder"],
                "uid": item["source_uid"],
                "sender": item["sender"],
                "subject": item["title"],
            })
    for event in upcoming:
        event["mail_sources"] = event_mail_sources.get(event["event_id"], [])
    inbox = [item for item in mail["messages"] if item["role"] == "inbox"]
    sent = [item for item in mail["messages"] if item["role"] == "sent"]
    participant_context = []
    return {
        "generated_at": now.isoformat(),
        "mailbox": mailbox,
        "google_account": "mailtoprabhat72@gmail.com",
        "mail": mail,
        "calendar": calendar,
        "meetings": meetings,
        "upcoming": upcoming,
        "ongoing": ongoing,
        "past": past[:500],
        "cancelled": cancelled[:200],
        "mail_proposals": mail_proposals,
        "attendance_intents": attendance_intents,
        "audit": audit,
        "tasks": {
            "pending": pending_tasks[:200],
            "completed": completed_tasks[:100],
            "failed": failed_tasks[:100],
            "scope": "meeting operations and explicit attendance instructions only",
        },
        "participant_context": participant_context,
        "counts": {
            "inbox": mail.get("total_counts", {}).get("inbox", len(inbox)),
            "sent": mail.get("total_counts", {}).get("sent", len(sent)),
            "messages_indexed": mail.get("total_counts", {}).get("messages", len(mail["messages"])),
            "meeting_candidates": mail.get("total_counts", {}).get(
                "meeting_candidates", sum(1 for item in mail["messages"] if item["meeting_candidate"])
            ),
            "calendar_events": calendar.get("event_count", len(calendar["events"])),
            "upcoming_meetings": len(upcoming),
            "ongoing_meetings": len(ongoing),
            "past_meetings": len(past),
            "cancelled_meetings": len(cancelled),
            "completed_meetings": meeting_status_counts["completed"],
            "failed_meetings": meeting_status_counts["failed"],
            "running_meetings": meeting_status_counts["running"],
            "pending_meeting_approvals": meeting_status_counts["pending_approval"] + meeting_status_counts["needs_review"],
            "pending_attendance_intents": sum(1 for item in attendance_intents if item["status"] in pending_attendance_states),
            "pending_tasks": len(pending_tasks),
            "completed_tasks": len(completed_tasks),
            "failed_tasks": len(failed_tasks),
            "mail_proposals": len(mail_proposals),
            "verified_participants": len(participant_context),
        },
        "attendance_policy": {
            "modes": ["WITH_FOUNDER", "ON_BEHALF"],
            "current_runtime": "CAPTURE_ONLY",
            "participant_facing_speech": False,
            "join_requires_explicit_event_delegation": True,
            "authenticated_google_identity": "mailtoprabhat72@gmail.com",
        },
    }


_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Quantum-AI Operations</title>
<style>
:root{font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#16202b;background:#f4f6f8}
*{box-sizing:border-box}body{margin:0}.shell{display:grid;grid-template-columns:230px 1fr;min-height:100vh}
aside{background:#101b2a;color:#e8eef6;padding:24px 16px}aside h1{font-size:19px;margin:0 0 6px}aside p{font-size:12px;color:#aebed0;margin:0 0 28px}
nav button{display:block;width:100%;text-align:left;color:#ccd7e4;background:transparent;border:0;padding:12px 14px;border-radius:8px;margin:3px 0;cursor:pointer;font-size:14px}
nav button.active,nav button:hover{background:#26384d;color:white}
main{padding:28px;min-width:0}.top{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:22px}
h2{font-size:24px;margin:0 0 5px}.sub{color:#667587;font-size:13px}
.pill{font-size:12px;background:#e7edf3;padding:6px 10px;border-radius:20px;color:#34475a}
.cards{display:grid;grid-template-columns:repeat(4,minmax(130px,1fr));gap:12px;margin:16px 0 22px}
.card,.panel{background:white;border:1px solid #e1e7ed;border-radius:12px;padding:17px;box-shadow:0 1px 2px #13253a08}
.metric{font-size:25px;font-weight:700;margin-top:8px}.muted{color:#718094;font-size:12px}
.grid{display:grid;grid-template-columns:1.2fr 1fr;gap:14px}.panel h3{font-size:15px;margin:0 0 14px}
.section{display:none}.section.active{display:block}
input{padding:8px 10px;border:1px solid #ccd5df;border-radius:7px;min-width:180px;max-width:320px}
button{cursor:pointer;padding:7px 10px;border:1px solid #cbd5df;background:#f7f9fb;border-radius:7px;color:#27394a}
button:disabled{opacity:.45;cursor:not-allowed}
table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;color:#64748b;font-weight:600;background:#f7f9fb}
th,td{padding:10px 9px;border-bottom:1px solid #edf1f4;vertical-align:top}td{overflow-wrap:anywhere}
.tag{display:inline-block;background:#edf2f6;color:#35485a;border-radius:6px;padding:3px 7px;font-size:11px}
.notice{padding:14px 15px;border-radius:9px;background:#fff8e8;border:1px solid #f0dfb7;color:#755321;margin:12px 0;font-size:13px}
.ok{background:#eaf7ef;border-color:#cbe8d4;color:#225a37}.empty{padding:22px;color:#738196;text-align:center}
.row{display:flex;justify-content:space-between;align-items:center;gap:10px;border-bottom:1px solid #edf1f4;padding:10px 0;font-size:13px}
a{color:#175da8;text-decoration:none}a:hover{text-decoration:underline}
.skip-link{position:absolute;left:8px;top:-60px;z-index:1000;background:#fff;color:#101b2a;border:2px solid #175da8;border-radius:6px;padding:10px 14px}
.skip-link:focus{top:8px}
button:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible,a:focus-visible{outline:3px solid #175da8;outline-offset:2px}
@media(max-width:900px){.shell{grid-template-columns:1fr}aside{padding:16px}nav{display:flex;overflow:auto}nav button{white-space:nowrap;width:auto}main{padding:18px}.cards{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}}
</style></head>
<body><a class="skip-link" href="#main-content">Skip to main content</a><div class="shell">
<aside><h1>Quantum-AI</h1><p>Paragonel Technologies · Local Operations</p><nav id="nav" aria-label="Primary navigation" role="tablist" aria-orientation="vertical">
<button id="tab-overview" class="active" role="tab" aria-controls="overview" aria-selected="true" tabindex="0" data-tab="overview">Overview</button><button id="tab-inbox" role="tab" aria-controls="inbox" aria-selected="false" tabindex="-1" data-tab="inbox">Inbox</button>
<button id="tab-sent" role="tab" aria-controls="sent" aria-selected="false" tabindex="-1" data-tab="sent">Sent</button><button id="tab-pipeline" role="tab" aria-controls="pipeline" aria-selected="false" tabindex="-1" data-tab="pipeline">Meeting Pipeline</button>
<button id="tab-upcoming" role="tab" aria-controls="upcoming" aria-selected="false" tabindex="-1" data-tab="upcoming">Upcoming Schedule</button><button id="tab-attendance" role="tab" aria-controls="attendance" aria-selected="false" tabindex="-1" data-tab="attendance">Attendance Queue</button>
<button id="tab-reports" role="tab" aria-controls="reports" aria-selected="false" tabindex="-1" data-tab="reports">Reports</button><button id="tab-integrations" role="tab" aria-controls="integrations" aria-selected="false" tabindex="-1" data-tab="integrations">Integrations</button><button id="tab-health" role="tab" aria-controls="health" aria-selected="false" tabindex="-1" data-tab="health">System Health</button></nav></aside>
<main id="main-content" tabindex="-1"><div class="top"><div><h2 id="heading">Overview</h2><div class="sub">Automatically indexed from Hostinger Inbox/Sent and Google Calendar</div></div>
<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><button id="refresh-all">Refresh all</button><button id="voice-toggle">🎙 Voice</button><span class="pill" id="updated">Loading status…</span></div></div>
<div id="refresh-status" class="muted" aria-live="polite">Refresh status: idle</div>
<div id="voice-status" class="notice" hidden aria-live="polite">Voice commands control this dashboard only. Meeting audio remains separately consent-gated.</div>
<div id="overview" class="section active" role="tabpanel" aria-labelledby="tab-overview" tabindex="0"><div class="cards" id="metrics"></div><div class="grid">
<div class="panel"><h3>Upcoming from Google Calendar</h3><div id="overview-upcoming"></div></div>
<div class="panel"><h3>Monitoring summary</h3><div id="monitor-summary"></div></div></div><div class="panel" style="margin-top:16px"><h3>Live Google Meet participants</h3><div class="muted">Platform display labels only — not proof of who spoke.</div><div id="live-roster"><div class="empty">No active consented meeting capture.</div></div></div>
<div class="grid" style="margin-top:16px">
<div class="panel"><h3>Meeting operations — pending / completed / failed</h3><div class="cards" id="task-metrics"></div><div id="task-register"></div></div>
<div class="panel"><h3>Verified AI activity</h3><div class="muted" id="audit-health"></div><div id="activity-feed"></div></div>
</div></div>
<div id="inbox" class="section panel" role="tabpanel" aria-labelledby="tab-inbox" tabindex="0"><div class="row"><h3>Inbox — received client correspondence</h3><button data-refresh-scope="mail">Refresh Inbox</button></div><div class="row"><input id="inbox-search" type="search" aria-label="Search inbox sender, recipient or subject" placeholder="Search sender, recipient or subject"><button id="inbox-search-button">Search</button><button id="inbox-prev">Previous</button><button id="inbox-next">Next</button><span id="inbox-page" class="muted"></span></div><div id="inbox-table"></div></div>
<div id="sent" class="section panel" role="tabpanel" aria-labelledby="tab-sent" tabindex="0"><div class="row"><h3>Sent — founder's outgoing correspondence</h3><button data-refresh-scope="mail">Refresh Sent</button></div><div class="row"><input id="sent-search" type="search" aria-label="Search sent mail recipient, sender or subject" placeholder="Search recipient, sender or subject"><button id="sent-search-button">Search</button><button id="sent-prev">Previous</button><button id="sent-next">Next</button><span id="sent-page" class="muted"></span></div><div id="sent-table"></div></div>
<div id="message-detail" class="panel" hidden style="margin-top:16px"><div class="row"><h3>Message details</h3><button id="message-close">Close</button></div><div id="message-detail-content"></div></div>
<div id="pipeline" class="section panel" role="tabpanel" aria-labelledby="tab-pipeline" tabindex="0"><div class="row"><h3>Meeting candidates and invitation provenance</h3><button data-refresh-scope="all">Refresh pipeline</button></div><div id="pipeline-table"></div></div>
<div id="upcoming" class="section panel" role="tabpanel" aria-labelledby="tab-upcoming" tabindex="0"><h3>Meeting schedule and history</h3><div class="cards" id="lifecycle-metrics"></div><div id="upcoming-table"></div><h3 style="margin-top:18px">Ongoing</h3><div id="ongoing-table"></div><h3 style="margin-top:18px">Past meetings</h3><div id="past-table"></div><h3 style="margin-top:18px">Cancelled</h3><div id="cancelled-table"></div></div>
<div id="attendance" class="section" role="tabpanel" aria-labelledby="tab-attendance" tabindex="0">
<div class="notice">Choose one exact upcoming Google Calendar event and an attendance mode. Delegation is recorded locally, but joining remains blocked until authenticated Vexa identity, normal Google access, disclosure and consent gates are verified. Current mode: CAPTURE_ONLY — no speaking, answers, negotiation or commitments.</div>
<div class="panel"><div class="row"><h3>Delegate an upcoming Calendar event</h3><button data-refresh-scope="calendar">Refresh Calendar</button></div><div id="attendance-events"></div></div>
<div id="attendance-summary"></div>
<div class="panel" style="margin-top:14px"><h3>Delegate an Inbox/Sent meeting invitation</h3><div class="muted">Selecting a mail candidate explicitly confirms that exact invitation for attendance. The verified Google account must still be an organizer/attendee or have a separately authorized meeting-space membership. No invitations are sent automatically.</div><div id="attendance-mail-events"></div></div>
<div class="panel" style="margin-top:14px"><h3>Your attendance instructions</h3><div id="attendance-intents"></div></div></div>
<div id="reports" class="section panel" role="tabpanel" aria-labelledby="tab-reports" tabindex="0">
<h3>Private meeting reports</h3>
<div class="notice">Reports and structured evidence sources stay owner-private on this Mac. Review and correct evidence before exporting a reviewed document. Quantum-AI never emails or externally shares a report.</div>
<div id="reports-list"><div class="empty">Loading local reports…</div></div>
<div id="report-review-panel" class="panel" hidden style="margin-top:16px">
 <div class="row"><h3 id="report-review-title">Evidence review</h3><button id="report-review-close" type="button">Close review</button></div>
 <div class="row"><span class="muted">Founder review status</span><b id="report-review-status">PENDING_FOUNDER_REVIEW</b></div>
 <div class="notice">Each correction creates a new private JSON file. The original source is never changed. Confirm each evidence item individually; unsupported statements should remain unverified or be corrected. Export is enabled only after every evidence item is founder-confirmed.</div>
 <div id="report-evidence-list"></div>
 <form id="report-correction-form" style="margin-top:14px">
  <label for="report-evidence-ref">Evidence reference</label>
  <select id="report-evidence-ref" required></select>
  <label for="report-evidence-replacement" style="display:block;margin-top:10px">Corrected statement (leave unchanged to confirm the existing wording)</label>
  <textarea id="report-evidence-replacement" rows="4" maxlength="4000" required></textarea>
  <label for="report-evidence-kind" style="display:block;margin-top:10px">Evidence classification</label>
  <select id="report-evidence-kind" required>
   <option value="participant_assertion">Participant assertion</option>
   <option value="fact">Fact (founder-confirmed)</option>
   <option value="hypothesis">Hypothesis</option>
   <option value="inference">Inference</option>
   <option value="request">Request</option>
   <option value="decision">Decision</option>
   <option value="commitment">Commitment (record only; no external action)</option>
   <option value="open_question">Open question</option>
  </select>
  <label for="report-founder-note" style="display:block;margin-top:10px">Founder review note (required)</label>
  <textarea id="report-founder-note" rows="3" maxlength="2000" required placeholder="Why is this wording/classification correct?"></textarea>
  <div class="row" style="margin-top:10px"><button id="report-correction-submit" type="submit">Save correction as new private report</button><span class="muted" id="report-review-message" aria-live="polite"></span></div>
 </form>
 <div class="row" style="margin-top:14px">
  <button id="report-export-docx" type="button" disabled>Export reviewed DOCX</button>
  <button id="report-export-pdf" type="button" disabled>Export reviewed PDF</button>
 </div>
</div>
</div>
<div id="integrations" class="section" role="tabpanel" aria-labelledby="tab-integrations" tabindex="0">
  <div class="notice">Credentials are saved only in the macOS Keychain. Passwords, OAuth client secrets and tokens are never written to .env, returned to this browser, or logged. Open this dashboard only on this Mac.</div>
  <div class="grid">
   <div class="panel">
    <div class="row"><h3>Hostinger Mail — read-only</h3><span class="tag" id="hostinger-state">Checking…</span></div>
    <p class="muted">Connect the mailbox Quantum-AI should monitor. Saving tests IMAPS and starts Inbox/Sent synchronization using read-only access.</p>
    <form id="hostinger-form">
     <div class="row"><label for="hostinger-mailbox">Mailbox address</label><input id="hostinger-mailbox" type="email" autocomplete="username" required maxlength="254" value="contact@prabhat.online"></div>
     <div class="row"><label for="hostinger-username">IMAP username</label><input id="hostinger-username" type="text" autocomplete="username" required maxlength="254" value="contact@prabhat.online"></div>
     <div class="row"><label for="hostinger-password">Mailbox password</label><input id="hostinger-password" type="password" autocomplete="new-password" required maxlength="4096"></div>
     <button type="submit" id="hostinger-connect">Save securely &amp; test connection</button>
     <button type="button" id="hostinger-disconnect">Disconnect locally</button>
    </form>
    <div id="hostinger-message" class="muted" aria-live="polite"></div>
   </div>
   <div class="panel">
    <div class="row"><h3>Google Calendar — read-only</h3><span class="tag" id="google-state">Checking…</span></div>
    <p class="muted">Connect the approved account <b>mailtoprabhat72@gmail.com</b> with your Google OAuth Desktop client. The browser consent flow verifies identity and read-only Calendar/Meet scopes.</p>
    <form id="google-form">
     <div class="row"><label for="google-client-id">Desktop OAuth Client ID</label><input id="google-client-id" type="text" autocomplete="off" required maxlength="512"></div>
     <div class="row"><label for="google-client-secret">Desktop OAuth Client Secret</label><input id="google-client-secret" type="password" autocomplete="new-password" required maxlength="2048"></div>
     <button type="submit" id="google-connect">Save securely &amp; connect Google</button>
     <button type="button" id="google-disconnect">Disconnect locally</button>
    </form>
    <div id="google-message" class="muted" aria-live="polite"></div>
   </div>
  </div>
  <div class="panel" style="margin-top:14px"><h3>Connection policy</h3><div class="muted">Hostinger: read-only Inbox/Sent. Google: read-only Calendar and Meet identity scopes. Gmail message monitoring is not enabled in this phase. Disconnecting removes this app's local Keychain credential only; it does not revoke Google's remote grant.</div></div>
 </div>
<div id="health" class="section" role="tabpanel" aria-labelledby="tab-health" tabindex="0"><div class="cards" id="health-cards"></div><div class="panel"><h3>System details</h3><div id="health-details"></div></div></div>
</main></div>
<script>
async function quantumRequestFounderApprovalReceipt({meetingId,commitmentType,actionSummary}){
 const bridge=window.webkit&&window.webkit.messageHandlers&&window.webkit.messageHandlers.quantumAI;
 if(!bridge||typeof bridge.postMessage!=="function")throw Error("Native Quantum-AI approval bridge is unavailable.");
 if(typeof meetingId!=="string"||!meetingId.trim()||meetingId.length>256)throw Error("An exact meeting identifier is required.");
 if(typeof commitmentType!=="string"||!commitmentType.trim()||commitmentType.length>80)throw Error("A commitment type is required.");
 if(typeof actionSummary!=="string"||!actionSummary.trim()||actionSummary.length>2000)throw Error("The exact action summary is required.");
 const result=await bridge.postMessage({
  operation:"founderApproval",
  meetingId:meetingId.trim(),
  commitmentType:commitmentType.trim(),
  actionSummary:actionSummary.trim()
 });
 if(!result||!result.receipt)throw Error("Native founder approval was not issued.");
 return result.receipt;
}
window.quantumRequestFounderApprovalReceipt=quantumRequestFounderApprovalReceipt;

async function quantumFetch(input, options={}){
 const url=new URL(typeof input==="string"?input:input.url,window.location.href);
 if(url.origin!==window.location.origin)throw new Error("Cross-origin dashboard requests are blocked.");
 const method=String(options.method||"GET").toUpperCase();
 const body=options.body==null?"":(typeof options.body==="string"?options.body:String(options.body));
 const bridge=window.webkit&&window.webkit.messageHandlers&&window.webkit.messageHandlers.quantumAI;
 if(!bridge)throw new Error("Native Quantum-AI authorization bridge is unavailable; protected API access is disabled.");
 const proof=await bridge.postMessage({operation:"authorize",method,target:url.pathname+url.search,body});
 if(!proof||typeof proof.authorization!=="string"||!proof.authorization)throw new Error("Native authorization was denied.");
 const headers=new Headers(options.headers||{});
 headers.set("X-Quantum-AI-Authorization",proof.authorization);
 return window.fetch(url.href,{...options,headers});
}
const $=id=>document.getElementById(id);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const date=v=>{if(!v)return "Time unavailable";const d=new Date(v);return Number.isNaN(d.getTime())?esc(v):d.toLocaleString()};
function table(rows,cols){if(!rows.length)return '<div class="empty">No indexed records yet.</div>';return '<table><thead><tr>'+cols.map(c=>'<th scope="col">'+esc(c[1])+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+cols.map(c=>'<td>'+((c[2]||((x)=>esc(x)))(row[c[0]],row))+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
const mailPages={inbox:1,sent:1};
async function loadMailPage(folder){
 const query=$(folder+"-search").value.trim();
 const params=new URLSearchParams({folder,page:String(mailPages[folder]),q:query});
 const response=await quantumFetch("/api/messages?"+params.toString(),{cache:"no-store"});
 if(!response.ok)throw Error("Mailbox page unavailable");
 const result=await response.json();
 const cols=[["date","Date",date],["sender","From"],["recipients","To",v=>esc((v||[]).join(", "))],["subject","Subject"],["folder","Folder"],["attachments","Attachments",v=>esc((v||[]).map(a=>a.filename).join(", ")||"—")],["meeting_candidate","Meeting",v=>v?'<span class="tag">Candidate</span>':'—'],["uid","",(_,row)=>'<button data-view-mail="1" data-folder="'+esc(row.folder)+'" data-uid="'+esc(row.uid)+'">View</button>']];
 $(folder+"-table").innerHTML=table(result.messages,cols);
 const first=result.total?((result.page-1)*result.per_page+1):0;
 const last=Math.min(result.page*result.per_page,result.total);
 $(folder+"-page").textContent=first+"–"+last+" of "+result.total;
 $(folder+"-prev").disabled=!result.has_previous;
 $(folder+"-next").disabled=!result.has_next;
}
let activeReviewReportName=null;
let activeReviewReport=null;
function renderReportEvidence(report,name){
 activeReviewReportName=name;
 activeReviewReport=report;
 const panel=$("report-review-panel");
 panel.hidden=false;
 $("report-review-title").textContent=report.meeting_title||name;
 $("report-review-status").textContent=report.review_status||"PENDING_FOUNDER_REVIEW";
 const evidence=report.evidence_register||[];
 $("report-evidence-list").innerHTML=evidence.length?evidence.map(item=>
  '<div class="row" style="align-items:flex-start"><div style="min-width:0;flex:1"><b>'+esc(item.kind)+'</b><div class="muted">'+esc(item.source_ref)+' · '+esc(item.speaker||"Unverified speaker")+' · '+esc(item.confidence||"unverified")+'</div><div style="white-space:pre-wrap;overflow-wrap:anywhere">'+esc(item.statement)+'</div></div><span class="tag">'+(item.verified_by_founder?'Founder-confirmed':'Needs review')+'</span></div>'
 ).join(''):'<div class="empty">This report has no classified evidence items to review.</div>';
 $("report-evidence-ref").innerHTML=evidence.map(item=>
  '<option value="'+esc(item.source_ref)+'">'+esc(item.source_ref)+' · '+esc(item.kind)+'</option>'
 ).join('');
 $("report-correction-form").hidden=!evidence.length;
 const allReviewed=evidence.length>0 && evidence.every(item=>item.verified_by_founder===true) && report.review_status==="FOUNDER_REVIEWED";
 $("report-export-docx").disabled=!allReviewed;
 $("report-export-pdf").disabled=!allReviewed;
 $("report-review-message").textContent=allReviewed
  ?"All evidence items have founder confirmation. Private local export is available."
  :"Confirm or correct each evidence reference. Export remains disabled until all items are reviewed.";
 const updateSelected=()=>{
  const item=evidence.find(row=>row.source_ref===$("report-evidence-ref").value);
  $("report-evidence-replacement").value=item?item.statement:"";
  $("report-evidence-kind").value=item?item.kind:"participant_assertion";
 };
 $("report-evidence-ref").onchange=updateSelected;
 if(evidence.length){$("report-evidence-ref").value=evidence[0].source_ref;updateSelected();}
 panel.scrollIntoView({behavior:"smooth",block:"start"});
}
async function openReportReview(name){
 $("report-review-message").textContent="Loading private structured evidence…";
 const response=await quantumFetch("/api/reports/detail?name="+encodeURIComponent(name),{cache:"no-store"});
 const data=await response.json().catch(()=>({}));
 if(!response.ok)throw Error(data.error||"Private structured report could not be opened.");
 renderReportEvidence(data.report,data.name);
}
async function loadReports(){
 const target=$("reports-list");
 try{
  const response=await quantumFetch("/api/reports",{cache:"no-store"});
  if(!response.ok)throw Error("Report index unavailable");
  const data=await response.json();
  const rows=data.reports||[];
  target.innerHTML=rows.length
   ?'<table><thead><tr><th>Report</th><th>Type</th><th>Size</th><th>Modified</th><th>Founder review / action</th></tr></thead><tbody>'+rows.map(x=>{
      const label=x.meeting_title||x.name;
      const action=x.reviewable
       ?'<div><span class="tag">'+esc(x.review_status||"PENDING_FOUNDER_REVIEW")+'</span><div style="margin-top:6px"><button type="button" data-review-report="'+esc(x.name)+'">Review evidence ('+esc(x.evidence_count??0)+')</button></div></div>'
       :'<a href="/api/reports/download?name='+encodeURIComponent(x.name)+'" data-native-report-download="'+esc(x.name)+'" rel="noopener">Download '+esc(x.format.toUpperCase())+'</a>';
      return '<tr><td><b>'+esc(label)+'</b><div class="muted">'+esc(x.name)+'</div></td><td>'+esc(x.format.toUpperCase())+'</td><td>'+esc((x.size_bytes/1024).toFixed(1))+' KB</td><td>'+date(x.modified_at)+'</td><td>'+action+'</td></tr>';
     }).join('')+'</tbody></table>'
   :'<div class="empty">No private reports found. Completed consented captures create a structured JSON source and a local DOCX/PDF export.</div>';
 }catch(error){target.innerHTML='<div class="empty">Local report index is unavailable: '+esc(error.message)+'</div>';}
}
document.addEventListener("click",async event=>{
 const button=event.target.closest("[data-review-report]");
 if(!button)return;
 button.disabled=true;
 try{await openReportReview(button.dataset.reviewReport);}
 catch(error){$("report-review-message").textContent="Review could not open: "+error.message;}
 finally{button.disabled=false;}
});
$("report-review-close").addEventListener("click",()=>{
 $("report-review-panel").hidden=true;
 activeReviewReportName=null;
 activeReviewReport=null;
});
$("report-correction-form").addEventListener("submit",async event=>{
 event.preventDefault();
 if(!activeReviewReportName)return;
 const button=$("report-correction-submit");
 button.disabled=true;
 $("report-review-message").textContent="Saving a new immutable founder-corrected report…";
 const payload={
  source_name:activeReviewReportName,
  source_ref:$("report-evidence-ref").value,
  replacement:$("report-evidence-replacement").value.trim()||null,
  kind:$("report-evidence-kind").value,
  founder_note:$("report-founder-note").value.trim()
 };
 try{
  const response=await quantumFetch("/api/reports/correct",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const result=await response.json().catch(()=>({}));
  if(!response.ok)throw Error(result.error||"Correction was rejected.");
  $("report-founder-note").value="";
  await openReportReview(result.name);
  $("report-review-message").textContent="Saved "+result.name+". The original report is unchanged.";
  await loadReports();
 }catch(error){$("report-review-message").textContent="Correction blocked: "+error.message;}
 finally{button.disabled=false;}
});
async function exportReviewedReport(format){
 if(!activeReviewReportName)return;
 const button=format==="docx"?$("report-export-docx"):$("report-export-pdf");
 button.disabled=true;
 $("report-review-message").textContent="Creating private reviewed "+format.toUpperCase()+"…";
 try{
  const response=await quantumFetch("/api/reports/export",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({name:activeReviewReportName,format})});
  const result=await response.json().catch(()=>({}));
  if(!response.ok)throw Error(result.error||"Reviewed export was rejected.");
  $("report-review-message").textContent="Created "+result.name+". It remains local and private.";
  await loadReports();
 }catch(error){$("report-review-message").textContent="Export blocked: "+error.message;}
 finally{
  const reviewed=activeReviewReport&&activeReviewReport.review_status==="FOUNDER_REVIEWED"&&(activeReviewReport.evidence_register||[]).every(item=>item.verified_by_founder===true);
  button.disabled=!reviewed;
 }
}
$("report-export-docx").addEventListener("click",()=>exportReviewedReport("docx"));
$("report-export-pdf").addEventListener("click",()=>exportReviewedReport("pdf"));
function render(d){
const attendeeSummary=event=>(event.attendees||[]).slice(0,12).map(x=>Array.isArray(x)?esc(x[0])+" ("+esc(x[1]||"response unknown")+")":(typeof x==="string"?esc(x):esc(x.email||"unknown attendee"))).join(", ")||"No attendee metadata";
$("updated").textContent="Updated "+date(d.generated_at);
const metrics=[["Inbox messages",d.counts.inbox],["Sent messages",d.counts.sent],["Indexed messages",d.counts.messages_indexed],["Calendar events",d.counts.calendar_events]];
$("metrics").innerHTML=metrics.map(x=>'<div class="card"><div class="muted">'+esc(x[0])+'</div><div class="metric">'+x[1]+'</div></div>').join('');
const state=d.mail.state;
const tasks=d.tasks||{pending:[],completed:[],failed:[]};
$("task-metrics").innerHTML=[
 ["Pending",d.counts.pending_tasks||0],["Completed",d.counts.completed_tasks||0],["Failed",d.counts.failed_tasks||0]
].map(x=>'<div class="card"><div class="muted">'+esc(x[0])+'</div><div class="metric">'+x[1]+'</div></div>').join('');
const taskRows=[...(tasks.pending||[]).map(x=>({...x,group:"Pending"})),
                ...(tasks.completed||[]).map(x=>({...x,group:"Completed"})),
                ...(tasks.failed||[]).map(x=>({...x,group:"Failed"}))];
$("task-register").innerHTML=taskRows.length?table(taskRows,[
 ["group","Queue"],["title","Meeting / operation"],["starts_at","Start",date],
 ["status","Status"],["blocker","Next action / detail"]
]):'<div class="empty">No pending, completed or failed meeting operations are recorded.</div>';
const audit=d.audit||{status:"not_started",event_count:0,events:[]};
$("audit-health").textContent=audit.status==="verified"
 ? "Hash chain verified · "+audit.event_count+" event(s) recorded"
 : audit.status==="not_started" ? "No audit activity has been recorded yet."
 : "Audit unavailable: "+(audit.error||audit.status);
$("activity-feed").innerHTML=(audit.events||[]).length?audit.events.map(x=>
 '<div class="row"><div><b>'+esc(x.event_type)+'</b><div class="muted">'+esc(x.reason_code)+'</div></div><span class="muted">'+date(x.occurred_at)+'</span></div>'
).join(''):'<div class="empty">No verified audit events yet.</div>';
$("monitor-summary").innerHTML=[
["Mailbox",d.mailbox],["Last mailbox scan",state?date(state.last_scan_at):"Not scanned"],
["Scan status",state?.status||"Not configured"],["Last scan error",state?.error_code||"None"],
["Initial backlog",state?(state.backlog?"Remaining":"Clear"):"Not scanned"],
["Meeting candidates",d.counts.meeting_candidates],["Google identity",d.google_account],
].map(x=>'<div class="row"><span class="muted">'+esc(x[0])+'</span><b>'+esc(x[1])+'</b></div>').join('');
$("overview-upcoming").innerHTML=d.upcoming.slice(0,8).map(x=>'<div class="row"><div><b>'+esc(x.summary||"Meeting")+'</b><div class="muted">'+date(x.starts_at)+' · '+esc(x.timezone||"Calendar timezone")+'</div></div><span class="tag">Calendar</span></div>').join('')||'<div class="empty">No upcoming Calendar events were synced.</div>';
const msgCols=[["date","Date",date],["sender","From"],["recipients","To",v=>esc((v||[]).join(", "))],["subject","Subject"],["folder","Folder"],["attachments","Attachments",v=>esc((v||[]).map(a=>a.filename).join(", ")||"—")],["meeting_candidate","Meeting",v=>v?'<span class="tag">Candidate</span>':'—']];
loadMailPage("inbox").catch(()=>{$("inbox-table").innerHTML='<div class="empty">Inbox page could not be loaded.</div>';});
loadMailPage("sent").catch(()=>{$("sent-table").innerHTML='<div class="empty">Sent page could not be loaded.</div>';});
loadReports();
const mailMeet=d.mail_proposals.map(x=>({
 source:"Email · "+x.source_folder+" · UID "+x.source_uid,subject:x.title||x.meeting_id,
 date:x.starts_at,meeting_url:x.meeting_url,attendees:attendeeSummary(x),status:x.status,
 calendar_match:x.calendar_match_status==="matched_calendar"?"Calendar confirmed":(
  x.calendar_match_status==="calendar_time_mismatch"?"UID matched; time differs":
  x.calendar_match_status==="ambiguous_calendar_match"?"Ambiguous Calendar occurrence":"Email only"
 )
}));
const candidateMail=d.mail.messages.filter(x=>x.meeting_candidate).map(x=>({
 source:x.folder+" · UID "+x.uid,subject:x.subject,date:x.date,meeting_url:"",
 status:"Email candidate",calendar_match:"Not yet reconciled"
}));
$("pipeline-table").innerHTML=table(mailMeet.concat(candidateMail),[
 ["source","Source"],["subject","Meeting / message"],["date","Date",date],
 ["meeting_url","Meet link",v=>v?'<a href="'+esc(v)+'" target="_blank" rel="noopener noreferrer">'+esc(v)+'</a>':"Unresolved"],
 ["attendees","Invitees"],["calendar_match","Calendar match"],["status","Mail status"]
]);
const scheduleCols=[["priority","Priority"],["starts_at","Start",date],["summary","Meeting"],["organizer","Organizer"],["meet_url","Meet link",v=>v?'<a href="'+esc(v)+'" target="_blank" rel="noopener noreferrer">'+esc(v)+'</a>':"Unavailable"],["mail_sources","Mail source",v=>esc((v||[]).map(x=>x.mailbox+" · UID "+x.uid).join(", ")||"No exact email match")],["lifecycle","Lifecycle"]];
$("upcoming-table").innerHTML=table(d.upcoming,scheduleCols);
$("ongoing-table").innerHTML=table(d.ongoing||[],scheduleCols);
$("past-table").innerHTML=table(d.past||[],scheduleCols);
$("cancelled-table").innerHTML=table(d.cancelled||[],scheduleCols);
$("lifecycle-metrics").innerHTML=[["Upcoming",d.counts.upcoming_meetings],["Ongoing",d.counts.ongoing_meetings||0],["Past",d.counts.past_meetings||0],["Cancelled",d.counts.cancelled_meetings||0]].map(x=>'<div class="card"><div class="muted">'+esc(x[0])+'</div><div class="metric">'+x[1]+'</div></div>').join('');

const delegatableCalendarEvents=d.upcoming.filter(event=>!event.all_day&&event.delegation_allowed!==false);
$("attendance-events").innerHTML=delegatableCalendarEvents.length?delegatableCalendarEvents.map(event=>
'<div class="row" style="align-items:flex-start"><div style="flex:1;min-width:0"><b>'+esc(event.summary||"Meeting")+'</b><div class="muted">'+date(event.starts_at)+' · '+esc(event.timezone||"Calendar timezone")+'</div><div class="muted">Organizer: '+esc(event.organizer||"Unknown")+'</div><div class="muted">Attendees: '+attendeeSummary(event)+'</div><div class="muted">'+(event.meet_url?'<a href="'+esc(event.meet_url)+'" target="_blank" rel="noopener noreferrer">'+esc(event.meet_url)+'</a>':'Meet link unavailable')+'</div></div><div style="display:flex;flex-direction:column;gap:6px"><button data-delegate-mode="WITH_FOUNDER" data-event-id="'+esc(event.event_id)+'">Join alongside me</button><button data-delegate-mode="ON_BEHALF" data-event-id="'+esc(event.event_id)+'">Attend on my behalf</button></div></div>'
).join(''):'<div class="empty">No upcoming timed Google Calendar events are available to delegate.</div>';
const mailDelegatable=d.mail_proposals.filter(x=>x.calendar_match_status==="email_only_proposal");
$("attendance-mail-events").innerHTML=mailDelegatable.length?mailDelegatable.map(event=>{
 const ready=!!(event.starts_at&&event.ends_at&&event.meeting_url);
 return '<div class="row" style="align-items:flex-start"><div style="flex:1;min-width:0"><b>'+esc(event.title||event.meeting_id)+'</b><div class="muted">'+date(event.starts_at)+' · '+esc(event.source_folder)+' · UID '+esc(event.source_uid)+'</div><div class="muted">Organizer: '+esc(event.organizer||event.sender||"Unknown")+'</div><div class="muted">Attendees: '+attendeeSummary(event)+'</div><div class="muted">'+(event.meeting_url?'<a href="'+esc(event.meeting_url)+'" target="_blank" rel="noopener noreferrer">'+esc(event.meeting_url)+'</a>':'Meet link unavailable')+'</div><div class="muted">Calendar match: '+esc(event.calendar_match_status)+'</div></div>'+(ready?'<div style="display:flex;flex-direction:column;gap:6px"><button data-delegate-email-mode="WITH_FOUNDER" data-event-key="'+esc(event.event_key)+'">Join alongside me</button><button data-delegate-email-mode="ON_BEHALF" data-event-key="'+esc(event.event_key)+'">Attend on my behalf</button></div>':'<span class="tag">Needs time/link review</span>')+'</div>';
}).join(''):'<div class="empty">No unlinked, complete Inbox/Sent invitations are available for explicit attendance delegation.</div>';
$("attendance-intents").innerHTML=d.attendance_intents.length?d.attendance_intents.map(item=>
'<div class="row" style="align-items:flex-start"><div><b>'+esc(item.title)+'</b><div class="muted">'+date(item.starts_at)+' · '+esc(item.mode)+'</div><div class="muted">Status: '+esc(item.status)+'</div><div class="muted">'+esc(item.blocker||"")+'</div></div>'+(item.status==="revoked"||item.status==="expired"?"":'<button data-revoke-event-id="'+esc(item.event_id)+'">Revoke</button>')+'</div>'
).join(''):'<div class="empty">No attendance instructions have been recorded.</div>';

const health=[
["Hostinger mailbox",state?.status||"Not configured"],
["Inbox/Sent folders",(d.mail.folders||[]).map(x=>x.folder).join(", ")||"Not discovered"],
["Backfill",state?(state.backlog?"In progress":"No outstanding backlog"):"Not scanned"],
["Oversized messages skipped",state?.skipped_oversize??0],
["Messages skipped (size unavailable)",state?.skipped_size_unavailable??0],
["Google Calendar",d.calendar.connected?"Local sync database found":"Not synced"],
["Calendar last sync",d.calendar.last_sync||"Unknown"],
["Google account",d.google_account],
["Audit ledger",d.audit?.status==="verified"?"Integrity verified":(d.audit?.status||"Not started")],
["Completed meetings",d.counts.completed_meetings||0],
["Failed meeting operations",d.counts.failed_meetings||0],
["Attendance", "Explicit event delegation required"],
["Speech", "Disabled — CAPTURE_ONLY"],
].map(x=>'<div class="row"><span class="muted">'+esc(x[0])+'</span><b>'+esc(x[1])+'</b></div>').join('');
$("health-details").innerHTML=health;
$("attendance-summary").innerHTML=d.mail_proposals.length
 ? '<div class="notice">There are '+d.mail_proposals.length+' email-derived candidate(s). Confirmed Calendar events are shown in Upcoming Schedule. These instructions are recorded locally only. The join worker remains blocked until authenticated Vexa, normal Google access, disclosure and consent gates are verified.</div>'
 : '<div class="empty">No email-derived event proposals are awaiting review.</div>';
$("health-cards").innerHTML='<div class="card"><div class="muted">Indexed mailbox items</div><div class="metric">'+d.counts.messages_indexed+'</div></div><div class="card"><div class="muted">Meeting candidates</div><div class="metric">'+d.counts.meeting_candidates+'</div></div><div class="card"><div class="muted">Calendar events</div><div class="metric">'+d.counts.calendar_events+'</div></div><div class="card"><div class="muted">Upcoming meetings</div><div class="metric">'+d.counts.upcoming_meetings+'</div></div>';
}

async function loadIntegrations(){
 try{
  const r=await quantumFetch("/api/integrations/status",{cache:"no-store"});
  if(!r.ok)throw Error("integration status unavailable");
  const d=await r.json(),mail=d.mail||{},google=d.google_calendar||{};
  $("hostinger-state").textContent=mail.status||(mail.credential_saved?"credential saved":"not connected");
  $("hostinger-mailbox").value=mail.mailbox||"contact@prabhat.online";
  $("hostinger-username").value=mail.username||mail.mailbox||"contact@prabhat.online";
  $("hostinger-message").textContent=mail.message||(mail.credential_saved?"Keychain credential saved; use Refresh Inbox to synchronize.":"No saved Hostinger credential.");
  $("google-state").textContent=google.status||(google.connected?"connected":"not connected");
  $("google-message").textContent=google.message||(google.connected?"Verified identity in local Keychain: "+(google.email||"approved account"):"Connect the approved Google OAuth Desktop client.");
 }catch(_){$("hostinger-state").textContent="unavailable";$("google-state").textContent="unavailable";}
}
async function postIntegration(path,payload){
 const r=await quantumFetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
 const d=await r.json().catch(()=>({}));
 if(!r.ok)throw Error(d.error||"Integration request failed");
 return d;
}
$("hostinger-form").addEventListener("submit",async e=>{
 e.preventDefault();const b=$("hostinger-connect");b.disabled=true;
 $("hostinger-message").textContent="Saving to Keychain and testing Hostinger IMAPS…";
 const payload={mailbox:$("hostinger-mailbox").value.trim(),username:$("hostinger-username").value.trim(),password:$("hostinger-password").value};
 try{await postIntegration("/api/integrations/hostinger/connect",payload);$("hostinger-password").value="";$("hostinger-message").textContent="Credential saved locally. Inbox/Sent connection test and backfill started.";}
 catch(err){$("hostinger-message").textContent="Hostinger connection failed: "+esc(err.message);}
 finally{payload.password="";b.disabled=false;await loadIntegrations();}
});
$("hostinger-disconnect").addEventListener("click",async()=>{
 $("hostinger-disconnect").disabled=true;
 try{await postIntegration("/api/integrations/hostinger/disconnect",{});$("hostinger-message").textContent="Local Hostinger credential removed.";}
 catch(err){$("hostinger-message").textContent="Disconnect failed: "+esc(err.message);}
 finally{$("hostinger-disconnect").disabled=false;await loadIntegrations();}
});
$("google-form").addEventListener("submit",async e=>{
 e.preventDefault();const b=$("google-connect");b.disabled=true;
 $("google-message").textContent="Starting Google OAuth. Complete the consent in the browser window that opens…";
 const payload={client_id:$("google-client-id").value.trim(),client_secret:$("google-client-secret").value};
 try{await postIntegration("/api/integrations/google/connect",payload);$("google-client-secret").value="";$("google-client-id").value="";$("google-message").textContent="OAuth started. Finish Google consent; this panel will update automatically.";}
 catch(err){$("google-message").textContent="Google connection failed: "+esc(err.message);}
 finally{payload.client_secret="";b.disabled=false;await loadIntegrations();}
});
$("google-disconnect").addEventListener("click",async()=>{
 $("google-disconnect").disabled=true;
 try{await postIntegration("/api/integrations/google/disconnect",{});$("google-message").textContent="Local Google credential removed. Remote Google grant was not revoked.";}
 catch(err){$("google-message").textContent="Disconnect failed: "+esc(err.message);}
 finally{$("google-disconnect").disabled=false;await loadIntegrations();}
});
const navTabs=[...document.querySelectorAll('#nav [role="tab"]')];
function activateDashboardTab(button,moveFocus=false){
 navTabs.forEach(tab=>{
  const selected=tab===button;
  tab.classList.toggle("active",selected);
  tab.setAttribute("aria-selected",String(selected));
  tab.tabIndex=selected?0:-1;
  const panel=$(tab.dataset.tab);
  if(panel)panel.classList.toggle("active",selected);
 });
 $("heading").textContent=button.textContent.trim();
 if(moveFocus)button.focus();
}
navTabs.forEach((button,index)=>{
 button.addEventListener("click",()=>activateDashboardTab(button));
 button.addEventListener("keydown",event=>{
  let next=index;
  if(event.key==="ArrowDown"||event.key==="ArrowRight")next=(index+1)%navTabs.length;
  else if(event.key==="ArrowUp"||event.key==="ArrowLeft")next=(index-1+navTabs.length)%navTabs.length;
  else if(event.key==="Home")next=0;
  else if(event.key==="End")next=navTabs.length-1;
  else return;
  event.preventDefault();
  activateDashboardTab(navTabs[next],true);
 });
});
for(const folder of ["inbox","sent"]){
 $(folder+"-search-button").addEventListener("click",()=>{mailPages[folder]=1;loadMailPage(folder).catch(()=>{});});
 $(folder+"-search").addEventListener("keydown",event=>{if(event.key==="Enter"){mailPages[folder]=1;loadMailPage(folder).catch(()=>{});}});
 $(folder+"-prev").addEventListener("click",()=>{mailPages[folder]=Math.max(1,mailPages[folder]-1);loadMailPage(folder).catch(()=>{});});
 $(folder+"-next").addEventListener("click",()=>{mailPages[folder]++;loadMailPage(folder).catch(()=>{});});
}

async function refresh(){try{const response=await quantumFetch("/api/snapshot",{cache:"no-store"});if(!response.ok)throw Error("snapshot unavailable");render(await response.json());const sr=await quantumFetch("/api/sync-status",{cache:"no-store"});if(sr.ok){const state=await sr.json();const detail=Object.entries(state.sources||{}).map(([k,v])=>k+": "+(v.status==="ok"?"healthy":(v.code?v.code+": ":"")+(v.message||v.status))).join(" · ");$("refresh-status").textContent=(state.status==="complete"?"Last sync "+date(state.updated_at):"Sync "+state.status)+(detail?" — "+detail:"");}else $("refresh-status").textContent="Snapshot updated; sync status unavailable.";}catch(error){$("updated").textContent="Dashboard data unavailable";$("refresh-status").textContent="Refresh failed: "+esc(error.message);}}
async function runRefresh(scope="all"){const b=$("refresh-all");if(b)b.disabled=true;$("refresh-status").textContent="Synchronizing "+scope+"…";try{const r=await quantumFetch("/api/refresh",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({scope})});const d=await r.json();if(!r.ok)throw Error(d.error||"Refresh failed");$("refresh-status").textContent=Object.entries(d.sources||{}).map(([k,v])=>k+": "+(v.status==="ok"?"updated":(v.code?v.code+": ":"")+(v.message||v.status))).join(" · ");await refresh();}catch(e){$("refresh-status").textContent="Refresh blocked: "+esc(e.message);}finally{if(b)b.disabled=false;}}
$("refresh-all").addEventListener("click",()=>runRefresh("all"));
document.addEventListener("click",e=>{const b=e.target.closest("[data-refresh-scope]");if(b){b.disabled=true;runRefresh(b.dataset.refreshScope).finally(()=>b.disabled=false);}});
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;let voice=null;
function speak(text){if(!("speechSynthesis" in window)||!("SpeechSynthesisUtterance" in window))return;window.speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(text);utterance.rate=1;window.speechSynthesis.speak(utterance);}
$("voice-toggle").addEventListener("click",()=>{const out=$("voice-status");out.hidden=false;if(!SR){out.textContent="Browser voice recognition unavailable; use Chrome or Edge.";speak("Voice recognition is unavailable in this browser.");return;}if(voice){voice.stop();voice=null;return;}voice=new SR();voice.lang=navigator.language||"en-US";voice.onstart=()=>{out.textContent="Listening for dashboard commands…";speak("Quantum AI voice control is ready.");};voice.onend=()=>{voice=null;};voice.onerror=e=>{out.textContent="Voice error: "+esc(e.error);speak("Voice command failed.");};voice.onresult=e=>{const c=e.results[0][0].transcript.toLowerCase();out.textContent="Heard: "+c;
 if(/refresh all|refresh dashboard/.test(c)){speak("Refreshing all connected sources.");return runRefresh("all");}
 if(/refresh (calendar|schedule|meetings)/.test(c)){speak("Refreshing Google Calendar.");return runRefresh("calendar");}
 if(/refresh (inbox|sent|mail)/.test(c)){speak("Refreshing the mailbox.");return runRefresh("mail");}
 if(/what meetings|show meetings|today.s schedule/.test(c)){const count=document.querySelectorAll("#upcoming-table tbody tr").length;const message=count?("There are "+count+" upcoming meetings in the loaded schedule."): "There are no upcoming meetings in the loaded schedule.";out.textContent=message;speak(message);document.querySelector('[data-tab="upcoming"]').click();return;}
 if(/join meeting|attend meeting|start meeting/.test(c)){const message="Live meeting joining is not enabled in this dashboard. The authenticated Vexa and Google admission acceptance gates must pass first.";out.textContent=message;speak(message);return;}
 const t=["overview","inbox","sent","pipeline","upcoming","attendance","reports","integrations","health"].find(x=>c.includes(x));
 if(t){document.querySelector('[data-tab="'+t+'"]').click();const message="Opening "+t+".";out.textContent=message;speak(message);return;}
 out.textContent="Try: refresh all, refresh calendar, open inbox, show meetings, open reports.";speak("I did not recognize that command.");};voice.start();});
async function refreshRoster(){
 const target=$("live-roster");
 if(!target)return;
 try{
  const response=await quantumFetch("/api/participant-roster",{cache:"no-store"});
  if(!response.ok)throw Error("roster unavailable");
  const data=await response.json();
  if(!data.active){target.innerHTML='<div class="empty">No active consented meeting capture.</div>';return;}
  const participants=(data.participants||[]).map(item=>{
   const attribution=item.speaker_attribution_confirmed===true && item.attribution_basis==="founder_live_confirmation"
    ? '<span class="tag">Founder-confirmed speaker mapping</span>'
    : '<span class="tag">Speaker identity unverified</span>';
   return '<div class="row"><div><b>'+esc(item.display_label||"Unknown participant")+'</b><div class="muted">'+esc(item.identity_kind||"unknown participant type")+'</div></div><div>'+(item.signed_in_user_resource_present?'Google user resource present':'Display label only')+' · '+attribution+'</div></div>';
  }).join('')||'<div class="empty">No participant entries returned yet.</div>';
  target.innerHTML='<div class="row"><b>'+esc(data.meeting_title||"Active meeting")+'</b><span class="muted">Updated '+date(data.observed_at)+'</span></div>'+participants;
 }catch(_error){target.innerHTML='<div class="empty">Live participant roster is unavailable.</div>';}
}
refresh();setInterval(refresh,15000);refreshRoster();setInterval(refreshRoster,5000);loadIntegrations();setInterval(loadIntegrations,5000);
$("message-close").addEventListener("click",()=>{$("message-detail").hidden=true;});
document.addEventListener("click",async event=>{
 const view=event.target.closest("[data-view-mail]");
 const delegate=event.target.closest("[data-delegate-mode]");
 const delegateEmail=event.target.closest("[data-delegate-email-mode]");
 const revoke=event.target.closest("[data-revoke-event-id]");
 if(view){
  view.disabled=true;
  $("message-detail").hidden=false;
  $("message-detail-content").innerHTML='<div class="muted">Loading selected message from the mailbox using read-only access…</div>';
  $("message-detail").scrollIntoView({behavior:"smooth",block:"start"});
  try{
   const params=new URLSearchParams({folder:view.dataset.folder,uid:view.dataset.uid});
   const response=await quantumFetch("/api/message?"+params.toString(),{cache:"no-store"});
   const message=await response.json();
   if(!response.ok)throw Error(message.error||"Message is unavailable");
   const attachments=(message.attachments||[]).map(item=>
    '<div class="panel" style="margin:8px 0"><b>'+esc(item.filename||"Attachment")+'</b><div class="muted">'+esc(item.content_type)+' · '+esc(item.size_bytes)+' bytes · '+esc(item.extraction_status)+'</div>'+
    (item.extracted_text?'<pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+esc(item.extracted_text)+'</pre>':'<div class="muted">No safe text extraction available.</div>')+'</div>'
   ).join('')||'<div class="muted">No attachments.</div>';
   $("message-detail-content").innerHTML=
    '<div class="row"><span>Folder</span><b>'+esc(message.folder)+'</b></div>'+
    '<div class="row"><span>From</span><b>'+esc(message.sender)+'</b></div>'+
    '<div class="row"><span>To / Cc</span><b>'+esc((message.recipients||[]).join(", "))+'</b></div>'+
    '<div class="row"><span>Date</span><b>'+esc(message.date)+'</b></div>'+
    '<h3>'+esc(message.subject)+'</h3><pre style="white-space:pre-wrap;overflow-wrap:anywhere">'+esc(message.body_text||"No text body.")+'</pre>'+
    '<h3>Attachments</h3>'+attachments+
    '<div class="muted">'+esc(message.retention)+'</div>';
  }catch(error){$("message-detail-content").innerHTML='<div class="notice">'+esc(error.message)+'</div>';}
  finally{view.disabled=false;}
  return;
 }
 if(!delegate&&!delegateEmail&&!revoke)return;
 const button=delegate||delegateEmail||revoke;
 button.disabled=true;
 const endpoint=delegate?"/api/attendance/delegate":(
  delegateEmail?"/api/attendance/delegate-email":"/api/attendance/revoke"
 );
 const payload=delegate?{event_id:delegate.dataset.eventId,mode:delegate.dataset.delegateMode}:(
  delegateEmail?{event_key:delegateEmail.dataset.eventKey,mode:delegateEmail.dataset.delegateEmailMode}:{
   event_id:revoke.dataset.revokeEventId
  }
 );
 try{
  const response=await quantumFetch(endpoint,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const result=await response.json();
  if(!response.ok)throw Error(result.error||"Action rejected");
  await refresh();
 }catch(error){alert("Attendance instruction was not changed: "+error.message);button.disabled=false;}
});

document.addEventListener("click",async event=>{
 const link=event.target.closest("a[data-native-report-download]");
 if(!link)return;
 event.preventDefault();
 try{
  const response=await quantumFetch(link.getAttribute("href"),{cache:"no-store"});
  if(!response.ok)throw Error("Private report download was denied.");
  const blob=await response.blob(),objectUrl=URL.createObjectURL(blob);
  const download=document.createElement("a");
  download.href=objectUrl;download.download=link.dataset.nativeReportDownload||"quantum-ai-report";
  document.body.appendChild(download);download.click();download.remove();
  URL.revokeObjectURL(objectUrl);
 }catch(error){alert("Report download blocked: "+error.message);}
});
</script></body></html>"""


class LocalDashboardServer:
    def __init__(self, *, mail_monitor=None, meeting_registry=None, attendance_store=None,
                 calendar_db_path=None, reports_dir=None, audit_path=None, mailbox=None, port=8765,
                 authorization_verifier=None):
        if isinstance(port, bool) or not isinstance(port, int) or not (port == 0 or 1024 <= port <= 65535):
            raise ValueError("Dashboard port must be zero (ephemeral) or between 1024 and 65535.")
        self.mail_monitor = mail_monitor or HostingerMailboxMonitor()
        self.meeting_registry = meeting_registry or MeetingRegistry()
        self.calendar_db_path = Path(calendar_db_path or _default_calendar_db())
        self.reports_dir = Path(reports_dir or _default_reports_dir()).expanduser()
        self.audit_path = Path(audit_path or _default_audit_path()).expanduser()
        self.attendance_store = attendance_store or AttendanceIntentStore(calendar_db_path=self.calendar_db_path)
        try:
            saved_mail_settings = mailbox_settings_from_vault()
        except Exception:
            saved_mail_settings = {"mailbox": "contact@prabhat.online", "username": "contact@prabhat.online"}
        self.mailbox = mailbox or os.environ.get("QUANTUM_MAIL_ADDRESS", "").strip() or saved_mail_settings["mailbox"]
        self.port = port
        self.authorization_verifier = authorization_verifier
        if self.authorization_verifier is None:
            encoded_verification_key = os.environ.get("QUANTUM_DASHBOARD_VERIFICATION_KEY", "").strip()
            if encoded_verification_key:
                from .dashboard_auth import DashboardRequestVerifier, decode_public_key
                try:
                    self.authorization_verifier = DashboardRequestVerifier(
                        decode_public_key(encoded_verification_key)
                    )
                except (ValueError, TypeError) as exc:
                    raise ValueError("Native dashboard verification key is invalid; refusing to start.") from exc
        self._sync_lock = threading.Lock()
        self._sync_stop = threading.Event()
        self._integration_connect_lock = threading.Lock()
        self._google_connect_lock = threading.Lock()
        self._mail_connect_status = {"status": "not_checked"}
        self._google_connect_status = {"status": "not_checked"}
        # Browser polling must not repeatedly invoke macOS Keychain.
        self._integration_status_cache = None
        self._integration_status_cache_at = 0.0
        self._integration_status_lock = threading.Lock()
        self._sync_status = {"status": "idle", "updated_at": None, "sources": {}}
        try:
            interval = int(os.environ.get("QUANTUM_DASHBOARD_SYNC_INTERVAL_SECONDS", "300"))
        except ValueError:
            interval = 300
        self.sync_interval_seconds = max(60, min(interval, 3600))


    def _request_is_authorized(self, *, method, target, body, authorization):
        """Fail closed for every protected request unless a native broker proof verifies."""
        if self.authorization_verifier is None:
            return False
        from .dashboard_auth import DashboardAuthorizationError
        try:
            self.authorization_verifier.verify(
                method=method, target=target, body=body, authorization=authorization or "",
            )
            return True
        except DashboardAuthorizationError:
            return False

    def _append_report_audit_event(self, event_type, source_name: str, reason_code: str) -> bool:
        """Append metadata-only founder report activity; block the mutation on audit failure."""
        import hashlib
        import stat
        from .audit import new_audit_event
        from .audit_ledger import AppendOnlyAuditLedger

        try:
            path = self.audit_path
            if path.is_symlink():
                return False
            parent = path.parent
            parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            resolved_parent = parent.resolve(strict=True)
            parent_info = resolved_parent.stat()
            if (
                not stat.S_ISDIR(parent_info.st_mode)
                or stat.S_IMODE(parent_info.st_mode) & 0o077
                or (hasattr(os, "getuid") and parent_info.st_uid != os.getuid())
            ):
                return False
            if path.exists():
                info = path.stat(follow_symlinks=False)
                if (
                    not stat.S_ISREG(info.st_mode)
                    or stat.S_IMODE(info.st_mode) & 0o077
                    or (hasattr(os, "getuid") and info.st_uid != os.getuid())
                ):
                    return False
            ledger = AppendOnlyAuditLedger(path)
            # Verify the entire chain before any new report-review mutation.
            ledger.verify()
            opaque_report_ref = hashlib.sha256(source_name.encode("utf-8")).hexdigest()
            event = new_audit_event(
                event_type,
                "local-dashboard-report-review",
                opaque_report_ref,
                "founder",
                reason_code,
            )
            ledger.append(event)
            return True
        except Exception:
            return False

    def _invalidate_integration_status_cache(self):
        with self._integration_status_lock:
            self._integration_status_cache = None
            self._integration_status_cache_at = 0.0

    def _integration_status(self):
        import copy
        import time

        # Serialize cache misses as well as cache hits: concurrent poll requests
        # must not fan out into simultaneous Keychain reads.
        with self._integration_status_lock:
            now = time.monotonic()
            if self._integration_status_cache is not None and now - self._integration_status_cache_at < 30:
                return copy.deepcopy(self._integration_status_cache)

            from .mail_intelligence import mailbox_credential_is_configured, mailbox_settings_from_vault
            from .google_oauth import google_connection_status
            try:
                settings = mailbox_settings_from_vault()
            except Exception:
                settings = {"mailbox": self.mailbox, "username": self.mailbox}
            mail_saved = mailbox_credential_is_configured(self.mailbox)
            mail_connect_status = dict(self._mail_connect_status)
            if mail_connect_status.get("status") == "not_checked":
                mail_connect_status["status"] = "credential_saved" if mail_saved else "not_connected"
            mail = {
                "provider": "Hostinger IMAP",
                "mailbox": self.mailbox,
                "username": settings.get("username", self.mailbox) if settings.get("mailbox") == self.mailbox else self.mailbox,
                "credential_saved": mail_saved,
                **mail_connect_status,
            }
            google = {**google_connection_status(), **self._google_connect_status}
            if google.get("connected") and google.get("status") == "not_checked":
                google["status"] = "connected"
            if not google.get("connected") and google.get("status") == "not_checked":
                google["status"] = "not_connected"
            google.setdefault("provider", "Google Calendar")
            status = {"mail": mail, "google_calendar": google}
            self._integration_status_cache = copy.deepcopy(status)
            self._integration_status_cache_at = time.monotonic()
            return status

    def _run_hostinger_connection_check(self):
        try:
            sources = self._sync_sources("mail")
            result = sources.get("mail", {})
            state = result.get("status")
            if state == "ok":
                self._mail_connect_status = {
                    "status": "connected",
                    "message": "Hostinger IMAPS authentication and read-only synchronization succeeded.",
                    "messages_scanned": result.get("messages_scanned", 0),
                    "backlog": bool(result.get("backlog")),
                }
            elif state == "partial":
                self._mail_connect_status = {
                    "status": "backfill_pending",
                    "message": "Hostinger is connected; initial mailbox backfill remains.",
                    "messages_scanned": result.get("messages_scanned", 0),
                    "backlog": True,
                }
            else:
                self._mail_connect_status = {
                    "status": "failed", "code": result.get("code", "mail_sync_failed"),
                    "message": result.get("message", "Hostinger synchronization failed."),
                }
        except Exception as exc:
            self._mail_connect_status = {
                "status": "failed", "code": type(exc).__name__[:80],
                "message": "Hostinger connection test failed; inspect local redacted logs.",
            }
        finally:
            self._invalidate_integration_status_cache()
            self._integration_connect_lock.release()

    def _run_google_connection(self, client_id, client_secret):
        try:
            from .google_oauth import GoogleTokenProvider
            provider = GoogleTokenProvider(client_id, client_secret)
            provider.login(timeout_seconds=180)
            identity = provider.verify_identity()
            sources = self._sync_sources("calendar")
            result = sources.get("calendar", {})
            if result.get("status") == "ok":
                self._google_connect_status = {
                    "status": "connected", "connected": True, "email": identity["email"],
                    "events_seen": result.get("events_seen", 0),
                    "message": "Google identity verified and read-only Calendar sync succeeded.",
                }
            else:
                self._google_connect_status = {
                    "status": "authorized_sync_blocked", "connected": True, "email": identity["email"],
                    "code": result.get("code", "calendar_sync_failed"),
                    "message": result.get("message", "OAuth succeeded but Calendar synchronization failed."),
                }
        except Exception as exc:
            self._google_connect_status = {
                "status": "failed", "connected": False, "code": type(exc).__name__[:80],
                "message": "Google authorization did not complete; inspect local application status.",
            }
        finally:
            self._invalidate_integration_status_cache()
            self._google_connect_lock.release()

    def _sync_sources(self, scope="all"):
        if not self._sync_lock.acquire(blocking=False):
            return {"busy": {"status": "skipped", "message": "A synchronization is already running."}}
        sources = {}
        try:
            if scope in {"all", "mail"}:
                try:
                    result = self.mail_monitor.scan_until_caught_up(mailbox=self.mailbox, max_scans=3)
                    backlog_message = (
                        "Mailbox backfill remains; refresh again or run quantum-ai mail catch-up."
                        if result.backlog else None
                    )
                    sources["mail"] = {
                        "status": "partial" if result.backlog else "ok",
                        "messages_scanned": result.messages_scanned,
                        "meeting_candidates": result.meeting_candidates,
                        "scans": result.scans,
                        "backlog": result.backlog,
                        **({"message": backlog_message} if backlog_message else {}),
                    }
                except Exception as exc:
                    from .mail_intelligence import MailIntelligenceError
                    # MailIntelligenceError messages are deliberately sanitized by
                    # the adapter. Preserve actionable configuration/IMAP feedback;
                    # never expose arbitrary connector exception text or credentials.
                    sources["mail"] = {
                        "status": "blocked",
                        "code": type(exc).__name__,
                        "message": str(exc) if isinstance(exc, MailIntelligenceError)
                                   else "Mailbox synchronization failed; inspect the local redacted logs.",
                    }
            if scope in {"all", "calendar"}:
                try:
                    from .google_oauth import GoogleTokenProvider
                    from .google_calendar import GoogleCalendarSync
                    # OAuth client configuration and refresh credentials are stored
                    # together in the OS keyring by the supported login flow. Do not
                    # require operators to re-export secrets into the dashboard shell.
                    provider = GoogleTokenProvider.from_vault()
                    provider.verify_identity()
                    result = GoogleCalendarSync(provider.access_token, database_path=self.calendar_db_path).sync()
                    sources["calendar"] = {"status": "ok", "events_seen": result.events_seen,
                        "active_events": result.active_events, "cancelled_events": result.cancelled_events}
                except Exception as exc:
                    from .google_oauth import GoogleOAuthError
                    from .google_calendar import GoogleCalendarError
                    # Only the OAuth and Calendar adapters expose deliberately
                    # sanitized RuntimeError subclasses. Never echo arbitrary errors.
                    safe_error = isinstance(exc, (GoogleOAuthError, GoogleCalendarError))
                    sources["calendar"] = {
                        "status": "blocked",
                        "code": type(exc).__name__[:80],
                        "message": str(exc) if safe_error
                                   else "Google Calendar synchronization failed; inspect local redacted logs.",
                    }
            failed = any(item.get("status") not in {"ok"} for item in sources.values())
            self._sync_status = {
                "status": "partial" if failed else "complete",
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "sources": sources,
            }
            return sources
        finally:
            self._sync_lock.release()

    def _background_sync_loop(self):
        while not self._sync_stop.is_set():
            self._sync_sources("all")
            if self._sync_stop.wait(self.sync_interval_seconds):
                break

    def serve_forever(self):
        if self.authorization_verifier is None:
            raise RuntimeError(
                "legacy dashboard HTTP server is disabled without native dashboard authorization"
            )
        outer = self
        class Handler(BaseHTTPRequestHandler):
            def _headers(self, content_type):
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Security-Policy",
                                 "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                 "script-src 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
                self.end_headers()

            def _native_authorization_header(self):
                from .dashboard_auth import AUTHORIZATION_HEADER
                values = self.headers.get_all(AUTHORIZATION_HEADER, [])
                return values[0] if len(values) == 1 else ""

            def _json_response(self, status, value):
                body = json.dumps(value, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.headers.get("Transfer-Encoding") or self.headers.get("Content-Length", "0") not in {"0", ""}:
                    self.send_error(400)
                    return
                host = self.headers.get("Host", "")
                if host not in {f"127.0.0.1:{outer.port}", f"localhost:{outer.port}"}:
                    self.send_error(403)
                    return
                request_path = urlsplit(self.path).path
                from .dashboard_auth import PROTECTED_ROUTES, AUTHORIZATION_HEADER
                if request_path in PROTECTED_ROUTES["GET"] and not outer._request_is_authorized(
                    method="GET", target=self.path, body=b"",
                    authorization=self._native_authorization_header(),
                ):
                    self.send_error(403, "Native Quantum-AI authorization required")
                    return
                if request_path == "/":
                    self._headers("text/html; charset=utf-8")
                    self.wfile.write(_PAGE.encode("utf-8"))
                    return
                if urlsplit(self.path).path == "/api/sync-status":
                    self._headers("application/json; charset=utf-8")
                    self.wfile.write(json.dumps(outer._sync_status, ensure_ascii=False).encode("utf-8"))
                    return
                if urlsplit(self.path).path == "/api/integrations/status":
                    self._headers("application/json; charset=utf-8")
                    self.wfile.write(json.dumps(outer._integration_status(), ensure_ascii=False).encode("utf-8"))
                    return
                if urlsplit(self.path).path == "/api/participant-roster":
                    try:
                        from .participant_roster_state import ParticipantRosterStateStore
                        snapshot = ParticipantRosterStateStore().snapshot()
                    except Exception:
                        snapshot = {"active": False, "meeting_title": None, "observed_at": None, "participants": []}
                    self._headers("application/json; charset=utf-8")
                    self.wfile.write(json.dumps(snapshot, ensure_ascii=False).encode("utf-8"))
                    return
                if urlsplit(self.path).path == "/api/message":
                    from urllib.parse import parse_qs
                    from .mail_intelligence import MailIntelligenceError
                    params = parse_qs(urlsplit(self.path).query, keep_blank_values=False)
                    try:
                        folder = params.get("folder", [""])[0]
                        uid = params.get("uid", [""])[0]
                        if not folder or not uid:
                            raise ValueError("folder and uid are required.")
                        # fetch_message obtains UIDVALIDITY from the persisted mailbox
                        # index and compares it to the live folder before BODY.PEEK.
                        result = outer.mail_monitor.fetch_message(
                            mailbox=outer.mailbox, folder=folder, uid=uid,
                        )
                    except (ValueError, TypeError) as exc:
                        self.send_error(400, str(exc))
                        return
                    except MailIntelligenceError as exc:
                        response = json.dumps({"error": str(exc)}).encode("utf-8")
                        self.send_response(422)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("X-Content-Type-Options", "nosniff")
                        self.end_headers()
                        self.wfile.write(response)
                        return
                    except Exception:
                        response = json.dumps({"error": "The selected message could not be fetched safely."}).encode("utf-8")
                        self.send_response(422)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("X-Content-Type-Options", "nosniff")
                        self.end_headers()
                        self.wfile.write(response)
                        return
                    response = json.dumps(result, ensure_ascii=False).encode("utf-8")
                    self._headers("application/json; charset=utf-8")
                    self.wfile.write(response)
                    return
                if urlsplit(self.path).path == "/api/messages":
                    from urllib.parse import parse_qs
                    params = parse_qs(urlsplit(self.path).query, keep_blank_values=False)
                    try:
                        folder_role = params.get("folder", ["inbox"])[0]
                        page = int(params.get("page", ["1"])[0])
                        query = params.get("q", [""])[0]
                        result = outer.mail_monitor.list_messages(
                            mailbox=outer.mailbox, folder_role=folder_role,
                            query=query, page=page, per_page=50,
                        )
                    except (ValueError, TypeError) as exc:
                        self.send_error(400, str(exc))
                        return
                    response = json.dumps(result, ensure_ascii=False).encode("utf-8")
                    self._headers("application/json; charset=utf-8")
                    self.wfile.write(response)
                    return
                if urlsplit(self.path).path == "/api/reports":
                    result = {"reports": list_report_metadata(outer.reports_dir)}
                    self._headers("application/json; charset=utf-8")
                    self.wfile.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
                    return
                if urlsplit(self.path).path == "/api/reports/detail":
                    from urllib.parse import parse_qs
                    params = parse_qs(urlsplit(self.path).query, keep_blank_values=False)
                    names = params.get("name", [])
                    if len(names) != 1:
                        self.send_error(400)
                        return
                    loaded = load_private_report_json(outer.reports_dir, names[0])
                    if loaded is None:
                        self.send_error(404)
                        return
                    _, report_payload, _ = loaded
                    self._json_response(200, {"name": names[0], "report": report_payload})
                    return
                if urlsplit(self.path).path == "/api/reports/download":
                    from urllib.parse import parse_qs, quote
                    import mimetypes
                    import stat
                    fetch_site = self.headers.get("Sec-Fetch-Site")
                    request_origin = self.headers.get("Origin")
                    request_referer = self.headers.get("Referer")
                    request_host = self.headers.get("Host", "")
                    if fetch_site and fetch_site not in {"same-origin", "none"}:
                        self.send_error(403)
                        return
                    if request_origin and urlsplit(request_origin).netloc != request_host:
                        self.send_error(403)
                        return
                    if request_referer and urlsplit(request_referer).netloc != request_host:
                        self.send_error(403)
                        return
                    if not (fetch_site or request_origin or request_referer):
                        self.send_error(403)
                        return
                    params = parse_qs(urlsplit(self.path).query, keep_blank_values=False)
                    names = params.get("name", [])
                    report_path = resolve_private_report(outer.reports_dir, names[0]) if len(names) == 1 else None
                    if report_path is None:
                        self.send_error(404)
                        return
                    try:
                        fd = os.open(report_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                        with os.fdopen(fd, "rb") as report_file:
                            info = os.fstat(report_file.fileno())
                            if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
                                self.send_error(404)
                                return
                            self.send_response(200)
                            self.send_header("Content-Type", mimetypes.guess_type(report_path.name)[0] or "application/octet-stream")
                            self.send_header("Content-Length", str(info.st_size))
                            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(report_path.name))
                            self.send_header("Cache-Control", "no-store")
                            self.send_header("X-Content-Type-Options", "nosniff")
                            self.send_header("Referrer-Policy", "no-referrer")
                            self.end_headers()
                            while True:
                                chunk = report_file.read(64 * 1024)
                                if not chunk:
                                    break
                                self.wfile.write(chunk)
                    except (OSError, ValueError):
                        self.send_error(404)
                    return
                if urlsplit(self.path).path == "/api/snapshot":
                    snapshot = build_dashboard_snapshot(
                        mailbox=outer.mailbox, mail_monitor=outer.mail_monitor,
                        meeting_registry=outer.meeting_registry,
                        attendance_store=outer.attendance_store,
                        calendar_db_path=outer.calendar_db_path,
                        audit_path=outer.audit_path,
                    )
                    raw = json.dumps(snapshot, ensure_ascii=False).encode("utf-8")
                    self._headers("application/json; charset=utf-8")
                    self.wfile.write(raw)
                    return
                self.send_error(404)

            def do_POST(self):
                host = self.headers.get("Host", "")
                allowed_hosts = {f"127.0.0.1:{outer.port}", f"localhost:{outer.port}"}
                allowed_origins = {f"http://127.0.0.1:{outer.port}", f"http://localhost:{outer.port}"}
                if host not in allowed_hosts or self.headers.get("Origin") not in allowed_origins:
                    self.send_error(403)
                    return
                if self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
                    self.send_error(415)
                    return
                raw_length = self.headers.get("Content-Length", "")
                if self.headers.get("Transfer-Encoding") or not raw_length.isdigit() or int(raw_length) > 16384:
                    self.send_error(413)
                    return
                try:
                    raw_body = self.rfile.read(int(raw_length))
                    if len(raw_body) != int(raw_length):
                        self.send_error(400)
                        return
                    path = urlsplit(self.path).path
                    from .dashboard_auth import AUTHORIZATION_HEADER
                    if (path == "/api" or path.startswith("/api/")) and not outer._request_is_authorized(
                        method="POST", target=self.path, body=raw_body,
                        authorization=self._native_authorization_header(),
                    ):
                        self.send_error(403, "Native Quantum-AI authorization required")
                        return
                    payload = json.loads(raw_body.decode("utf-8"))
                    if not isinstance(payload, dict):
                        raise ValueError()

                    if path == "/api/reports/correct":
                        required = {"source_name", "source_ref", "replacement", "kind", "founder_note"}
                        if set(payload) != required:
                            self._json_response(400, {"ok": False, "error": "Correction request has an invalid schema."})
                            return
                        source_name = payload.get("source_name")
                        source_ref = payload.get("source_ref")
                        replacement = payload.get("replacement")
                        kind = payload.get("kind")
                        founder_note = payload.get("founder_note")
                        if (
                            not isinstance(source_ref, str) or not source_ref.strip() or len(source_ref) > 500
                            or (replacement is not None and (not isinstance(replacement, str) or not replacement.strip() or len(replacement) > 4000))
                            or (kind is not None and not isinstance(kind, str))
                            or not isinstance(founder_note, str) or not founder_note.strip() or len(founder_note) > 2000
                        ):
                            self._json_response(400, {"ok": False, "error": "Evidence reference, correction and founder note are required and must be bounded."})
                            return
                        loaded = load_private_report_json(outer.reports_dir, source_name)
                        if loaded is None:
                            self._json_response(404, {"ok": False, "error": "The private source report was not found."})
                            return
                        from .report_export import correct_report_json_dict, save_corrected_report_json, ReportExportError
                        source_path, report_payload, report = loaded
                        try:
                            corrected = correct_report_json_dict(
                                report_payload,
                                source_ref=source_ref,
                                replacement=replacement,
                                kind=kind,
                                founder_note=founder_note,
                            )
                            output_name = source_path.stem + "-corrected-" + str(__import__("time").time_ns()) + ".json"
                            output_path = outer.reports_dir / output_name
                            saved = save_corrected_report_json(corrected, output_path)
                        except (ReportExportError, TypeError, ValueError) as exc:
                            self._json_response(400, {"ok": False, "error": str(exc)})
                            return
                        except Exception:
                            self._json_response(500, {"ok": False, "error": "The corrected private report could not be saved."})
                            return
                        from .audit import AuditEventType
                        if not outer._append_report_audit_event(
                            AuditEventType.REPORT_CORRECTED, saved.name, "founder_report_evidence_corrected",
                        ):
                            saved.unlink(missing_ok=True)
                            self._json_response(503, {"ok": False, "error": "The private audit ledger is unavailable or invalid; no correction was retained."})
                            return
                        self._json_response(201, {
                            "ok": True,
                            "name": saved.name,
                            "review_status": corrected.get("review_status", "PENDING_FOUNDER_REVIEW"),
                            "evidence_count": len(corrected.get("evidence_register", [])),
                        })
                        return
                    if path == "/api/reports/export":
                        if set(payload) != {"name", "format"} or payload.get("format") not in {"docx", "pdf"}:
                            self._json_response(400, {"ok": False, "error": "Choose a private DOCX or PDF export format."})
                            return
                        loaded = load_private_report_json(outer.reports_dir, payload.get("name"))
                        if loaded is None:
                            self._json_response(404, {"ok": False, "error": "The private source report was not found."})
                            return
                        _, _, report = loaded
                        review_rows = tuple(report.evidence_register) + tuple(
                            item for item in report.decisions
                            if all(row.source_ref != item.source_ref for row in report.evidence_register)
                        )
                        if report.review_status != "FOUNDER_REVIEWED" or not review_rows or any(
                            not item.verified_by_founder for item in review_rows
                        ):
                            self._json_response(409, {"ok": False, "error": "Review every evidence item before exporting a reviewed DOCX/PDF."})
                            return
                        from .report_export import default_report_output_path, export_report, ReportExportError
                        try:
                            output_path = default_report_output_path(
                                report.meeting_title, payload["format"], directory=outer.reports_dir,
                            )
                            exported = export_report(report, output_path, payload["format"])
                        except (ReportExportError, TypeError, ValueError) as exc:
                            self._json_response(400, {"ok": False, "error": str(exc)})
                            return
                        except Exception:
                            self._json_response(500, {"ok": False, "error": "The private report export could not be created."})
                            return
                        from .audit import AuditEventType
                        if not outer._append_report_audit_event(
                            AuditEventType.REPORT_EXPORTED, Path(exported).name, "founder_reviewed_report_exported",
                        ):
                            Path(exported).unlink(missing_ok=True)
                            self._json_response(503, {"ok": False, "error": "The private audit ledger is unavailable or invalid; no export was retained."})
                            return
                        self._json_response(201, {"ok": True, "name": Path(exported).name, "format": payload["format"]})
                        return

                    if path == "/api/integrations/hostinger/connect":
                        if set(payload) != {"mailbox", "username", "password"}:
                            self.send_error(400); return
                        from .mail_intelligence import save_mailbox_connection
                        mailbox = payload.get("mailbox")
                        username = payload.get("username")
                        password = payload.get("password")
                        try:
                            save_mailbox_connection(mailbox, username, password)
                        except (ValueError, TypeError) as exc:
                            self._json_response(400, {"ok": False, "error": str(exc)})
                            return
                        except Exception as exc:
                            self._json_response(503, {
                                "ok": False, "error": "Secure credential storage is unavailable ("+type(exc).__name__+")."
                            })
                            return
                        outer.mailbox = mailbox.strip()
                        outer._mail_connect_status = {"status": "connecting", "message": "Read-only IMAPS test and initial backfill started."}
                        outer._invalidate_integration_status_cache()
                        if not outer._integration_connect_lock.acquire(blocking=False):
                            outer._mail_connect_status = {"status": "saved", "message": "Credential saved; another mailbox sync is already running."}
                            self._json_response(202, {"ok": True, "status": "saved"})
                            return
                        threading.Thread(
                            target=outer._run_hostinger_connection_check,
                            name="quantum-ai-hostinger-connect", daemon=True,
                        ).start()
                        self._json_response(202, {"ok": True, "status": "connecting"})
                        return
                    if path == "/api/integrations/hostinger/disconnect":
                        if payload:
                            self.send_error(400); return
                        if outer._integration_connect_lock.locked():
                            self._json_response(409, {"ok": False, "error": "Hostinger synchronization is still running."})
                            return
                        from .mail_intelligence import remove_mailbox_password
                        try:
                            remove_mailbox_password(outer.mailbox)
                        except Exception as exc:
                            self._json_response(503, {"ok": False, "error": "Could not remove local mailbox credential ("+type(exc).__name__+")."})
                            return
                        outer._mail_connect_status = {"status": "disconnected", "credential_saved": False}
                        outer._invalidate_integration_status_cache()
                        self._json_response(200, {"ok": True, "status": "disconnected"})
                        return
                    if path == "/api/integrations/google/connect":
                        if set(payload) != {"client_id", "client_secret"}:
                            self.send_error(400); return
                        client_id, client_secret = payload.get("client_id"), payload.get("client_secret")
                        try:
                            from .google_oauth import GoogleTokenProvider
                            GoogleTokenProvider(client_id, client_secret)
                        except (ValueError, TypeError) as exc:
                            self._json_response(400, {"ok": False, "error": str(exc)})
                            return
                        except Exception as exc:
                            self._json_response(503, {"ok": False, "error": "Secure credential storage is unavailable ("+type(exc).__name__+")."})
                            return
                        if not outer._google_connect_lock.acquire(blocking=False):
                            self._json_response(409, {"ok": False, "error": "A Google authorization attempt is already running."})
                            return
                        outer._google_connect_status = {"status": "connecting", "connected": False, "message": "Complete Google consent in the browser window."}
                        outer._invalidate_integration_status_cache()
                        threading.Thread(
                            target=outer._run_google_connection, args=(client_id, client_secret),
                            name="quantum-ai-google-connect", daemon=True,
                        ).start()
                        self._json_response(202, {"ok": True, "status": "connecting"})
                        return
                    if path == "/api/integrations/google/disconnect":
                        if payload:
                            self.send_error(400); return
                        if outer._google_connect_lock.locked():
                            self._json_response(409, {"ok": False, "error": "Google authorization is still running."})
                            return
                        from .google_oauth import remove_google_credentials
                        try:
                            remove_google_credentials()
                        except Exception as exc:
                            self._json_response(503, {"ok": False, "error": "Could not remove local Google credential ("+type(exc).__name__+")."})
                            return
                        outer._google_connect_status = {"status": "disconnected", "connected": False}
                        self._json_response(200, {"ok": True, "status": "disconnected"})
                        return
                    if path == "/api/refresh" and set(payload) == {"scope"} and payload["scope"] in {"all", "mail", "calendar"}:
                        sources = outer._sync_sources(payload["scope"])
                        response = json.dumps({"ok": True, "sources": sources}, ensure_ascii=False).encode("utf-8")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("X-Content-Type-Options", "nosniff")
                        self.end_headers()
                        self.wfile.write(response)
                        return
                    if path == "/api/attendance/delegate" and set(payload) == {"event_id", "mode"}:
                        result = outer.attendance_store.delegate(payload["event_id"], payload["mode"])
                    elif path == "/api/attendance/delegate-email" and set(payload) == {"event_key", "mode"}:
                        result = outer.attendance_store.delegate_mail(
                            payload["event_key"], payload["mode"], mailbox=outer.mailbox,
                        )
                    elif path == "/api/attendance/revoke" and set(payload) == {"event_id"}:
                        result = outer.attendance_store.revoke(payload["event_id"])
                    else:
                        self.send_error(404)
                        return
                    response = json.dumps({"ok": True, "result": result}, ensure_ascii=False).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(response)
                except AttendanceIntentError as exc:
                    response = json.dumps({"ok": False, "error": str(exc)}).encode("utf-8")
                    self.send_response(422)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(response)
                except (ValueError, UnicodeDecodeError, TypeError):
                    self.send_error(400)

            def log_message(self, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        self._http_server = server
        self.port = int(server.server_address[1])
        print(f"Quantum-AI local dashboard: http://127.0.0.1:{self.port}", flush=True)
        print("Loopback only; read-only Calendar/mail sync runs every {} seconds while this process is open.".format(outer.sync_interval_seconds))
        print("Attendance controls only record/revoke intents and never start a bot. Stop with Ctrl-C.")
        worker = threading.Thread(target=outer._background_sync_loop, name="quantum-ai-dashboard-sync", daemon=True)
        worker.start()
        try:
            server.serve_forever(poll_interval=0.5)
        finally:
            outer._sync_stop.set()
            worker.join(timeout=2)
            server.server_close()
