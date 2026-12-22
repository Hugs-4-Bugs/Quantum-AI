"""Privacy-minimized audit event primitives; storage adapter is intentionally separate."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
import re
from uuid import uuid4


class AuditEventType(StrEnum):
    DELEGATION_ACCEPTED = "delegation.accepted"
    CONSENT_GRANTED = "consent.granted"
    CONSENT_DENIED = "consent.denied"
    CONSENT_WITHDRAWN = "consent.withdrawn"
    BOT_JOIN_REQUESTED = "bot.join_requested"
    TRANSCRIPT_RECEIVED = "transcript.received"
    BOT_JOINED = "bot.joined"  # Retained for older ledger readers.
    BOT_LEFT = "bot.left"
    RUNTIME_BLOCKED = "runtime.blocked"
    HANDOVER_COMPLETED = "handover.completed"
    REPORT_CREATED = "report.created"
    REPORT_CORRECTED = "report.corrected"
    REPORT_EXPORTED = "report.exported"
    FOUNDER_APPROVAL_CONSUMED = "founder_approval.consumed"
    FOUNDER_APPROVAL_RECORDED = "founder_approval.recorded"
    COMMITMENT_AUTHORIZED = "commitment.authorized"
    COMMITMENT_BLOCKED = "commitment.blocked"
    SPEECH_STARTED = "speech.started"


@dataclass(frozen=True, slots=True)
class AuditEvent:
    event_id: str
    event_type: AuditEventType
    occurred_at: datetime
    delegation_id: str
    meeting_id: str
    actor_ref: str
    reason_code: str


def new_audit_event(
    event_type: AuditEventType,
    delegation_id: str,
    meeting_id: str,
    actor_ref: str,
    reason_code: str,
) -> AuditEvent:
    """Create metadata-only event. Do not pass audio, transcript, secrets or PII."""
    if not isinstance(event_type, AuditEventType):
        raise ValueError("audit event type must be a registered AuditEventType")

    # Audit fields are opaque identifiers/reason codes, never free-form content.
    # Reject email addresses, URLs, whitespace/control characters and secret-like
    # values before they can enter the append-only ledger.
    def validate_identifier(value: str, field: str) -> str:
        if not isinstance(value, str) or not value or len(value) > 256:
            raise ValueError(f"audit {field} must be a bounded opaque identifier")
        if "://" in value or "@" in value or not re.fullmatch(r"[A-Za-z0-9._:/-]+", value):
            raise ValueError(f"audit {field} must not contain free-form or personal content")
        return value

    delegation_id = validate_identifier(delegation_id, "delegation_id")
    meeting_id = validate_identifier(meeting_id, "meeting_id")
    actor_ref = validate_identifier(actor_ref, "actor_ref")
    if not isinstance(reason_code, str) or not re.fullmatch(r"[a-z0-9_.:-]{1,160}", reason_code):
        raise ValueError("audit reason_code must be a registered-style lowercase code")

    return AuditEvent(
        event_id=str(uuid4()),
        event_type=event_type,
        occurred_at=datetime.now(timezone.utc),
        delegation_id=delegation_id,
        meeting_id=meeting_id,
        actor_ref=actor_ref,
        reason_code=reason_code,
    )
