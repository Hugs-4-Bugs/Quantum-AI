"""Consent- and policy-gated participant addressing helpers.

Identity comes only from explicit SpeakerAttributionRegistry mappings. This module
formats deterministic greetings; it does not perform inference, diarization, or TTS.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .policy import (
    Delegation, GateDecision, MeetingMode, RuntimeReadiness, evaluate_join,
)
from .speaker_attribution import SpeakerIdentity, AttributionBasis


class MeetingInteractionBlocked(RuntimeError):
    """Raised when participant-facing interaction is not authorized."""


@dataclass(frozen=True, slots=True)
class ParticipantGreeting:
    participant_label: str
    greeting: str
    timezone_name: str
    local_hour: int


def build_participant_greeting(
    identity: SpeakerIdentity,
    *,
    now: datetime,
    meeting_timezone: str,
    delegation: Delegation,
    requested_meeting_id: str,
    readiness: RuntimeReadiness,
    first_contact: bool = True,
) -> ParticipantGreeting | None:
    """Build a first-contact greeting from a verified identity and meeting-local time.

    The existing deterministic join policy is re-evaluated here, including active
    delegation, meeting binding, consent, disclosure, zero-cost and Go authorization.
    CAPTURE_ONLY and NOTES_ONLY cannot produce participant-facing greetings.
    """
    if not first_contact:
        return None
    if not isinstance(identity, SpeakerIdentity) or identity.basis not in (
        AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
        AttributionBasis.AUTHENTICATED_PLATFORM_RESOURCE,
    ):
        raise MeetingInteractionBlocked("A verified participant identity mapping is required.")
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be a timezone-aware datetime.")
    if not isinstance(delegation, Delegation) or delegation.mode not in (
        MeetingMode.FULL_DELEGATION, MeetingMode.LATE_ARRIVAL_COVER,
    ):
        raise MeetingInteractionBlocked("CAPTURE_ONLY and NOTES_ONLY cannot greet or speak.")
    if not isinstance(readiness, RuntimeReadiness):
        raise MeetingInteractionBlocked("A complete runtime readiness snapshot is required.")
    decision = evaluate_join(delegation, requested_meeting_id, readiness, now=now)
    if decision.decision is not GateDecision.ALLOW:
        raise MeetingInteractionBlocked("Participant-facing interaction blocked: " + decision.reason)
    if not isinstance(meeting_timezone, str) or not meeting_timezone.strip():
        raise ValueError("A valid IANA meeting timezone is required.")
    try:
        local_now = now.astimezone(ZoneInfo(meeting_timezone))
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("meeting_timezone must be a valid IANA timezone.") from exc

    hour = local_now.hour
    if 5 <= hour < 12:
        salutation = "Good morning"
    elif 12 <= hour < 17:
        salutation = "Good afternoon"
    elif 17 <= hour < 22:
        salutation = "Good evening"
    else:
        salutation = "Hello"
    label = identity.display_label.strip()
    return ParticipantGreeting(
        participant_label=label,
        greeting=f"{salutation}, {label}.",
        timezone_name=meeting_timezone,
        local_hour=hour,
    )
