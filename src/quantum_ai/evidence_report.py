"""Build a founder-reviewable report draft from consented transcript evidence.

This is intentionally deterministic and extractive: it does not pretend to infer
decisions, commitments, sentiment, or action owners from speech.
"""
from __future__ import annotations

from datetime import datetime

from .evidence_pipeline import MeetingEvidencePipeline, EvidencePipelineError
from .report import MeetingReport


class EvidenceReportError(ValueError):
    """The evidence cannot safely produce a report draft."""


def build_report_draft(
    pipeline: MeetingEvidencePipeline,
    *,
    meeting_title: str,
    platform: str,
    started_at: datetime,
    ended_at: datetime,
    ai_disclosure: str,
    platform_roster: tuple[dict[str, str | bool | None], ...] = (),
) -> MeetingReport:
    """Create a private transcript-backed draft; caller must review before sharing."""
    if not pipeline.consent_active:
        raise EvidenceReportError("Active consent is required to build a report.")
    if (started_at.tzinfo is None or started_at.utcoffset() is None
            or ended_at.tzinfo is None or ended_at.utcoffset() is None):
        raise EvidenceReportError("Report timestamps must be timezone-aware with valid UTC offsets.")
    if ended_at < started_at:
        raise EvidenceReportError("Meeting end cannot precede meeting start.")
    for name, value, limit in (
        ("meeting_title", meeting_title, 500),
        ("platform", platform, 100),
        ("ai_disclosure", ai_disclosure, 2000),
    ):
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise EvidenceReportError(f"{name} must be a non-empty string of at most {limit} characters.")
    try:
        evidence = pipeline.evidence_index()
    except EvidencePipelineError:
        raise EvidenceReportError("Consent is no longer active; report generation stopped.") from None

    # Python's sort is stable: equal-time entries retain their ingestion/source order.
    ordered = sorted(evidence, key=lambda item: item.started_at)
    participants = tuple(dict.fromkeys(item.speaker_label for item in ordered))
    participant_context = pipeline.participant_context()
    transcript_lines = tuple(
        f"[{item.started_at.isoformat()}] {item.speaker_label}: {item.text} "
        f"(evidence: {item.evidence_ref}; confidence: "
        f"{item.confidence if item.confidence is not None else 'not supplied'})"
        for item in ordered
    )
    limitations = (
        "This is an evidence-preserving draft, not an AI-generated meeting summary.",
        "Decisions, commitments, action owners, due dates, risks and intent have not been inferred.",
        "Speaker labels are only as reliable as the operator's explicit speaker mapping.",
        "Founder review and correction are required before any external sharing.",
    )
    if not ordered:
        limitations += ("No final transcript segments were available.",)
    return MeetingReport(
        meeting_title=meeting_title.strip(),
        platform=platform.strip(),
        started_at=started_at,
        ended_at=ended_at,
        ai_disclosure=ai_disclosure.strip(),
        consent_status="Active consent recorded; founder review required.",
        participants=participants,
        participant_context=participant_context,
        platform_roster=platform_roster,
        summary=transcript_lines,
        decisions=(),
        action_items=(),
        risks=(),
        open_questions=(),
        transcript_limitations=limitations,
    )
