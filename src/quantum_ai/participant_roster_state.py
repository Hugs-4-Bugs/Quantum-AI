"""Ephemeral, owner-private bridge from capture process to local dashboard roster.

Only sanitized platform display metadata is stored. This is not speaker attribution.
The snapshot is cleared when capture ends and expires after a short inactivity TTL.
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

MAX_BYTES = 64 * 1024
MAX_PARTICIPANTS = 250
MAX_AGE_SECONDS = 45


def preserve_confirmed_attribution(
    participants: Sequence[dict], confirmed_resources: set[str] | frozenset[str]
) -> tuple[dict, ...]:
    """Carry explicit founder confirmations across platform roster refreshes.

    The stable participant resource is the join key; display labels and voice
    similarity are never used to infer identity.
    """
    confirmed = {value for value in confirmed_resources if isinstance(value, str) and value}
    return tuple(
        {
            **item,
            "speaker_attribution_confirmed": True,
            "attribution_basis": "founder_live_confirmation",
        }
        if isinstance(item, dict) and item.get("participant_resource_name") in confirmed
        else item
        for item in participants
    )


class ParticipantRosterStateError(RuntimeError):
    """Unsafe or unavailable local roster state."""


def _default_path() -> Path:
    return Path.home() / ".local" / "share" / "quantum-ai" / "active-roster.json"


class ParticipantRosterStateStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path).expanduser() if path is not None else _default_path()

    def _private_parent(self, *, create: bool) -> Path:
        parent = self.path.parent
        if parent.is_symlink():
            raise ParticipantRosterStateError("Roster state directory must not be a symlink.")
        if create:
            parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not parent.exists():
            return parent
        if not parent.is_dir() or stat.S_IMODE(parent.stat().st_mode) & 0o077:
            raise ParticipantRosterStateError("Roster state directory must have owner-only permissions.")
        return parent

    @staticmethod
    def _sanitize(participants: Sequence[dict]) -> list[dict]:
        if not isinstance(participants, (list, tuple)) or len(participants) > MAX_PARTICIPANTS:
            raise ParticipantRosterStateError("Roster participant count is outside the safety bound.")
        safe = []
        for item in participants:
            if not isinstance(item, dict):
                continue
            label = item.get("display_label")
            kind = item.get("identity_kind")
            present = item.get("identity_verified", item.get("signed_in_user_resource_present"))
            if (not isinstance(label, str) or not label.strip() or len(label) > 200
                    or not isinstance(kind, str) or len(kind) > 40
                    or not isinstance(present, bool)):
                continue
            confirmed = item.get("speaker_attribution_confirmed", False)
            basis = item.get("attribution_basis")
            if not isinstance(confirmed, bool):
                confirmed = False
            if confirmed is not True or basis != "founder_live_confirmation":
                confirmed = False
                basis = None
            safe.append({
                "display_label": label.strip(),
                "identity_kind": kind,
                "signed_in_user_resource_present": present,
                "speaker_attribution_confirmed": confirmed,
                "attribution_basis": basis,
            })
        return safe

    def publish(self, session_id: str, meeting_title: str,
                participants: Sequence[dict]) -> None:
        if not isinstance(session_id, str) or not session_id.strip() or len(session_id) > 256:
            raise ParticipantRosterStateError("A valid capture session ID is required.")
        if not isinstance(meeting_title, str) or not meeting_title.strip() or len(meeting_title) > 500:
            raise ParticipantRosterStateError("A valid meeting title is required.")
        parent = self._private_parent(create=True)
        if self.path.is_symlink():
            raise ParticipantRosterStateError("Roster state file must not be a symlink.")
        payload = {
            "session_id": session_id,
            "meeting_title": meeting_title.strip(),
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "participants": self._sanitize(participants),
        }
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) > MAX_BYTES:
            raise ParticipantRosterStateError("Roster state exceeds the size limit.")
        fd, temporary = tempfile.mkstemp(prefix=".active-roster-", dir=parent)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            os.chmod(self.path, 0o600, follow_symlinks=False)
        except Exception:
            try:
                os.close(fd)
            except OSError:
                pass
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise ParticipantRosterStateError("Could not safely publish the active participant roster.") from None

    def snapshot(self) -> dict:
        empty = {"active": False, "meeting_title": None, "observed_at": None, "participants": []}
        try:
            self._private_parent(create=False)
            if self.path.is_symlink() or not self.path.is_file():
                return empty
            info = self.path.stat()
            if info.st_size > MAX_BYTES or stat.S_IMODE(info.st_mode) & 0o077:
                return empty
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or set(payload) != {
                "session_id", "meeting_title", "observed_at", "participants"
            }:
                return empty
            observed = datetime.fromisoformat(payload["observed_at"])
            if observed.tzinfo is None or observed.utcoffset() is None:
                return empty
            age = (datetime.now(timezone.utc) - observed.astimezone(timezone.utc)).total_seconds()
            if age < -5 or age > MAX_AGE_SECONDS:
                try:
                    self.path.unlink()
                except OSError:
                    pass
                return empty
            participants = self._sanitize(payload["participants"])
            return {
                "active": True,
                "meeting_title": str(payload["meeting_title"])[:500],
                "observed_at": observed.isoformat(),
                "participants": participants,
            }
        except (OSError, ValueError, TypeError, ParticipantRosterStateError):
            return empty

    def clear(self, session_id: str) -> None:
        try:
            self._private_parent(create=False)
            if self.path.is_symlink() or not self.path.is_file():
                return
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and payload.get("session_id") == session_id:
                self.path.unlink()
        except (OSError, ValueError, TypeError, ParticipantRosterStateError):
            return
