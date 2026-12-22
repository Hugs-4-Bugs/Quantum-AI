"""Hourly read-only Hostinger mailbox discovery with durable per-folder UID cursors."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .mail_intelligence import (
    FolderScanBatch, HostingerReadOnlyMailbox, MailIntelligenceError,
    MailboxFolder, mailbox_from_environment,
)
from .meeting_invitations import MeetingRegistry, extract_meeting_invitations


@dataclass(frozen=True, slots=True)
class MailMonitorResult:
    mailbox: str
    folders_scanned: int
    messages_scanned: int
    meeting_candidates: int
    skipped_oversize: int
    skipped_size_unavailable: int
    backlog: bool
    completed_at: str
    scans: int = 1


class HostingerMailboxMonitor:
    """Backfill and then incrementally scan Inbox + Sent without mailbox mutation.

    Raw message bodies and extracted attachment contents are processed in memory,
    then discarded. Only bounded metadata and per-folder IMAP UID cursors persist.
    """

    def __init__(
        self, *, mailbox_client=None, meeting_registry=None, database_path=None,
        page_size: int = 100, max_batches_per_folder: int = 10,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ):
        if not 1 <= page_size <= 500:
            raise ValueError("page_size must be between 1 and 500.")
        if not 1 <= max_batches_per_folder <= 25:
            raise ValueError("max_batches_per_folder must be between 1 and 25.")
        self.mailbox_client = mailbox_client or HostingerReadOnlyMailbox()
        self.meeting_registry = meeting_registry or MeetingRegistry()
        if database_path is None:
            from .storage import data_path
            database_path = data_path("mail-monitor.sqlite3")
        self.database_path = Path(database_path).expanduser()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.page_size = page_size
        self.max_batches_per_folder = max_batches_per_folder
        self.clock = clock
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS mailbox_cursors (
                mailbox TEXT NOT NULL, folder TEXT NOT NULL, uidvalidity TEXT NOT NULL,
                last_uid INTEGER NOT NULL, updated_at TEXT NOT NULL,
                PRIMARY KEY(mailbox,folder))""")
            db.execute("""CREATE TABLE IF NOT EXISTS mailbox_messages (
                mailbox TEXT NOT NULL, folder TEXT NOT NULL, uidvalidity TEXT NOT NULL,
                uid TEXT NOT NULL, role TEXT NOT NULL, sender TEXT NOT NULL,
                recipients_json TEXT NOT NULL, subject TEXT NOT NULL, message_date TEXT NOT NULL,
                attachments_json TEXT NOT NULL, meeting_candidate INTEGER NOT NULL,
                scanned_at TEXT NOT NULL,
                PRIMARY KEY(mailbox,folder,uidvalidity,uid))""")
            db.execute("""CREATE TABLE IF NOT EXISTS mailbox_monitor_state (
                mailbox TEXT PRIMARY KEY, last_scan_at TEXT NOT NULL, status TEXT NOT NULL,
                folder_count INTEGER NOT NULL, messages_scanned INTEGER NOT NULL,
                meeting_candidates INTEGER NOT NULL, skipped_oversize INTEGER NOT NULL,
                skipped_size_unavailable INTEGER NOT NULL, backlog INTEGER NOT NULL,
                error_code TEXT NOT NULL)""")
        try:
            self.database_path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=10)
        db.execute("PRAGMA secure_delete=ON")
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def _cursor(self, mailbox: str, folder: str) -> tuple[str | None, int]:
        with self._connect() as db:
            row = db.execute(
                "SELECT uidvalidity,last_uid FROM mailbox_cursors WHERE mailbox=? AND folder=?",
                (mailbox.casefold(), folder),
            ).fetchone()
        return (row["uidvalidity"], row["last_uid"]) if row else (None, 0)

    def _persist_batch(self, mailbox: str, folder: MailboxFolder, batch: FolderScanBatch,
                       *, expected_uidvalidity: str | None, previous_uid: int,
                       candidate_uids: set[str]) -> None:
        now = self.clock().astimezone(timezone.utc).isoformat()
        with self._connect() as db:
            # UIDVALIDITY changes reset the current cursor but old message metadata
            # remains keyed by the old UIDVALIDITY for historical traceability.
            if expected_uidvalidity and expected_uidvalidity != batch.uidvalidity:
                previous_uid = 0
            for message in batch.messages:
                attachments = [{
                    "filename": item.filename[:180],
                    "content_type": item.content_type[:120],
                    "size_bytes": item.size_bytes,
                    "extraction_status": item.extraction_status[:80],
                } for item in message.attachments[:100]]
                db.execute("""INSERT INTO mailbox_messages VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(mailbox,folder,uidvalidity,uid) DO UPDATE SET
                    role=excluded.role,sender=excluded.sender,recipients_json=excluded.recipients_json,
                    subject=excluded.subject,message_date=excluded.message_date,
                    attachments_json=excluded.attachments_json,meeting_candidate=excluded.meeting_candidate,
                    scanned_at=excluded.scanned_at""",
                    (mailbox.casefold(), folder.name, batch.uidvalidity, message.uid, folder.role,
                     message.sender[:254], json.dumps(message.recipients[:100]),
                     message.subject[:500], message.date[:80], json.dumps(attachments),
                     int(message.uid in candidate_uids), now))
            next_uid = max(previous_uid, batch.last_uid_scanned)
            db.execute("""INSERT INTO mailbox_cursors VALUES (?,?,?,?,?)
                ON CONFLICT(mailbox,folder) DO UPDATE SET uidvalidity=excluded.uidvalidity,
                last_uid=excluded.last_uid,updated_at=excluded.updated_at""",
                (mailbox.casefold(), folder.name, batch.uidvalidity, next_uid, now))

    def _record_failure(self, mailbox: str, error: Exception) -> None:
        """Expose a failed scan without persisting secret-bearing exception messages."""
        failed_at = self.clock().astimezone(timezone.utc).isoformat()
        error_code = type(error).__name__[:80]
        with self._connect() as db:
            existing = db.execute(
                "SELECT mailbox FROM mailbox_monitor_state WHERE mailbox=?",
                (mailbox.casefold(),),
            ).fetchone()
            if existing:
                db.execute("""UPDATE mailbox_monitor_state
                    SET last_scan_at=?, status='failed', error_code=?
                    WHERE mailbox=?""", (failed_at, error_code, mailbox.casefold()))
            else:
                db.execute("""INSERT INTO mailbox_monitor_state
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (mailbox.casefold(), failed_at, "failed", 0, 0, 0, 0, 0, 0, error_code))

    def forget_mailbox_index(self, mailbox: str) -> dict[str, int]:
        """Delete one mailbox's persisted discovery metadata without touching IMAP.

        This removes only the local Quantum-AI index/cursors/status rows. It does
        not delete or alter messages at Hostinger, meeting-intent records, reports,
        external backups, or other mailboxes. SQLite secure_delete plus VACUUM
        reduces recoverable deleted page content in this database; filesystem and
        backup-level erasure still depends on the host's storage/backup policy.
        """
        if not isinstance(mailbox, str) or not mailbox.strip() or len(mailbox) > 254:
            raise ValueError("A valid mailbox address is required.")
        normalized = mailbox.strip().casefold()
        if any(ord(char) < 32 or ord(char) == 127 for char in normalized):
            raise ValueError("Mailbox address contains invalid control characters.")
        with self._connect() as db:
            messages = db.execute(
                "DELETE FROM mailbox_messages WHERE mailbox=?", (normalized,)
            ).rowcount
            cursors = db.execute(
                "DELETE FROM mailbox_cursors WHERE mailbox=?", (normalized,)
            ).rowcount
            states = db.execute(
                "DELETE FROM mailbox_monitor_state WHERE mailbox=?", (normalized,)
            ).rowcount
        # Compact the local SQLite file after the deletion transaction. Do not
        # expose SQL/OS errors as success; caller must report deletion failure.
        with self._connect() as db:
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            db.execute("VACUUM")
        return {
            "messages_deleted": max(0, messages),
            "cursors_deleted": max(0, cursors),
            "states_deleted": max(0, states),
        }

    def scan_once(self, *, mailbox: str | None = None, username: str | None = None,
                  password: str | None = None) -> MailMonitorResult:
        if mailbox is None or username is None or password is None:
            env_mailbox, env_username, env_password = mailbox_from_environment()
            mailbox = mailbox or env_mailbox
            username = username or env_username
            password = password or env_password
        if not mailbox or not username or not password:
            raise MailIntelligenceError("Mailbox credentials are not configured.")
        started_at = self.clock().astimezone(timezone.utc)
        try:
            folders = self.mailbox_client.list_relevant_folders(mailbox, username, password)
            scanned = candidates = skipped_oversize = skipped_size_unavailable = 0
            backlog = False
            for folder in folders:
                saved_uidvalidity, after_uid = self._cursor(mailbox, folder.name)
                for _ in range(self.max_batches_per_folder):
                    batch = self.mailbox_client.fetch_after_uid(
                        mailbox, username, password, folder=folder,
                        after_uid=after_uid, limit=self.page_size,
                        expected_uidvalidity=saved_uidvalidity,
                    )
                    previous = 0 if saved_uidvalidity and saved_uidvalidity != batch.uidvalidity else after_uid
                    candidate_uids: set[str] = set()
                    for message in batch.messages:
                        invitations = extract_meeting_invitations(message, mailbox)
                        for invitation in invitations:
                            self.meeting_registry.upsert(invitation)
                        if invitations:
                            candidate_uids.add(message.uid)
                    batch_candidates = len(candidate_uids)
                    self._persist_batch(
                        mailbox, folder, batch,
                        expected_uidvalidity=saved_uidvalidity,
                        previous_uid=previous,
                        candidate_uids=candidate_uids,
                    )
                    saved_uidvalidity, after_uid = batch.uidvalidity, batch.last_uid_scanned
                    scanned += len(batch.messages)
                    candidates += batch_candidates
                    skipped_oversize += batch.skipped_oversize
                    skipped_size_unavailable += batch.skipped_size_unavailable
                    if batch.last_uid_scanned <= previous:
                        if batch.has_more:
                            backlog = True
                        break
                    if not batch.has_more:
                        break
                else:
                    backlog = True
                # If the final batch exactly filled the limit, one more empty query is
                # needed to determine whether a backlog remains; fetch_after_uid reports it.
        except Exception as exc:
            self._record_failure(mailbox, exc)
            raise
        completed_at = self.clock().astimezone(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute("""INSERT INTO mailbox_monitor_state VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(mailbox) DO UPDATE SET last_scan_at=excluded.last_scan_at,
                status=excluded.status,folder_count=excluded.folder_count,
                messages_scanned=excluded.messages_scanned,meeting_candidates=excluded.meeting_candidates,
                skipped_oversize=excluded.skipped_oversize,
                skipped_size_unavailable=excluded.skipped_size_unavailable,
                backlog=excluded.backlog,error_code=excluded.error_code""",
                (mailbox.casefold(), completed_at, "healthy", len(folders), scanned, candidates,
                 skipped_oversize, skipped_size_unavailable, int(backlog), ""))
        return MailMonitorResult(mailbox, len(folders), scanned, candidates,
                                 skipped_oversize, skipped_size_unavailable, backlog, completed_at)


    def scan_until_caught_up(
        self, *, mailbox: str | None = None, username: str | None = None,
        password: str | None = None, max_scans: int = 10,
    ) -> MailMonitorResult:
        """Resume bounded Inbox/Sent scans until caught up or a safety limit is reached."""
        if isinstance(max_scans, bool) or not isinstance(max_scans, int) or not 1 <= max_scans <= 25:
            raise ValueError("max_scans must be an integer between 1 and 25.")
        if mailbox is None or username is None or password is None:
            env_mailbox, env_username, env_password = mailbox_from_environment()
            mailbox = mailbox or env_mailbox
            username = username or env_username
            password = password or env_password
        if not mailbox or not username or not password:
            raise MailIntelligenceError("Mailbox credentials are not configured.")

        def cursor_state() -> tuple[tuple[str, str, int], ...]:
            with self._connect() as db:
                rows = db.execute(
                    "SELECT folder,uidvalidity,last_uid FROM mailbox_cursors "
                    "WHERE mailbox=? ORDER BY folder", (mailbox.casefold(),),
                ).fetchall()
            return tuple((row["folder"], row["uidvalidity"], row["last_uid"]) for row in rows)

        scans = folders_scanned = messages_scanned = meeting_candidates = 0
        skipped_oversize = skipped_size_unavailable = 0
        backlog = True
        completed_at = self.clock().astimezone(timezone.utc).isoformat()
        for _ in range(max_scans):
            before = cursor_state()
            result = self.scan_once(mailbox=mailbox, username=username, password=password)
            scans += 1
            folders_scanned += result.folders_scanned
            messages_scanned += result.messages_scanned
            meeting_candidates += result.meeting_candidates
            skipped_oversize += result.skipped_oversize
            skipped_size_unavailable += result.skipped_size_unavailable
            backlog = result.backlog
            completed_at = result.completed_at
            after = cursor_state()
            if not backlog or after == before:
                break

        with self._connect() as db:
            db.execute(
                """UPDATE mailbox_monitor_state SET messages_scanned=?,
                meeting_candidates=?,skipped_oversize=?,skipped_size_unavailable=?,backlog=?
                WHERE mailbox=?""",
                (messages_scanned, meeting_candidates, skipped_oversize,
                 skipped_size_unavailable, int(backlog), mailbox.casefold()),
            )
        return MailMonitorResult(
            mailbox, folders_scanned, messages_scanned, meeting_candidates,
            skipped_oversize, skipped_size_unavailable, backlog, completed_at, scans,
        )

    def fetch_message(self, *, mailbox: str = "contact@prabhat.online",
                      folder: str, uid: str) -> dict:
        if not isinstance(folder, str) or not folder or len(folder) > 255:
            raise ValueError("A valid indexed folder name is required.")
        if not isinstance(uid, str) or not uid.isdigit() or len(uid) > 20:
            raise ValueError("A valid message UID is required.")
        with self._connect() as db:
            row = db.execute("""SELECT uidvalidity,role FROM mailbox_messages
                WHERE mailbox=? AND folder=? AND uid=? ORDER BY scanned_at DESC LIMIT 1""",
                (mailbox.casefold(), folder, uid)).fetchone()
        if not row:
            raise MailIntelligenceError("This message is not present in the local mailbox index.")
        _configured_mailbox, username, password = mailbox_from_environment()
        if _configured_mailbox.casefold() != mailbox.casefold():
            raise MailIntelligenceError("The requested mailbox does not match the configured Hostinger mailbox.")
        folder_info = MailboxFolder(folder, row["role"])
        message = self.mailbox_client.fetch_uid(
            mailbox, username, password, folder=folder_info,
            uid=uid, expected_uidvalidity=row["uidvalidity"],
        )
        return {
            "mailbox": mailbox,
            "folder": folder,
            "uid": message.uid,
            "sender": message.sender,
            "recipients": list(message.recipients),
            "subject": message.subject,
            "date": message.date,
            "body_text": message.body_text,
            "attachments": [{
                "filename": item.filename,
                "content_type": item.content_type,
                "size_bytes": item.size_bytes,
                "extraction_status": item.extraction_status,
                "extracted_text": item.extracted_text,
            } for item in message.attachments],
            "retention": "Fetched on demand from IMAP in read-only mode; body and attachment text are not stored in the mailbox index.",
        }

    def list_messages(self, *, mailbox: str = "contact@prabhat.online",
                      folder_role: str = "inbox", query: str = "",
                      page: int = 1, per_page: int = 50) -> dict:
        if folder_role not in {"inbox", "sent"}:
            raise ValueError("folder_role must be inbox or sent.")
        if isinstance(page, bool) or not isinstance(page, int) or page < 1 or page > 100000:
            raise ValueError("page must be between 1 and 100000.")
        if isinstance(per_page, bool) or not isinstance(per_page, int) or not 1 <= per_page <= 100:
            raise ValueError("per_page must be between 1 and 100.")
        if not isinstance(query, str) or len(query) > 256:
            raise ValueError("query must be at most 256 characters.")
        terms = query.strip().casefold()
        where = "mailbox=? AND role=?"
        params: list[object] = [mailbox.casefold(), folder_role]
        if terms:
            where += " AND (lower(sender) LIKE ? ESCAPE '\\' OR lower(subject) LIKE ? ESCAPE '\\' OR lower(recipients_json) LIKE ? ESCAPE '\\')"
            escaped = terms.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = "%" + escaped + "%"
            params.extend((pattern, pattern, pattern))
        offset = (page - 1) * per_page
        with self._connect() as db:
            total = db.execute("SELECT COUNT(*) FROM mailbox_messages WHERE " + where, params).fetchone()[0]
            rows = db.execute("""SELECT folder,uid,uidvalidity,role,sender,recipients_json,subject,
                message_date,attachments_json,meeting_candidate,scanned_at
                FROM mailbox_messages WHERE """ + where +
                " ORDER BY message_date DESC, CAST(uid AS INTEGER) DESC LIMIT ? OFFSET ?",
                (*params, per_page, offset)).fetchall()
        return {
            "folder_role": folder_role,
            "page": page,
            "per_page": per_page,
            "total": total,
            "has_previous": page > 1,
            "has_next": offset + len(rows) < total,
            "messages": [{
                "folder": row["folder"], "uid": row["uid"],
                "uidvalidity": row["uidvalidity"], "role": row["role"],
                "sender": row["sender"], "recipients": json.loads(row["recipients_json"]),
                "subject": row["subject"], "date": row["message_date"],
                "attachments": json.loads(row["attachments_json"]),
                "meeting_candidate": bool(row["meeting_candidate"]),
                "scanned_at": row["scanned_at"],
            } for row in rows],
        }

    def dashboard_snapshot(self, *, mailbox: str = "contact@prabhat.online",
                           limit: int = 100) -> dict:
        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")
        with self._connect() as db:
            state = db.execute(
                "SELECT * FROM mailbox_monitor_state WHERE mailbox=?", (mailbox.casefold(),)
            ).fetchone()
            messages = db.execute("""SELECT folder,uid,role,sender,recipients_json,subject,
                message_date,attachments_json,meeting_candidate,scanned_at
                FROM mailbox_messages WHERE mailbox=?
                ORDER BY message_date DESC LIMIT ?""", (mailbox.casefold(), limit)).fetchall()
            cursors = db.execute("""SELECT folder,uidvalidity,last_uid,updated_at
                FROM mailbox_cursors WHERE mailbox=? ORDER BY folder""", (mailbox.casefold(),)).fetchall()
            counts = db.execute("""SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN role='inbox' THEN 1 ELSE 0 END) AS inbox,
                SUM(CASE WHEN role='sent' THEN 1 ELSE 0 END) AS sent,
                SUM(CASE WHEN meeting_candidate=1 THEN 1 ELSE 0 END) AS candidates
                FROM mailbox_messages WHERE mailbox=?""", (mailbox.casefold(),)).fetchone()
        return {
            "state": dict(state) if state else None,
            "folders": [dict(row) for row in cursors],
            "total_counts": {
                "messages": counts["total"] or 0,
                "inbox": counts["inbox"] or 0,
                "sent": counts["sent"] or 0,
                "meeting_candidates": counts["candidates"] or 0,
            },
            "messages": [{
                "folder": row["folder"], "uid": row["uid"], "role": row["role"],
                "sender": row["sender"], "recipients": json.loads(row["recipients_json"]),
                "subject": row["subject"], "date": row["message_date"],
                "attachments": json.loads(row["attachments_json"]),
                "meeting_candidate": bool(row["meeting_candidate"]),
                "scanned_at": row["scanned_at"],
            } for row in messages],
        }
