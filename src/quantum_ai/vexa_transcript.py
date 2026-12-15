"""Strict adapter from Vexa REST transcript snapshots to consented evidence.

Vexa returns evolving segments (completed=false drafts followed by completed=true).
Only completed segments are ingested. Speaker display names are explicitly marked
unverified: transcript diarization is not identity verification.
"""
from __future__ import annotations

import hashlib
import math
from datetime import datetime, timedelta, timezone
from typing import Any

from .evidence_pipeline import MeetingEvidencePipeline, EvidencePipelineError
from .vexa import VexaClient, VexaError, MeetingRef


class VexaTranscriptError(RuntimeError):
    """Vexa response did not satisfy the pinned transcript contract."""


def _required_text(value: Any, field: str, limit: int = 500) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise VexaTranscriptError(f"Vexa transcript field {field} is invalid.")
    return value.strip()


def _segment_offset(row: dict[str, Any], current_field: str, legacy_field: str) -> int | float:
    """Read current Vexa offsets and legacy 0.x aliases without guessing.

    If a mixed-version payload supplies both names, they must agree exactly.
    """
    current_present = current_field in row
    legacy_present = legacy_field in row
    if current_present and legacy_present and row[current_field] != row[legacy_field]:
        raise VexaTranscriptError(
            f"Vexa segment fields {current_field} and {legacy_field} conflict."
        )
    if current_present:
        value = row[current_field]
    elif legacy_present:
        value = row[legacy_field]
    else:
        raise VexaTranscriptError(
            f"Vexa transcript segment is missing {current_field}."
        )
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise VexaTranscriptError("Vexa segment offsets must be numeric.")
    if not math.isfinite(value):
        raise VexaTranscriptError("Vexa segment offsets must be finite.")
    return value


def _absolute_timestamp(row: dict[str, Any], field: str) -> datetime | None:
    value = row.get(field)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise VexaTranscriptError(f"Vexa transcript field {field} is invalid.")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise VexaTranscriptError(f"Vexa transcript field {field} is invalid.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise VexaTranscriptError(f"Vexa transcript field {field} must include a timezone.")
    return parsed.astimezone(timezone.utc)


def ingest_vexa_snapshot(
    payload: dict[str, Any],
    pipeline: MeetingEvidencePipeline,
    *,
    meeting_ref: MeetingRef,
    meeting_started_at: datetime,
) -> int:
    """Ingest newly completed Vexa segments; return count newly accepted.

    Relative Vexa offsets are anchored to an operator-supplied aware meeting start.
    No wall-clock timezone is guessed from Vexa's often-naive absolute timestamps.
    """
    if not pipeline.consent_active:
        raise VexaTranscriptError("Consent is inactive; Vexa transcript ingestion stopped.")
    if meeting_started_at.tzinfo is None or meeting_started_at.utcoffset() is None:
        raise VexaTranscriptError("meeting_started_at must be timezone-aware.")
    if not isinstance(payload, dict):
        raise VexaTranscriptError("Vexa transcript response must be an object.")
    if payload.get("platform") != meeting_ref.platform:
        raise VexaTranscriptError("Vexa transcript platform does not match delegated meeting.")
    if payload.get("native_meeting_id") != meeting_ref.native_meeting_id:
        raise VexaTranscriptError("Vexa transcript meeting ID does not match delegated meeting.")
    segments = payload.get("segments")
    if not isinstance(segments, list) or len(segments) > pipeline.max_segments:
        raise VexaTranscriptError("Vexa segments must be a bounded array.")
    anchor = meeting_started_at.astimezone(timezone.utc)
    accepted = 0
    for row in segments:
        if not isinstance(row, dict):
            raise VexaTranscriptError("Vexa segment must be an object.")
        if row.get("completed") is not True:
            continue
        text = _required_text(row.get("text"), "text", 8_000)
        # Current Vexa API uses start/end; older 0.x responses used
        # start_time/end_time. Support both while rejecting conflicting aliases.
        start = _segment_offset(row, "start", "start_time")
        end = _segment_offset(row, "end", "end_time")
        if start < 0 or end < start:
            raise VexaTranscriptError("Vexa segment offsets are invalid.")
        speaker = row.get("speaker")
        if speaker is not None and (not isinstance(speaker, str) or len(speaker) > 200):
            raise VexaTranscriptError("Vexa speaker must be a short string or null.")
        speaker_name = speaker.strip() if isinstance(speaker, str) else ""
        speaker_id = "vexa:" + (hashlib.sha256(speaker_name.encode()).hexdigest()[:20] if speaker_name else "unattributed")
        # The Vexa speaker field is a diarization cluster/display label only.
        # Do not promote it into participant identity; the evidence pipeline will
        # retain the stable cluster ID and label it "Unverified speaker".
        confidence = row.get("confidence")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                raise VexaTranscriptError("Vexa confidence must be numeric.")
            confidence = float(confidence)
            if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
                raise VexaTranscriptError("Vexa confidence must be finite and between 0 and 1.")
        absolute_start = _absolute_timestamp(row, "absolute_start_time")
        absolute_end = _absolute_timestamp(row, "absolute_end_time")
        if (absolute_start is None) != (absolute_end is None):
            raise VexaTranscriptError(
                "Vexa absolute_start_time and absolute_end_time must be supplied together."
            )
        if absolute_start is not None:
            if absolute_end < absolute_start:
                raise VexaTranscriptError("Vexa absolute segment end precedes its start.")
            segment_started_at = absolute_start
            segment_ended_at = absolute_end
        else:
            # Compatibility fallback for servers that return relative offsets only.
            segment_started_at = anchor + timedelta(seconds=float(start))
            segment_ended_at = anchor + timedelta(seconds=float(end))

        stable_material = f"{start:.6f}|{end:.6f}|{speaker_id}|{text}"
        segment_id = "vexa-" + hashlib.sha256(stable_material.encode()).hexdigest()[:32]
        try:
            result = pipeline.ingest(
                segment_id=segment_id,
                speaker_id=speaker_id,
                text=text,
                started_at=segment_started_at,
                ended_at=segment_ended_at,
                final=True,
                confidence=confidence,
            )
        except (EvidencePipelineError, ValueError, OverflowError) as exc:
            raise VexaTranscriptError(f"Vexa segment rejected: {exc}") from None
        if result is not None:
            accepted += 1
    return accepted


class VexaTranscriptBridge:
    """One-shot polling bridge; the caller owns scheduling and lifecycle."""

    def __init__(
        self,
        client: VexaClient,
        *,
        meeting_ref: MeetingRef,
        pipeline: MeetingEvidencePipeline,
        meeting_started_at: datetime,
    ) -> None:
        self.client = client
        self.meeting_ref = meeting_ref
        self.pipeline = pipeline
        self.meeting_started_at = meeting_started_at
        self._stopped = False

    def poll_once(self) -> int:
        if self._stopped or not self.pipeline.consent_active:
            raise VexaTranscriptError("Bridge is stopped or consent is inactive.")
        payload = self.client.get_transcript(self.meeting_ref.native_meeting_id)
        return ingest_vexa_snapshot(
            payload, self.pipeline, meeting_ref=self.meeting_ref,
            meeting_started_at=self.meeting_started_at,
        )

    def stop(self, *, stop_remote_bot: bool = True) -> None:
        if self._stopped:
            return
        self._stopped = True
        if stop_remote_bot:
            self.client.leave_google_meet(self.meeting_ref.native_meeting_id)
