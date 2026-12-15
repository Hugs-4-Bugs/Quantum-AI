"""Private, evidence-oriented Markdown report rendering."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Sequence


@dataclass(frozen=True, slots=True)
class Evidence:
    source_ref: str
    statement: str
    confidence: str = "unverified"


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


def render_markdown(report: MeetingReport) -> str:
    """Render a founder-only report. No email/send/export side effects."""
    def bullets(items: Sequence[str]) -> str:
        return "\n".join(f"- {item}" for item in items) if items else "- None recorded"

    decisions = "\n".join(
        f"- {item.statement} (source: {item.source_ref}; confidence: {item.confidence})"
        for item in report.decisions
    ) or "- None recorded"
    actions = "\n".join(
        f"- [ ] {item.description} — Owner: {item.owner}; Due: {item.due_date}; Status: {item.status}"
        for item in report.action_items
    ) or "- None recorded"
    participants = bullets(report.participants)
    return f"""# Meeting report: {report.meeting_title}

**Visibility:** Founder-only — review and redact before sharing externally.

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
{bullets(tuple(str(item.get('display_label', 'Unknown participant')) + ' — kind: ' + str(item.get('identity_kind', 'unknown')) + '; signed-in Google user resource present: ' + ('yes' if item.get('identity_verified') is True else 'no') for item in report.platform_roster))}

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

## Transcript limitations
{bullets(report.transcript_limitations)}

---
Generated from available meeting evidence. Unverified statements must not be treated as confirmed commitments.
"""
