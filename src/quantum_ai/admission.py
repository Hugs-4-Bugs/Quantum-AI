"""Fail-closed lobby policy; only a verified host can approve an entrant."""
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
    is_host: bool = False
    host_identity_verified: bool = False


@dataclass(frozen=True, slots=True)
class SideConfirmation:
    request_id: str
    confirmer_id: str
    claimed_side: MeetingSide
    confirms_affiliation: bool
    stated_purpose: str | None = None
    host_approved: bool | None = None


@dataclass(frozen=True, slots=True)
class AdmissionDecision:
    action: AdmissionAction
    reason: str
    requires_founder_approval: bool
    ask_existing_participant: bool = False
    question: str | None = None


@dataclass(frozen=True, slots=True)
class AdmissionPolicy:
    # Invitation membership is not sufficient authority to operate a lobby UI.
    open_admission: bool = False
    admit_invited_automatically: bool = False
    require_side_confirmation_for_unlisted: bool = True


def side_confirmation_question(request: JoinRequest) -> str:
    name = request.display_name.strip() or "A participant"
    invitation_note = (
        "This person appears on the meeting invitation. "
        if request.is_invited else
        "This person is not recognised from the meeting invitation. "
    )
    return (
        f"{invitation_note}{name} is waiting to join. Are you the meeting host, "
        "and do you explicitly approve admitting this person? Check their identity "
        "and purpose with the meeting participants before deciding. "
        "An invitation or display name is context, not host approval."
    )


def decide_admission(
    request: JoinRequest,
    policy: AdmissionPolicy,
    *,
    established_participants: tuple[EstablishedParticipant, ...] = (),
    confirmation: SideConfirmation | None = None,
) -> AdmissionDecision:
    """Only an exact, authenticated host decision can admit a lobby entrant."""
    if not request.request_id.strip() or not request.display_name.strip():
        return AdmissionDecision(
            AdmissionAction.HOLD, "Missing join-request identity metadata.", True,
        )
    if request.explicitly_blocked:
        return AdmissionDecision(
            AdmissionAction.DENY, "Participant is explicitly blocked by the host.", True,
        )
    if request.security_flag:
        return AdmissionDecision(
            AdmissionAction.HOLD, "Security review required: " + request.security_flag, True,
        )
    # A Calendar invite does not prove the lobby requester is the intended
    # person, and the bot may not admit anyone merely because the name matches.
    if confirmation is None:
        return AdmissionDecision(
            AdmissionAction.HOLD,
            "Lobby request is held for an explicit decision by the actual meeting host.",
            True, ask_existing_participant=True,
            question=side_confirmation_question(request),
        )
    if confirmation.request_id != request.request_id:
        return AdmissionDecision(
            AdmissionAction.HOLD, "Host decision does not match this lobby request.", True,
        )
    confirmer = next(
        (participant for participant in established_participants
         if participant.participant_id == confirmation.confirmer_id),
        None,
    )
    if confirmer is None:
        return AdmissionDecision(
            AdmissionAction.HOLD, "Decision came from an unrecognised participant.", True,
        )
    if not confirmer.is_host or not confirmer.host_identity_verified:
        return AdmissionDecision(
            AdmissionAction.HOLD,
            "Only the actual host with verified platform identity may decide lobby admission.",
            True, ask_existing_participant=True,
            question=side_confirmation_question(request),
        )
    if confirmation.host_approved is None:
        return AdmissionDecision(
            AdmissionAction.HOLD, "The verified host has not given an explicit admit/deny decision.", True,
            ask_existing_participant=True, question=side_confirmation_question(request),
        )
    if confirmation.host_approved is False:
        return AdmissionDecision(
            AdmissionAction.DENY, "The verified meeting host explicitly denied this join request.", False,
        )
    return AdmissionDecision(
        AdmissionAction.ADMIT,
        "The verified meeting host explicitly approved this exact lobby request.",
        False,
    )


def open_admission_policy() -> AdmissionPolicy:
    """Open meeting access never removes the requirement for host approval."""
    return AdmissionPolicy(
        open_admission=True,
        admit_invited_automatically=False,
        require_side_confirmation_for_unlisted=True,
    )
