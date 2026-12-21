"""Deterministic safety and authority policy. No LLM output can override this module."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Callable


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


@dataclass(frozen=True, slots=True)
class FounderApprovalEvidence:
    """Native-signed approval receipt; the dataclass alone is never authorization."""

    approval_id: str
    meeting_id: str
    commitment_type: str
    approved_at: datetime
    founder_principal: str = ""
    action_digest: str = ""
    nonce: bytes = b""
    signature: bytes = b""


FOUNDER_APPROVAL_MAX_AGE = timedelta(minutes=5)

RESTRICTED_COMMITMENTS = frozenset({
    "pricing", "discount", "scope", "delivery_date", "sla", "legal_terms",
    "refund", "hiring_decision", "offer", "spend", "resource_allocation",
})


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
    *,
    meeting_id: str,
    founder_approval: FounderApprovalEvidence | None = None,
    approval_verifier: Callable[[FounderApprovalEvidence], bool] | None = None,
    action_summary: str | None = None,
    now: datetime | None = None,
) -> PolicyResult:
    """Authorize only registered commitments with verified, meeting-scoped approval.

    A boolean such as `founder_approved=True` is deliberately not accepted: it is
    caller-asserted state, not proof of founder identity or approval. A restricted
    commitment requires a recent approval receipt bound to this meeting and action,
    plus a trusted verifier that atomically rejects duplicate/replayed receipts. No
    verifier is configured by default, so consequential commitments remain blocked
    until an authenticated approval integration exists.
    """
    if not isinstance(commitment_type, str) or not commitment_type.strip():
        return PolicyResult(GateDecision.BLOCK, "commitment type is required")
    kind = commitment_type.strip().casefold()
    if kind not in RESTRICTED_COMMITMENTS:
        return PolicyResult(
            GateDecision.BLOCK,
            "this commitment gate authorizes only registered consequential commitment types; "
            "conversation and non-binding actions require a separate authorized policy",
        )

    if not isinstance(meeting_id, str) or not meeting_id.strip():
        return PolicyResult(GateDecision.BLOCK, "a verified meeting identifier is required")
    if not isinstance(founder_approval, FounderApprovalEvidence):
        return PolicyResult(GateDecision.BLOCK, "verified founder approval evidence is required")
    if approval_verifier is None or not callable(approval_verifier):
        return PolicyResult(GateDecision.BLOCK, "no trusted founder approval verifier is configured")
    if (
        not isinstance(founder_approval.approval_id, str)
        or not founder_approval.approval_id.strip()
        or founder_approval.meeting_id != meeting_id
        or founder_approval.commitment_type != kind
    ):
        return PolicyResult(GateDecision.BLOCK, "founder approval evidence does not match this meeting and action")
    if action_summary is not None:
        if not isinstance(action_summary, str) or not action_summary.strip() or len(action_summary) > 2000:
            return PolicyResult(GateDecision.BLOCK, "a bounded founder-reviewed action summary is required")
        expected_digest = hashlib.sha256(action_summary.strip().encode("utf-8")).hexdigest()
        if founder_approval.action_digest != expected_digest:
            return PolicyResult(GateDecision.BLOCK, "founder approval evidence does not match the exact action summary")
    elif founder_approval.action_digest:
        return PolicyResult(GateDecision.BLOCK, "the approved action summary is required to consume this receipt")

    current_time = now or datetime.now(timezone.utc)
    approved_at = founder_approval.approved_at
    if (
        not isinstance(current_time, datetime)
        or current_time.tzinfo is None
        or current_time.utcoffset() is None
        or not isinstance(approved_at, datetime)
        or approved_at.tzinfo is None
        or approved_at.utcoffset() is None
    ):
        return PolicyResult(GateDecision.BLOCK, "approval timestamps must be timezone-aware")
    age = current_time.astimezone(timezone.utc) - approved_at.astimezone(timezone.utc)
    if age < timedelta(seconds=-30) or age > FOUNDER_APPROVAL_MAX_AGE:
        return PolicyResult(GateDecision.BLOCK, "founder approval evidence is expired or not yet valid")
    try:
        verified = approval_verifier(founder_approval) is True
    except Exception:
        verified = False
    if not verified:
        return PolicyResult(GateDecision.BLOCK, "founder approval evidence could not be authenticated")
    return PolicyResult(GateDecision.ALLOW, "authenticated founder approval matches this meeting and action")
