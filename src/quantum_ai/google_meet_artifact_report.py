"""Convert a completed Meet transcript artifact into the existing evidence report."""
from __future__ import annotations

import hashlib
from datetime import datetime

from .evidence_pipeline import MeetingEvidencePipeline
from .evidence_report import build_report_draft
from .google_meet_transcript_artifacts import TranscriptArtifact


def build_meet_artifact_report(
    artifact: TranscriptArtifact,
    *,
    meeting_id: str,
    meeting_title: str,
):
    """Build a founder-review draft; Meet participant resources are never identity proof."""
    if not isinstance(artifact, TranscriptArtifact):
        raise TypeError("A validated Google Meet TranscriptArtifact is required.")
    if not isinstance(meeting_id, str) or not meeting_id or len(meeting_id) > 200:
        raise ValueError("meeting_id must contain 1–200 characters.")
    pipeline = MeetingEvidencePipeline(meeting_id, max_segments=30_000)
    pipeline.grant_consent()
    try:
        for entry in artifact.entries:
            participant_resource = entry.participant or "unattributed"
            speaker_id = "meet:" + hashlib.sha256(
                participant_resource.encode("utf-8")
            ).hexdigest()[:24]
            # The shared evidence port caps each segment at 8,000 characters.
            # Split long Meet entries without dropping any transcript text.
            chunks = [entry.text[index:index + 8_000] for index in range(0, len(entry.text), 8_000)]
            for index, chunk in enumerate(chunks):
                pipeline.ingest(
                    segment_id=entry.resource_name + ':part:' + str(index),
                    speaker_id=speaker_id,
                    text=chunk,
                    started_at=datetime.fromisoformat(entry.start_time),
                    ended_at=datetime.fromisoformat(entry.end_time),
                    final=True,
                    confidence=None,
                    preserve_whitespace=True,
                )
        return build_report_draft(
            pipeline,
            meeting_title=meeting_title,
            platform="google_meet_post_meeting_artifact",
            started_at=datetime.fromisoformat(artifact.conference_start),
            ended_at=datetime.fromisoformat(artifact.conference_end),
            ai_disclosure=(
                "Quantum-AI did not join or record this meeting live. "
                "This founder-invoked report was generated after the meeting "
                "from a Google Meet transcript artifact."
            ),
        )
    finally:
        pipeline.close()
