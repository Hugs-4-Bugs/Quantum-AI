"""Small deterministic meeting lifecycle state machine."""
from __future__ import annotations

from enum import StrEnum


class MeetingState(StrEnum):
    IDLE = "idle"
    DELEGATED = "delegated"
    RESOLVED = "resolved"
    PREPARED = "prepared"
    CONSENT_PENDING = "consent_pending"
    AUTHORIZED = "authorized"
    JOINING = "joining"
    IN_MEETING = "in_meeting"
    HANDOVER_PENDING = "handover_pending"
    SAFE_MODE = "safe_mode"
    ENDING = "ending"
    REPORTING = "reporting"
    COMPLETE = "complete"
    BLOCKED = "blocked"
    FAILED = "failed"


_ALLOWED: dict[MeetingState, set[MeetingState]] = {
    MeetingState.IDLE: {MeetingState.DELEGATED},
    MeetingState.DELEGATED: {MeetingState.RESOLVED, MeetingState.BLOCKED},
    MeetingState.RESOLVED: {MeetingState.PREPARED, MeetingState.BLOCKED},
    MeetingState.PREPARED: {MeetingState.CONSENT_PENDING, MeetingState.BLOCKED},
    MeetingState.CONSENT_PENDING: {MeetingState.AUTHORIZED, MeetingState.BLOCKED},
    MeetingState.AUTHORIZED: {MeetingState.JOINING, MeetingState.BLOCKED},
    MeetingState.JOINING: {MeetingState.IN_MEETING, MeetingState.SAFE_MODE, MeetingState.FAILED},
    MeetingState.IN_MEETING: {MeetingState.HANDOVER_PENDING, MeetingState.SAFE_MODE, MeetingState.ENDING, MeetingState.FAILED},
    MeetingState.HANDOVER_PENDING: {MeetingState.IN_MEETING, MeetingState.ENDING, MeetingState.SAFE_MODE},
    MeetingState.SAFE_MODE: {MeetingState.ENDING, MeetingState.FAILED},
    MeetingState.ENDING: {MeetingState.REPORTING, MeetingState.FAILED},
    MeetingState.REPORTING: {MeetingState.COMPLETE, MeetingState.FAILED},
    MeetingState.BLOCKED: set(),
    MeetingState.FAILED: set(),
    MeetingState.COMPLETE: set(),
}


class InvalidTransition(ValueError):
    pass


def transition(current: MeetingState, target: MeetingState) -> MeetingState:
    if target not in _ALLOWED[current]:
        raise InvalidTransition(f"transition not allowed: {current.value} -> {target.value}")
    return target
