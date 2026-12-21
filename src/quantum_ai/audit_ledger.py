"""Append-only, hash-chained, privacy-minimized audit ledger."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import stat
from collections import deque
from pathlib import Path

from .audit import AuditEvent

GENESIS = "0" * 64
_RECORD_FIELDS = {
    "event_id", "event_type", "occurred_at", "delegation_id",
    "meeting_id", "actor_ref", "reason_code", "previous_hash",
}


def _validated_envelope(line: bytes, line_number: int) -> tuple[dict, str]:
    try:
        envelope = json.loads(line.decode("utf-8"))
        if not isinstance(envelope, dict) or set(envelope) != _RECORD_FIELDS | {"record_hash"}:
            raise ValueError("unexpected record fields")
        record = {key: envelope[key] for key in _RECORD_FIELDS}
        if any(not isinstance(record[key], str) or not record[key] for key in _RECORD_FIELDS):
            raise ValueError("record fields must be non-empty strings")
        digest = envelope["record_hash"]
        if not isinstance(digest, str) or len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ValueError("record hash must be lowercase SHA-256 hex")
        return record, digest
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
        raise AuditLedgerError(f"Malformed audit record at line {line_number}.") from None


def _validate_private_parent(path: Path, *, create: bool = False) -> None:
    parent = path.parent
    if parent.is_symlink():
        raise AuditLedgerError("Audit ledger directory may not be a symlink.")
    try:
        if create:
            parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        resolved = parent.resolve(strict=True)
        info = resolved.stat()
    except OSError:
        raise AuditLedgerError("Audit ledger directory is unavailable.") from None
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_IMODE(info.st_mode) & 0o077
        or (hasattr(os, "getuid") and info.st_uid != os.getuid())
    ):
        raise AuditLedgerError("Audit ledger directory must be owner-private and owned by the current user.")


def _open_owner_private(path: Path, flags: int, mode: int = 0o600) -> int:
    """Open only a regular owner-private ledger file without following a symlink."""
    flags |= getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags, mode)
    except OSError as exc:
        raise AuditLedgerError(f"Audit ledger open failed ({type(exc).__name__}).") from None
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or stat.S_IMODE(info.st_mode) & 0o077
            or (hasattr(os, "getuid") and info.st_uid != os.getuid())
        ):
            raise AuditLedgerError("Audit ledger must be an owner-private regular file.")
        return fd
    except Exception:
        os.close(fd)
        raise


def _write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        written = os.write(fd, view)
        if written <= 0:
            raise OSError("short write while appending audit record")
        view = view[written:]


class AuditLedgerError(RuntimeError):
    """Audit ledger could not be safely read or appended."""


class _DuplicateAuditEvent(Exception):
    """Internal signal that an append-once event has already been consumed."""


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


class AppendOnlyAuditLedger:
    """Local JSONL ledger with hash chaining, exclusive file lock and fsync.

    Store only opaque IDs and reason codes. Never store participant names,
    emails, transcript text, audio, credentials or model prompts here.
    Hash chaining detects edits/deletions; it is not remote immutable storage.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()

    def append(self, event: AuditEvent) -> str:
        result = self._append_event(event, unique=False)
        assert isinstance(result, str)
        return result

    def append_once(self, event: AuditEvent) -> bool:
        """Append only when this event type and opaque reason code have never existed."""
        return self._append_event(event, unique=True) is not None

    def _append_event(self, event: AuditEvent, *, unique: bool) -> str | None:
        _validate_private_parent(self.path, create=True)
        fd = _open_owner_private(self.path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.fchmod(fd, 0o600)
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                previous = self._last_hash_locked(
                    fd,
                    unique_event=(event.event_type.value, event.reason_code) if unique else None,
                )
            except _DuplicateAuditEvent:
                return None
            record = {
                "event_id": event.event_id,
                "event_type": event.event_type.value,
                "occurred_at": event.occurred_at.isoformat(),
                "delegation_id": event.delegation_id,
                "meeting_id": event.meeting_id,
                "actor_ref": event.actor_ref,
                "reason_code": event.reason_code,
                "previous_hash": previous,
            }
            digest = hashlib.sha256(_canonical(record)).hexdigest()
            envelope = {**record, "record_hash": digest}
            _write_all(fd, _canonical(envelope) + b"\\n")
            os.fsync(fd)
            return digest
        except AuditLedgerError:
            raise
        except OSError as exc:
            raise AuditLedgerError(f"Audit ledger append failed ({type(exc).__name__}).") from None
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
            os.close(fd)

    def verify(self) -> tuple[int, str]:
        _validate_private_parent(self.path)
        if self.path.is_symlink():
            raise AuditLedgerError("Audit ledger path may not be a symlink.")
        if not self.path.exists():
            return 0, GENESIS
        try:
            fd = _open_owner_private(self.path, os.O_RDONLY)
            try:
                fcntl.flock(fd, fcntl.LOCK_SH)
                with os.fdopen(fd, "rb", closefd=False) as stream:
                    previous = GENESIS
                    count = 0
                    for line_number, line in enumerate(stream, 1):
                        if not line.endswith(b"\n"):
                            raise AuditLedgerError(f"Incomplete audit record at line {line_number}.")
                        record, digest = _validated_envelope(line, line_number)
                        expected = hashlib.sha256(_canonical(record)).hexdigest()
                        if record["previous_hash"] != previous or digest != expected:
                            raise AuditLedgerError(f"Audit chain/hash mismatch at line {line_number}.")
                        previous = digest
                        count += 1
                    return count, previous
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)
        except AuditLedgerError:
            raise
        except OSError as exc:
            raise AuditLedgerError(f"Audit ledger verification failed ({type(exc).__name__}).") from None

    def read_recent(self, *, limit: int = 50) -> tuple[int, str, tuple[dict, ...]]:
        """Verify the complete chain and return bounded privacy-minimized activity rows."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer between 1 and 500.")
        _validate_private_parent(self.path)
        if self.path.is_symlink():
            raise AuditLedgerError("Audit ledger path may not be a symlink.")
        if not self.path.exists():
            return 0, GENESIS, ()
        recent = deque(maxlen=limit)
        try:
            fd = _open_owner_private(self.path, os.O_RDONLY)
            try:
                fcntl.flock(fd, fcntl.LOCK_SH)
                with os.fdopen(fd, "rb", closefd=False) as stream:
                    previous = GENESIS
                    count = 0
                    for line_number, line in enumerate(stream, 1):
                        if not line.endswith(b"\n"):
                            raise AuditLedgerError(f"Incomplete audit record at line {line_number}.")
                        record, digest = _validated_envelope(line, line_number)
                        expected = hashlib.sha256(_canonical(record)).hexdigest()
                        if record["previous_hash"] != previous or digest != expected:
                            raise AuditLedgerError(f"Audit chain/hash mismatch at line {line_number}.")
                        previous = digest
                        count += 1
                        recent.append({
                            "event_type": record["event_type"],
                            "occurred_at": record["occurred_at"],
                            "reason_code": record["reason_code"],
                        })
                    return count, previous, tuple(reversed(recent))
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)
        except AuditLedgerError:
            raise
        except OSError as exc:
            raise AuditLedgerError(f"Audit ledger read failed ({type(exc).__name__}).") from None

    def _last_hash_locked(
        self, fd: int, *, unique_event: tuple[str, str] | None = None,
    ) -> str:
        os.lseek(fd, 0, os.SEEK_SET)
        chunks = []
        while True:
            part = os.read(fd, 65536)
            if not part:
                break
            chunks.append(part)
        content = b"".join(chunks)
        if content and not content.endswith(b"\\n"):
            raise AuditLedgerError("Existing audit ledger ends with an incomplete record.")
        previous = GENESIS
        duplicate_found = False
        for line_number, line in enumerate(content.splitlines(), 1):
            record, digest = _validated_envelope(line, line_number)
            if record["previous_hash"] != previous or hashlib.sha256(_canonical(record)).hexdigest() != digest:
                raise AuditLedgerError(f"Audit integrity check failed at line {line_number}.")
            if unique_event == (record["event_type"], record["reason_code"]):
                duplicate_found = True
            previous = digest
        if duplicate_found:
            raise _DuplicateAuditEvent()
        return previous
