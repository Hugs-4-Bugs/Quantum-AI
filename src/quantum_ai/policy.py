"""Deterministic safety and authority policy. No LLM output can override this module."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum


class MeetingMode(StrEnum):
    FULL_DELEGATION = "full_delegation"
    LATE_ARRIVAL_COVER = "late_arrival_cover"
    NOTES_ONLY = "notes_only"
    CAPTURE_ONLY = "capture_only"


class DelegationStatus(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"
    CONSUMED = "consumed"


class GateDecision(StrEnum):
    ALLOW = "allow"
    BLOCK = "block"


@dataclass(frozen=True, slots=True)
class Delegation:
    delegation_id: str
    meeting_id: str
    platform: str
    mode: MeetingMode
    issued_at: datetime
    expires_at: datetime
    founder_principal: str
    authority_profile: str
    status: DelegationStatus = DelegationStatus.ACTIVE


@dataclass(frozen=True, slots=True)
class RuntimeReadiness:
    platform_supported: bool
    ai_disclosure_delivered: bool
    consent_granted: bool
    consent_not_withdrawn: bool
    go_inference_authorized: bool
    media_routes_approved: bool
    cost_within_limit: bool


@dataclass(frozen=True, slots=True)
class PolicyResult:
    decision: GateDecision
    reason: str


def evaluate_join(
    delegation: Delegation | None,
    requested_meeting_id: str,
    readiness: RuntimeReadiness,
    now: datetime | None = None,
) -> PolicyResult:
    """Fail closed. Join permission is never inferred from model-generated text."""
    now = now or datetime.now(timezone.utc)
    if delegation is None:
        return PolicyResult(GateDecision.BLOCK, "explicit delegation is required")
    if delegation.status is not DelegationStatus.ACTIVE:
        return PolicyResult(GateDecision.BLOCK, f"delegation is {delegation.status.value}")
    timestamps = (now, delegation.issued_at, delegation.expires_at)
    if any(value.tzinfo is None or value.utcoffset() is None for value in timestamps):
        return PolicyResult(GateDecision.BLOCK, "timezone-aware timestamps with valid UTC offsets are required")
    if delegation.issued_at > now:
        return PolicyResult(GateDecision.BLOCK, "delegation cannot be used before its issue time")
    if delegation.expires_at <= delegation.issued_at:
        return PolicyResult(GateDecision.BLOCK, "delegation expiry must follow its issue time")
    if now >= delegation.expires_at:
        return PolicyResult(GateDecision.BLOCK, "delegation has expired")
    if requested_meeting_id != delegation.meeting_id:
        return PolicyResult(GateDecision.BLOCK, "meeting does not match delegated meeting")
    if delegation.mode is MeetingMode.NOTES_ONLY:
        return PolicyResult(GateDecision.BLOCK, "notes-only delegation cannot join or speak")
    required = {
        "platform support": readiness.platform_supported,
        "AI disclosure": readiness.ai_disclosure_delivered,
        "participant consent": readiness.consent_granted,
        "consent remains active": readiness.consent_not_withdrawn,
        "zero-cost policy": readiness.cost_within_limit,
    }
    # Capture-only relies on Vexa transcript transport, not a local Meet
    # microphone/speaker route. Duplex media remains mandatory for speaking modes.
    if delegation.mode is not MeetingMode.CAPTURE_ONLY:
        required["approved media routes"] = readiness.media_routes_approved
        required["authorized ChatGPT Go inference"] = readiness.go_inference_authorized
    missing = [name for name, ok in required.items() if not ok]
    if missing:
        return PolicyResult(GateDecision.BLOCK, "readiness gate failed: " + ", ".join(missing))
    return PolicyResult(GateDecision.ALLOW, "delegation and all readiness gates passed")


def may_make_commitment(
    commitment_type: str,
    explicit_founder_approval: bool = False,
) -> PolicyResult:
    """High-impact commitments require a separately recorded founder approval."""
    restricted = {
        "pricing", "discount", "scope", "delivery_date", "sla", "legal_terms",
        "refund", "hiring_decision", "offer", "spend", "resource_allocation",
    }
    if commitment_type not in restricted:
        return PolicyResult(GateDecision.ALLOW, "within ordinary discovery authority")
    if explicit_founder_approval:
        return PolicyResult(GateDecision.ALLOW, "explicit founder approval supplied")
    return PolicyResult(GateDecision.BLOCK, f"{commitment_type} requires founder approval")
