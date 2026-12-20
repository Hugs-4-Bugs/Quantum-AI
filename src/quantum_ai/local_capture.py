"""Read-only adapter for Vexa Desktop local meeting capture sessions.

The desktop recorder captures microphone + system audio on the founder's Mac and
stores transcript segments in its own SQLite database. This adapter never joins
a meeting, writes to that database, guesses speaker identity, or calls a model.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
import re
from pathlib import Path
import sqlite3
from urllib.parse import quote

from .evidence_pipeline import MeetingEvidencePipeline
from .evidence_report import build_report_draft

MAX_SEGMENTS = 30_000
MAX_SESSION_SECONDS = 12 * 60 * 60
MAX_SEGMENT_TEXT = 20_000
MAX_OFFSET_TOLERANCE_SECONDS = 120

DEFAULT_DATABASE = (
    Path.home() / "Library/Application Support/ai.vexa.granola/granola.db"
)


class LocalCaptureError(RuntimeError):
    """A local recorder session is missing, invalid, or unsafe to import."""


@dataclass(frozen=True, slots=True)
class LocalCaptureSegment:
    id: int
    start: float
    end: float
    text: str
    language: str | None
    source: str


@dataclass(frozen=True, slots=True)
class LocalCaptureSession:
    id: str
    title: str
    started_at: datetime
    ended_at: datetime
    duration_secs: float
    audio_path: str
    segments: tuple[LocalCaptureSegment, ...]


def _parse_aware(value: object, label: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise LocalCaptureError(f"Local recorder omitted {label}.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise LocalCaptureError(f"Local recorder returned malformed {label}.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise LocalCaptureError(f"Local recorder {label} must include a timezone.")
    return parsed.astimezone(timezone.utc)


def _readonly_connection(database: Path) -> sqlite3.Connection:
    if database.is_symlink() or not database.is_file():
        raise LocalCaptureError("Vexa Desktop database must be an existing regular, non-symlink file.")
    try:
        # SQLite URI read-only mode plus query_only prevents even accidental writes.
        uri = "file:" + quote(str(database.resolve(strict=True)), safe="/") + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True, timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only=ON")
        return connection
    except (OSError, sqlite3.Error, RuntimeError):
        raise LocalCaptureError("Vexa Desktop database could not be opened read-only.") from None


def _require_columns(connection: sqlite3.Connection, table: str, required: set[str]) -> None:
    try:
        columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    except sqlite3.Error:
        raise LocalCaptureError("Vexa Desktop database schema could not be inspected.") from None
    if not required.issubset(columns):
        raise LocalCaptureError(f"Vexa Desktop {table} table has an unsupported schema.")


def list_local_capture_sessions(
    database: str | Path = DEFAULT_DATABASE, *, limit: int = 100
) -> tuple[dict, ...]:
    """List session metadata only; never read transcript text or audio."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    db_path = Path(database).expanduser()
    connection = _readonly_connection(db_path)
    try:
        _require_columns(connection, "sessions", {
            "id", "title", "started_at", "ended_at", "duration_secs", "audio_path"
        })
        _require_columns(connection, "segments", {"id", "session_id"})
        rows = connection.execute(
            """SELECT s.id, s.title, s.started_at, s.ended_at, s.duration_secs,
                      (SELECT COUNT(*) FROM segments g WHERE g.session_id=s.id) AS segment_count
               FROM sessions s ORDER BY s.started_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        return tuple({
            "id": str(row["id"]),
            "title": str(row["title"]),
            "started_at": str(row["started_at"]),
            "ended_at": row["ended_at"],
            "duration_secs": row["duration_secs"],
            "segment_count": int(row["segment_count"]),
        } for row in rows)
    except sqlite3.Error:
        raise LocalCaptureError("Vexa Desktop session list could not be read.") from None
    finally:
        connection.close()


def load_local_capture_session(
    session_id: str, database: str | Path = DEFAULT_DATABASE
) -> LocalCaptureSession:
    """Read one completed capture and its transcript using a strictly read-only DB."""
    if not isinstance(session_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", session_id):
        raise LocalCaptureError("A valid Vexa Desktop session ID is required.")
    db_path = Path(database).expanduser()
    connection = _readonly_connection(db_path)
    try:
        _require_columns(connection, "sessions", {
            "id", "title", "started_at", "ended_at", "duration_secs", "audio_path"
        })
        _require_columns(connection, "segments", {
            "id", "session_id", "start", "end", "text", "language", "source"
        })
        row = connection.execute(
            """SELECT id, title, started_at, ended_at, duration_secs, audio_path
               FROM sessions WHERE id=?""",
            (session_id,),
        ).fetchone()
        if row is None:
            raise LocalCaptureError("The requested Vexa Desktop session does not exist.")
        if not row["ended_at"]:
            raise LocalCaptureError("The Vexa Desktop session is still recording; stop it before import.")
        started = _parse_aware(row["started_at"], "session start")
        ended = _parse_aware(row["ended_at"], "session end")
        actual_duration = (ended - started).total_seconds()
        duration = row["duration_secs"]
        if (
            isinstance(duration, bool) or not isinstance(duration, (int, float))
            or not math.isfinite(float(duration)) or duration <= 0
            or actual_duration <= 0 or actual_duration > MAX_SESSION_SECONDS
            or float(duration) > MAX_SESSION_SECONDS
        ):
            raise LocalCaptureError("Vexa Desktop session duration is invalid or exceeds the safety limit.")
        title = row["title"]
        if not isinstance(title, str) or not title.strip() or len(title) > 500:
            raise LocalCaptureError("Vexa Desktop session title is invalid.")
        audio_path = row["audio_path"]
        if not isinstance(audio_path, str) or len(audio_path) > 2000:
            raise LocalCaptureError("Vexa Desktop audio path metadata is invalid.")

        rows = connection.execute(
            """SELECT id, start, end, text, language, source
               FROM segments WHERE session_id=? ORDER BY start ASC, id ASC LIMIT ?""",
            (session_id, MAX_SEGMENTS + 1),
        ).fetchall()
        if not rows:
            raise LocalCaptureError("No finalized transcript segments exist for this recording.")
        if len(rows) > MAX_SEGMENTS:
            raise LocalCaptureError("Transcript exceeds the configured segment safety limit.")

        segments: list[LocalCaptureSegment] = []
        for item in rows:
            start, end = item["start"], item["end"]
            text = item["text"]
            source = item["source"]
            language = item["language"]
            if (
                isinstance(start, bool) or not isinstance(start, (int, float))
                or isinstance(end, bool) or not isinstance(end, (int, float))
                or not math.isfinite(float(start)) or not math.isfinite(float(end))
                or start < 0 or end <= start
                or end > actual_duration + MAX_OFFSET_TOLERANCE_SECONDS
            ):
                raise LocalCaptureError("A transcript segment has invalid timing.")
            if not isinstance(text, str) or not text.strip() or len(text) > MAX_SEGMENT_TEXT:
                raise LocalCaptureError("A transcript segment is empty or exceeds the text limit.")
            if source not in {"mic", "system"}:
                raise LocalCaptureError("A transcript segment has an unsupported audio source.")
            if language is not None and (
                not isinstance(language, str) or len(language) > 40
            ):
                raise LocalCaptureError("A transcript segment language is invalid.")
            segments.append(LocalCaptureSegment(
                id=int(item["id"]), start=float(start), end=float(end),
                text=text, language=language, source=source,
            ))

        return LocalCaptureSession(
            id=str(row["id"]), title=title.strip(), started_at=started,
            ended_at=ended, duration_secs=float(duration), audio_path=audio_path,
            segments=tuple(segments),
        )
    except LocalCaptureError:
        raise
    except sqlite3.Error:
        raise LocalCaptureError("Vexa Desktop session or transcript could not be read.") from None
    finally:
        connection.close()


def build_local_capture_report(
    session: LocalCaptureSession, *, meeting_id: str, meeting_title: str
):
    """Build a CAPTURE_ONLY report with unverified speakers and no inferred actions."""
    if not isinstance(session, LocalCaptureSession):
        raise TypeError("A validated LocalCaptureSession is required.")
    if not isinstance(meeting_id, str) or not meeting_id or len(meeting_id) > 200:
        raise ValueError("meeting_id must contain 1–200 characters.")

    pipeline = MeetingEvidencePipeline(meeting_id, max_segments=MAX_SEGMENTS)
    pipeline.grant_consent()
    try:
        for segment in session.segments:
            speaker_id = "vexa-desktop:" + segment.source
            chunks = [
                segment.text[index:index + 8_000]
                for index in range(0, len(segment.text), 8_000)
            ]
            for index, chunk in enumerate(chunks):
                pipeline.ingest(
                    segment_id=f"vexa-desktop-{segment.id}:part:{index}",
                    speaker_id=speaker_id,
                    text=chunk,
                    started_at=session.started_at + timedelta(seconds=segment.start),
                    ended_at=session.started_at + timedelta(seconds=segment.end),
                    final=True,
                    confidence=None,
                    preserve_whitespace=True,
                )
        return build_report_draft(
            pipeline,
            meeting_title=meeting_title,
            platform="google_meet_local_audio_capture",
            started_at=session.started_at,
            ended_at=session.ended_at,
            ai_disclosure=(
                "Quantum-AI did not join this meeting as a browser bot. The founder joined "
                "using a normal, human-operated Google Meet session. Vexa Desktop captured "
                "the selected local microphone and system audio after the required disclosure "
                "and participant consent. Audio was sent only to the transcription endpoint "
                "configured by the founder. Transcript speaker identities are unverified; "
                "this report does not infer decisions, commitments, owners or action items."
            ),
            platform_roster=(),
        )
    finally:
        pipeline.close()
