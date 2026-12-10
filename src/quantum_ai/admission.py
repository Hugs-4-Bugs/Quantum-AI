"""Identity-aware lobby admission with participant-side confirmation.
A display name, email, or self-asserted affiliation is not proof of identity.
An established participant may vouch for a joiner's claimed meeting side; this
is contextual confirmation, not cryptographic identity verification.
"""
from __future__ import annotations
from dataclasses import dataclass
from enum import StrEnum

class AdmissionAction(StrEnum):
    ADMIT = "admit"
    HOLD = "hold"
    DENY = "deny"

class MeetingSide(StrEnum):
    FOUNDER = "founder"
    CLIENT = "client"
    THIRD_PARTY = "third_party"
    UNKNOWN = "unknown"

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
class EstablishedParticipant:
    participant_id: str
    display_name: str
    side: MeetingSide
    established_by: str

@dataclass(frozen=True, slots=True)
class SideConfirmation:
    request_id: str
    confirmer_id: str
    claimed_side: MeetingSide
    confirms_affiliation: bool
    stated_purpose: str | None = None

@dataclass(frozen=True, slots=True)
class AdmissionDecision:
    action: AdmissionAction
    reason: str
    requires_founder_approval: bool
    ask_existing_participant: bool = False
    question: str | None = None

@dataclass(frozen=True, slots=True)
class AdmissionPolicy:
    # Per-meeting setting comes from validated founder delegation, never model output.
    open_admission: bool = False
    admit_invited_automatically: bool = True
    require_side_confirmation_for_unlisted: bool = True

def side_confirmation_question(request: JoinRequest) -> str:
    name = request.display_name.strip() or "A participant"
    return (
        f"{name} is requesting to join. Are they from your side "
        f"(your organization/team), the other party's side, or a third party? "
        "If you recognize them, please confirm their name and why they are joining. "
        "This is a meeting-side confirmation, not independent identity verification."
    )

def decide_admission(request: JoinRequest, policy: AdmissionPolicy, *,
                     established_participants: tuple[EstablishedParticipant, ...] = (),
                     confirmation: SideConfirmation | None = None) -> AdmissionDecision:
    """Apply hard security gates, then invitation and side-vouch rules."""
    if not request.request_id.strip() or not request.display_name.strip():
        return AdmissionDecision(AdmissionAction.HOLD, "Missing join-request identity metadata.", True)
    if request.explicitly_blocked:
        return AdmissionDecision(AdmissionAction.DENY, "Participant is explicitly blocked by the host.", True)
    if request.security_flag:
        return AdmissionDecision(AdmissionAction.HOLD, "Security review required: " + request.security_flag, True)
    if request.is_invited and policy.admit_invited_automatically:
        return AdmissionDecision(AdmissionAction.ADMIT, "Recognized invitee; admitted under host policy.", False)
    if confirmation is None:
        return AdmissionDecision(
            AdmissionAction.HOLD,
            "Unlisted guest is held while Quantum-AI asks an established participant to confirm which side they belong to.",
            True, ask_existing_participant=True, question=side_confirmation_question(request))
    known_confirmer = next((p for p in established_participants if p.participant_id == confirmation.confirmer_id), None)
    if confirmation.request_id != request.request_id or known_confirmer is None:
        return AdmissionDecision(AdmissionAction.HOLD,
            "Confirmation does not match this request or was not given by an established meeting participant.", True)
    if not confirmation.confirms_affiliation or confirmation.claimed_side in (MeetingSide.UNKNOWN, MeetingSide.THIRD_PARTY):
        return AdmissionDecision(AdmissionAction.HOLD, "No trusted meeting-side vouch was provided; founder review is required.", True)
    return AdmissionDecision(AdmissionAction.ADMIT,
        f"Unlisted guest vouched for as {confirmation.claimed_side.value} side by an established participant ({known_confirmer.display_name}). This is contextual confirmation, not verified identity.", False)

def open_admission_policy() -> AdmissionPolicy:
    """Explicit founder preset; still asks for a side-vouch for unlisted guests."""
    return AdmissionPolicy(open_admission=True, admit_invited_automatically=True)
