"""Consent-gated, in-memory transcript evidence ingestion.

This module deliberately does not infer speaker identity, summarize content, call an
LLM, persist raw transcripts, or produce audio. It creates stable evidence references
for a founder-reviewed report pipeline.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from hashlib import sha256
import math
from typing import Iterable


class EvidencePipelineError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class TranscriptEvidence:
    evidence_ref: str
    segment_id: str
    speaker_id: str
    speaker_label: str
    text: str
    started_at: datetime
    ended_at: datetime
    confidence: float | None
    participant_resource_id: str | None = None
    attribution_basis: str | None = None


class MeetingEvidencePipeline:
    """Collect final transcript segments only while consent is active."""

    def __init__(self, meeting_id: str, *, max_segments: int = 20_000) -> None:
        if not meeting_id or len(meeting_id) > 200:
            raise ValueError("meeting_id must contain 1–200 characters")
        if not 1 <= max_segments <= 100_000:
            raise ValueError("max_segments must be between 1 and 100000")
        self.meeting_id = meeting_id
        self.max_segments = max_segments
        self._consent_active = False
        self._closed = False
        self._seen: set[str] = set()
        self._evidence: list[TranscriptEvidence] = []
        self._speaker_labels: dict[str, tuple[str, str, str]] = {}

    @property
    def consent_active(self) -> bool:
        return self._consent_active and not self._closed

    def grant_consent(self) -> None:
        if self._closed:
            raise EvidencePipelineError("pipeline is closed; create a new meeting session")
        self._consent_active = True

    def map_speaker(self, speaker_id: str, label: str) -> None:
        """Reject free-form labels; a name requires registry-backed identity proof."""
        self._require_consent()
        if not speaker_id or len(speaker_id) > 200:
            raise ValueError("speaker_id must contain 1–200 characters")
        if not isinstance(label, str) or not label.strip() or len(label.strip()) > 120:
            raise ValueError("speaker label must contain 1–120 characters")
        raise EvidencePipelineError(
            "Free-form labels cannot establish identity; use map_verified_speaker with a confirmed SpeakerIdentity."
        )

    def map_verified_speaker(self, identity) -> None:
        """Apply a mapping only when its source is a confirmed identity registry entry."""
        self._require_consent()
        from .speaker_attribution import (
            AttributionBasis, is_registry_confirmed_identity,
        )
        if not is_registry_confirmed_identity(identity):
            raise EvidencePipelineError("A SpeakerIdentity issued by SpeakerAttributionRegistry is required.")
        if identity.basis not in (AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
                                  AttributionBasis.AUTHENTICATED_PLATFORM_RESOURCE):
            raise EvidencePipelineError("Speaker identity verification basis is not accepted.")
        if not identity.participant_resource_id.strip() or not identity.confirmed_by.strip():
            raise EvidencePipelineError("A stable participant resource and confirmation source are required.")
        mapping = (identity.display_label, identity.participant_resource_id, identity.basis.value)
        self._speaker_labels[identity.speaker_id] = mapping
        # A founder may confirm a cluster after its first segments arrived.
        # Update those retained records too, so transcript and participant context agree.
        self._evidence = [
            replace(
                item,
                speaker_label=mapping[0],
                participant_resource_id=mapping[1],
                attribution_basis=mapping[2],
            ) if item.speaker_id == identity.speaker_id else item
            for item in self._evidence
        ]

    def participant_context(self) -> tuple[dict[str, str], ...]:
        """Return verified participants represented in retained transcript evidence."""
        self._require_consent()
        participants = {}
        for item in self._evidence:
            mapping = self._speaker_labels.get(item.speaker_id)
            if mapping:
                label, resource_id, basis = mapping
                participants[item.speaker_id] = {
                    "speaker_id": item.speaker_id,
                    "display_label": label,
                    "participant_resource_id": resource_id,
                    "attribution_basis": basis,
                }
        return tuple(participants[key] for key in sorted(participants))

    def ingest(
        self,
        *,
        segment_id: str,
        speaker_id: str,
        text: str,
        started_at: datetime,
        ended_at: datetime,
        final: bool,
        confidence: float | None = None,
        preserve_whitespace: bool = False,
    ) -> TranscriptEvidence | None:
        self._require_consent()
        if not final:
            return None
        if not segment_id or len(segment_id) > 200 or not speaker_id or len(speaker_id) > 200:
            raise EvidencePipelineError("segment and speaker identifiers must contain 1–200 characters")
        if segment_id in self._seen:
            return None
        if (not isinstance(text, str) or len(text) > 8_000
                or (not text.strip() and not preserve_whitespace)):
            raise EvidencePipelineError("transcript text must contain 1–8000 characters")
        if (not isinstance(started_at, datetime) or not isinstance(ended_at, datetime)
                or started_at.tzinfo is None or started_at.utcoffset() is None
                or ended_at.tzinfo is None or ended_at.utcoffset() is None):
            raise EvidencePipelineError("transcript timestamps must be timezone-aware with a valid UTC offset")
        if ended_at < started_at:
            raise EvidencePipelineError("segment end cannot precede segment start")
        if confidence is not None:
            if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
                raise EvidencePipelineError("confidence must be a finite number between 0 and 1")
            if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
                raise EvidencePipelineError("confidence must be a finite number between 0 and 1")
        if len(self._evidence) >= self.max_segments:
            raise EvidencePipelineError("meeting transcript segment limit reached; stop capture safely")
        digest = sha256(f"{self.meeting_id}:{segment_id}".encode()).hexdigest()[:16]
        mapping = self._speaker_labels.get(speaker_id)
        item = TranscriptEvidence(
            evidence_ref=f"transcript:{digest}",
            segment_id=segment_id,
            speaker_id=speaker_id,
            speaker_label=mapping[0] if mapping else "Unverified speaker",
            text=text if preserve_whitespace else text.strip(),
            started_at=started_at.astimezone(timezone.utc),
            ended_at=ended_at.astimezone(timezone.utc),
            confidence=confidence,
            participant_resource_id=mapping[1] if mapping else None,
            attribution_basis=mapping[2] if mapping else None,
        )
        self._seen.add(segment_id)
        self._evidence.append(item)
        return item

    def evidence_index(self) -> tuple[TranscriptEvidence, ...]:
        self._require_consent()
        return tuple(self._evidence)

    def withdraw_consent(self) -> None:
        self._consent_active = False
        self._closed = True
        self._seen.clear()
        self._evidence.clear()
        self._speaker_labels.clear()

    def close(self) -> None:
        self._consent_active = False
        self._closed = True
        self._speaker_labels.clear()

    def _require_consent(self) -> None:
        if not self.consent_active:
            raise EvidencePipelineError("active participant consent is required; capture is disabled")
