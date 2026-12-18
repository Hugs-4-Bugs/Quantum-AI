"""Build a founder-reviewable classified report from consented transcript evidence."""
from __future__ import annotations

from datetime import datetime

from .evidence_pipeline import MeetingEvidencePipeline, EvidencePipelineError
from .report import MeetingReport, Evidence, EvidenceKind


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
    """Create a private evidence-preserving draft; semantics remain explicitly unclassified."""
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

    ordered = sorted(evidence, key=lambda item: item.started_at)
    participants = tuple(dict.fromkeys(item.speaker_label for item in ordered))
    participant_context = pipeline.participant_context()
    transcript_lines = tuple(
        f"[{item.started_at.isoformat()}] {item.speaker_label}: {item.text} "
        f"(evidence: {item.evidence_ref}; confidence: "
        f"{item.confidence if item.confidence is not None else 'not supplied'})"
        for item in ordered
    )
    # Raw transcript is an assertion/source record, not a semantically verified fact.
    register = tuple(Evidence(
        source_ref=item.evidence_ref,
        statement=item.text,
        confidence=str(item.confidence) if item.confidence is not None else "not supplied",
        kind=EvidenceKind.PARTICIPANT_ASSERTION,
        speaker=item.speaker_label,
    ) for item in ordered)
    limitations = (
        "Transcript statements are participant assertions, not independently verified facts.",
        "Decisions, commitments, action owners and due dates have not been inferred from transcript wording.",
        "Speaker labels are only as reliable as explicit registry-backed attribution.",
        "Founder must classify, correct and approve evidence before external use.",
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
        evidence_register=register,
    )
