"""Read-only email polling and founder-approved, per-invitation capture scheduling."""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from .mail_intelligence import (
    HostingerReadOnlyMailbox, MailIntelligenceError, mailbox_from_environment,
)
from .meeting_invitations import MeetingRegistry, extract_meeting_invitations


class MeetingSchedulerError(RuntimeError):
    """Safe scheduler error."""


def _imap_date(value: datetime) -> str:
    # Avoid locale-dependent month names in IMAP SEARCH arguments.
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return f"{value.day:02d}-{months[value.month - 1]}-{value.year:04d}"


class MeetingEmailScheduler:
    """Polls read-only mail, persists unique events, and runs only approved events."""

    def __init__(
        self, *, registry: MeetingRegistry | None = None, mailbox=None,
        confirm: Callable[[str], str] = input, write: Callable[[str], None] = print,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        sleep: Callable[[float], None] = time.sleep, capture=None,
        reports_dir: str | Path | None = None,
    ) -> None:
        self.registry = registry or MeetingRegistry()
        self.mailbox = mailbox or HostingerReadOnlyMailbox()
        self.last_skipped_oversize = 0
        self.last_skipped_size_unavailable = 0
        self.confirm, self.write, self.clock, self.sleep = confirm, write, clock, sleep
        if capture is None:
            from .capture_runner import run_capture_command
            capture = run_capture_command
        self.capture = capture
        self.reports_dir = Path(reports_dir).expanduser() if reports_dir is not None else None

    def sync(self, *, since: str | None = None, limit: int = 100) -> tuple[int, int]:
        mailbox, username, password = mailbox_from_environment()
        if since is None:
            since = _imap_date(self.clock().astimezone(timezone.utc) - timedelta(days=30))
        messages = self.mailbox.fetch_recent(mailbox, username, password, since=since, limit=limit)
        skipped_oversize = getattr(self.mailbox, "last_skipped_oversize", 0)
        skipped_size_unavailable = getattr(self.mailbox, "last_skipped_size_unavailable", 0)
        self.last_skipped_oversize = skipped_oversize if isinstance(skipped_oversize, int) else 0
        self.last_skipped_size_unavailable = (
            skipped_size_unavailable if isinstance(skipped_size_unavailable, int) else 0
        )
        discovered = 0
        for message in messages:
            for invitation in extract_meeting_invitations(message, mailbox):
                self.registry.upsert(invitation)
                discovered += 1
        return len(messages), discovered

    def run_due_once(self) -> tuple[str, str] | None:
        now = self.clock()
        meeting = self.registry.claim_due(now=now, grace_minutes=10)
        if meeting is None:
            return None
        started = datetime.fromisoformat(meeting.starts_at.replace("Z", "+00:00"))
        duration = 60
        if meeting.ends_at:
            ended = datetime.fromisoformat(meeting.ends_at.replace("Z", "+00:00"))
            duration = max(1, min(240, int((ended - started).total_seconds() // 60) or 1))
        extension = "docx"
        try:
            from .report_export import default_report_output_path
            output = default_report_output_path(
                meeting.title or "Founder-approved client meeting",
                extension,
                directory=self.reports_dir,
            )
            output = output.with_name(
                f"meeting-{started.strftime('%Y%m%dT%H%M%S')}-{meeting.event_key[:12]}.{extension}"
            )
            self.capture(
                meeting_url=meeting.meeting_url,
                meeting_title=meeting.title or "Founder-approved client meeting",
                meeting_started_at=meeting.starts_at,
                duration_minutes=duration,
                poll_interval_seconds=3,
                output_path=str(output),
                file_format=extension,
                confirm=self.confirm,
                write=self.write,
                clock=self.clock,
                sleep=self.sleep,
            )
        except Exception as exc:
            self.registry.set_status(meeting.event_key, "failed")
            self.write(f"Meeting {meeting.event_key[:12]} failed safely ({type(exc).__name__}).")
            return meeting.event_key, "failed"
        self.registry.set_status(meeting.event_key, "completed")
        self.write(f"Meeting {meeting.event_key[:12]} capture completed; private report: {output}")
        return meeting.event_key, "completed"

    def watch(self, *, poll_seconds: int = 30) -> None:
        if not 10 <= poll_seconds <= 300:
            raise ValueError("Meeting watcher poll interval must be 10-300 seconds.")
        self.write("Meeting watcher active. Mail access is read-only; only founder-approved events can start.")
        self.write("At each approved meeting, the operator must confirm disclosure and participant consent.")
        while True:
            try:
                messages, invitations = self.sync()
                self.write(f"Mail sync: {messages} message(s), {invitations} invitation event(s).")
                self.run_due_once()
            except MailIntelligenceError as exc:
                self.write(f"Read-only mail sync unavailable: {exc}")
            self.sleep(poll_seconds)
