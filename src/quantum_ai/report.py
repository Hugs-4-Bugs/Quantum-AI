"""Private, evidence-oriented founder review reports."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Sequence


class EvidenceKind(StrEnum):
    FACT = "fact"
    PARTICIPANT_ASSERTION = "participant_assertion"
    HYPOTHESIS = "hypothesis"
    INFERENCE = "inference"
    REQUEST = "request"
    DECISION = "decision"
    COMMITMENT = "commitment"
    OPEN_QUESTION = "open_question"


@dataclass(frozen=True, slots=True)
class Evidence:
    source_ref: str
    statement: str
    confidence: str = "unverified"
    kind: EvidenceKind = EvidenceKind.DECISION
    speaker: str = "Unverified speaker"
    verified_by_founder: bool = False


@dataclass(frozen=True, slots=True)
class ActionItem:
    description: str
    owner: str = "Unassigned"
    due_date: str = "Not specified"
    status: str = "Open"


@dataclass(frozen=True, slots=True)
class MeetingReport:
    meeting_title: str
    platform: str
    started_at: datetime
    ended_at: datetime
    ai_disclosure: str
    consent_status: str
    participants: Sequence[str] = field(default_factory=tuple)
    participant_context: Sequence[dict[str, str]] = field(default_factory=tuple)
    platform_roster: Sequence[dict[str, str | bool | None]] = field(default_factory=tuple)
    summary: Sequence[str] = field(default_factory=tuple)
    decisions: Sequence[Evidence] = field(default_factory=tuple)
    action_items: Sequence[ActionItem] = field(default_factory=tuple)
    risks: Sequence[str] = field(default_factory=tuple)
    open_questions: Sequence[str] = field(default_factory=tuple)
    transcript_limitations: Sequence[str] = field(default_factory=tuple)
    evidence_register: Sequence[Evidence] = field(default_factory=tuple)
    review_status: str = "PENDING_FOUNDER_REVIEW"
    review_history: Sequence[str] = field(default_factory=tuple)


def correct_report_evidence(
    report: MeetingReport, *, source_ref: str, replacement: str | None,
    kind: EvidenceKind | str | None = None, founder_note: str,
) -> MeetingReport:
    """Return a corrected report copy; original remains unchanged and history is append-only."""
    if not isinstance(report, MeetingReport):
        raise TypeError("A MeetingReport is required.")
    if not isinstance(source_ref, str) or not source_ref.strip() or len(source_ref) > 500:
        raise ValueError("A valid evidence source reference is required.")
    if not isinstance(founder_note, str) or not founder_note.strip() or len(founder_note) > 2000:
        raise ValueError("A founder correction note is required.")
    rows = tuple(report.evidence_register)
    if not rows:
        raise ValueError("This report has no classified evidence register to correct.")
    matches = [i for i, item in enumerate(rows) if item.source_ref == source_ref]
    if len(matches) != 1:
        raise ValueError("The source reference must match exactly one evidence item.")
    idx = matches[0]
    prior = rows[idx]
    statement = prior.statement if replacement is None else replacement
    if not isinstance(statement, str) or not statement.strip() or len(statement) > 4000:
        raise ValueError("Corrected statement must contain 1–4000 characters.")
    new_kind = prior.kind if kind is None else EvidenceKind(kind)
    updated = list(rows)
    updated[idx] = replace(
        prior, statement=statement.strip(), kind=new_kind, verified_by_founder=True,
    )
    history = tuple(report.review_history) + (
        f"{source_ref}: founder correction ({prior.kind.value} -> {new_kind.value}); note: {founder_note.strip()}",
    )
    # Update only the decision/question projections associated with this source.
    # Preserve unrelated pre-existing decisions and questions that are not in the
    # classified evidence register; correcting one row must not erase them.
    decisions = [item for item in report.decisions if item.source_ref != source_ref]
    if new_kind is EvidenceKind.DECISION:
        decisions.append(updated[idx])
    questions = list(report.open_questions)
    if prior.kind is EvidenceKind.OPEN_QUESTION:
        try:
            questions.remove(prior.statement)
        except ValueError:
            pass
    if new_kind is EvidenceKind.OPEN_QUESTION and updated[idx].statement not in questions:
        questions.append(updated[idx].statement)
    # Keep every derived projection consistent with the corrected evidence.
    # In particular, redact/replace the old wording in the executive summary so
    # exports cannot leak the pre-correction transcript statement.
    summary = tuple(
        item.replace(prior.statement, statement) if prior.statement in item else item
        for item in report.summary
    )
    review_status = (
        "FOUNDER_REVIEWED"
        if all(item.verified_by_founder for item in updated)
        else "PENDING_FOUNDER_REVIEW"
    )
    return replace(
        report, evidence_register=tuple(updated), decisions=tuple(decisions),
        open_questions=tuple(questions), summary=summary,
        review_status=review_status, review_history=history,
    )


def render_markdown(report: MeetingReport) -> str:
    """Render a founder-only report. No email/send/export side effects."""
    def bullets(items: Sequence[str]) -> str:
        return "\n".join(f"- {item}" for item in items) if items else "- None recorded"

    register = "\n".join(
        f"- [{item.kind.value}] {item.statement} (source: {item.source_ref}; "
        f"speaker: {item.speaker}; confidence: {item.confidence}; "
        f"founder-confirmed: {'yes' if item.verified_by_founder else 'no'})"
        for item in report.evidence_register
    ) or "- No classified evidence recorded"

    decisions = "\n".join(
        f"- {item.statement} (source: {item.source_ref}; confidence: {item.confidence})"
        for item in report.decisions
    ) or "- None recorded"
    actions = "\n".join(
        f"- [ ] {item.description} — Owner: {item.owner}; Due: {item.due_date}; Status: {item.status}"
        for item in report.action_items
    ) or "- None recorded"
    participants = bullets(report.participants)
    history = bullets(report.review_history)
    return f"""# Meeting report: {report.meeting_title}

**Visibility:** Founder-only — review and redact before sharing externally.
**Review status:** {report.review_status}

## Meeting metadata
- Platform: {report.platform}
- Start: {report.started_at.isoformat()}
- End: {report.ended_at.isoformat()}
- AI disclosure: {report.ai_disclosure}
- Consent: {report.consent_status}

## Participants
{participants}

## Verified participant context
{bullets(tuple(str(item.get('display_label', 'Unverified speaker')) + ' — resource: ' + str(item.get('participant_resource_id', 'unknown')) + '; basis: ' + str(item.get('attribution_basis', 'unverified')) for item in report.participant_context))}

## Google Meet participant roster (platform display labels; not speaker attribution)
{bullets(tuple(str(item.get('display_label', 'Unknown participant')) + ' — kind: ' + str(item.get('identity_kind', 'unknown')) + '; signed-in Google user resource present: ' + ('yes' if item.get('identity_verified') is True or item.get('signed_in_user_resource_present') is True else 'no') for item in report.platform_roster))}

## Classified evidence register
{register}

## Executive summary
{bullets(report.summary)}

## Decisions and evidence
{decisions}

## Action items
{actions}

## Risks
{bullets(report.risks)}

## Open questions
{bullets(report.open_questions)}

## Founder correction history
{history}

## Transcript limitations
{bullets(report.transcript_limitations)}

---
Generated from available meeting evidence. Unverified statements must not be treated as confirmed commitments.
"""
