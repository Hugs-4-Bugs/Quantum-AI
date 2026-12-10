"""Meeting lobby admission policy.

Invitation membership is context, never the sole admission criterion. An
explicit founder-authorized open-admission mode admits every current waiter,
including unlisted guests. The mode must be deliberately enabled per meeting.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AdmissionAction(StrEnum):
    ADMIT = "admit"
    HOLD = "hold"
    DENY = "deny"


@dataclass(frozen=True, slots=True)
class JoinRequest:
    request_id: str
    display_name: str
    email: str | None = None
    organization: str | None = None
    is_invited: bool = False
    explicitly_blocked: bool = False
    security_flag: str | None = None


@dataclass(frozen=True, slots=True)
class AdmissionDecision:
    action: AdmissionAction
    reason: str
    requires_founder_approval: bool


@dataclass(frozen=True, slots=True)
class AdmissionPolicy:
    # This must come from the founder's per-meeting delegation, not model output.
    open_admission: bool = False
    admit_invited_automatically: bool = True
    hold_unknown_by_default: bool = True
    allow_security_hold_override: bool = False


def decide_admission(request: JoinRequest, policy: AdmissionPolicy) -> AdmissionDecision:
    """Decide admission without treating an invite list as an access whitelist."""
    if not request.request_id.strip() or not request.display_name.strip():
        return AdmissionDecision(AdmissionAction.HOLD, "Missing join-request identity metadata.", True)

    if request.explicitly_blocked:
        return AdmissionDecision(AdmissionAction.DENY, "Participant is explicitly blocked by the host.", True)

    if request.security_flag:
        return AdmissionDecision(
            AdmissionAction.HOLD,
            "Security review required: " + request.security_flag,
            True,
        )

    if request.is_invited and policy.admit_invited_automatically:
        return AdmissionDecision(AdmissionAction.ADMIT, "Recognized invitee; admitted under host policy.", False)

    if policy.open_admission:
        return AdmissionDecision(
            AdmissionAction.ADMIT,
            "Founder enabled open admission; invitation-list membership is not required.",
            False,
        )

    if policy.hold_unknown_by_default:
        return AdmissionDecision(
            AdmissionAction.HOLD,
            "Unlisted guest is not rejected; held for host review because open admission is disabled.",
            True,
        )

    return AdmissionDecision(AdmissionAction.HOLD, "No safe admission rule applies; host review required.", True)


def open_admission_policy() -> AdmissionPolicy:
    """Explicit policy preset for a founder-authorized open guest meeting."""
    return AdmissionPolicy(
        open_admission=True,
        admit_invited_automatically=True,
        hold_unknown_by_default=False,
    )
