"""Fail-closed meeting lifecycle, consent, founder handover and authority gates."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Callable

from .policy import (
    Delegation, DelegationStatus, GateDecision, FounderApprovalEvidence,
    MeetingMode, PolicyResult, may_make_commitment,
)


class SessionState(StrEnum):
    CREATED = "created"
    DISCLOSING = "disclosing"
    AWAITING_CONSENT = "awaiting_consent"
    ACTIVE = "active"
    HANDOVER_REQUESTED = "handover_requested"
    FOUNDER_CONTROL = "founder_control"
    STOPPED = "stopped"


class ConsentState(StrEnum):
    UNKNOWN = "unknown"
    GRANTED = "granted"
    DENIED = "denied"
    WITHDRAWN = "withdrawn"


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    event_type: str
    occurred_at: datetime
    detail: str


@dataclass(frozen=True, slots=True)
class RuntimeSnapshot:
    state: SessionState
    consent: ConsentState
    capture_enabled: bool
    speaking_enabled: bool
    inference_enabled: bool
    founder_present: bool
    handover_reason: str | None
    events: tuple[RuntimeEvent, ...]


class MeetingRuntime:
    """Coordinator only; deliberately does not claim to implement live media I/O.

    Participant-triggered inference remains disabled unless written provider
    authorization for this exact workflow has been obtained and recorded.
    """
    def __init__(
        self,
        delegation: Delegation,
        *,
        now: Callable[[], datetime] | None = None,
        delegation_verifier: Callable[[Delegation], bool] | None = None,
        founder_approval_verifier: Callable[[FounderApprovalEvidence], bool] | None = None,
    ) -> None:
        if not isinstance(delegation, Delegation):
            raise ValueError("an exact-event Delegation object is required")
        if not isinstance(delegation.meeting_id, str) or not delegation.meeting_id.strip():
            raise ValueError("delegation meeting_id is required")
        if not isinstance(delegation.mode, MeetingMode):
            raise ValueError("delegation must contain an explicit MeetingMode")
        self._delegation = delegation
        # Authority-bearing values are read-only properties of the frozen event
        # delegation; callers cannot mutate runtime identity or mode independently.
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._delegation_verifier = delegation_verifier
        self._founder_approval_verifier = founder_approval_verifier
        self._state = SessionState.CREATED
        self._consent = ConsentState.UNKNOWN
        self._capture = False
        self._speaking = False
        self._founder_present = False
        self._handover_reason: str | None = None
        self._events: list[RuntimeEvent] = []

    @property
    def delegation(self) -> Delegation:
        return self._delegation

    @property
    def meeting_id(self) -> str:
        return self._delegation.meeting_id

    def _event(self, kind: str, detail: str) -> None:
        self._events.append(RuntimeEvent(kind, self._now(), detail))

    def _require(self, state: SessionState) -> None:
        if self._state is not state:
            raise RuntimeError(f"Expected {state.value}; got {self._state.value}.")

    def begin_disclosure(self) -> None:
        self._require(SessionState.CREATED)
        self._state = SessionState.DISCLOSING
        self._event("disclosure_started", "Quantum-AI identifies itself as an AI representative.")

    def disclosure_delivered(self) -> None:
        self._require(SessionState.DISCLOSING)
        self._state = SessionState.AWAITING_CONSENT
        self._event("disclosure_delivered", "AI identity and capture purpose disclosed.")

    def record_consent(self, consent: ConsentState) -> None:
        self._require(SessionState.AWAITING_CONSENT)
        self._consent = consent
        if consent is ConsentState.GRANTED:
            self._capture = True
            self._state = SessionState.ACTIVE
            self._event("consent_granted", "Capture enabled within disclosed scope.")
        else:
            self._event("consent_not_granted", "Capture and speech disabled.")
            self.stop()

    def withdraw_consent(self, reason: str = "participant withdrew consent") -> None:
        self._consent = ConsentState.WITHDRAWN
        self._event("consent_withdrawn", reason)
        self.stop()

    def enable_speaking(self, *, output_route_verified: bool) -> None:
        """Fail closed: participant-facing speech is disabled pending provider authorization.

        Consent and an audio route are necessary but not sufficient. The current
        approved runtime has no authorized participant-triggered inference path.
        Local offline TTS remains available only through the explicit local audio
        test command, not through this meeting runtime.
        """
        self._require_active_consent()
        if not output_route_verified:
            raise RuntimeError("Speech output route has not been verified.")
        raise RuntimeError(
            "Meeting speech is disabled pending written provider authorization "
            "and an approved inference integration for this exact workflow."
        )

    def authorize_transcript_inference(self) -> PolicyResult:
        self._require_active_consent()
        self._event(
            "inference_blocked",
            "Participant-triggered inference is disabled by the SIWC terms compliance gate.",
        )
        return PolicyResult(
            GateDecision.BLOCK,
            "participant-triggered inference is disabled pending written provider authorization for this exact workflow",
        )

    def observe_founder_presence(self, present: bool) -> None:
        self._founder_present = present
        self._event("founder_presence", "present" if present else "not detected")
        if not present and self._state is SessionState.ACTIVE:
            self.request_handover("founder presence lost")

    def request_handover(self, reason: str) -> None:
        if self._state not in (SessionState.ACTIVE, SessionState.HANDOVER_REQUESTED):
            return
        self._speaking = False
        self._state = SessionState.HANDOVER_REQUESTED
        self._handover_reason = reason
        self._event("handover_requested", reason)

    def founder_accepts_handover(self) -> None:
        self._require(SessionState.HANDOVER_REQUESTED)
        if not self._founder_present:
            raise RuntimeError("Founder presence must be confirmed before handover.")
        self._state = SessionState.FOUNDER_CONTROL
        self._speaking = False
        self._event("founder_control", "Founder accepted control; AI speech remains disabled.")

    def founder_returns_control(self) -> None:
        self._require(SessionState.FOUNDER_CONTROL)
        if self._consent is not ConsentState.GRANTED:
            raise RuntimeError("Active participant consent is required.")
        self._state = SessionState.ACTIVE
        self._handover_reason = None
        self._event("ai_control_resumed", "Founder explicitly returned control.")

    def request_commitment(
        self, kind: str, approval: FounderApprovalEvidence | None = None,
        *, action_summary: str | None = None,
    ) -> PolicyResult:
        if self.delegation.mode not in (MeetingMode.FULL_DELEGATION, MeetingMode.LATE_ARRIVAL_COVER):
            result = PolicyResult(
                GateDecision.BLOCK,
                "CAPTURE_ONLY and NOTES_ONLY modes cannot authorize commitments",
            )
            self._event("commitment_blocked", result.reason)
            return result
        now = self._now()
        if not self._delegation_is_current_and_verified(now):
            result = PolicyResult(
                GateDecision.BLOCK,
                "a current exact-event delegation could not be authenticated",
            )
            self._event("commitment_blocked", result.reason)
            return result
        if self._state is not SessionState.ACTIVE or self._consent is not ConsentState.GRANTED:
            result = PolicyResult(
                GateDecision.BLOCK,
                "commitment actions require an active consented meeting with AI control",
            )
            self._event("commitment_blocked", result.reason)
            return result
        result = may_make_commitment(
            kind,
            meeting_id=self.meeting_id,
            founder_approval=approval,
            approval_verifier=self._founder_approval_verifier,
            action_summary=action_summary,
            now=now,
        )
        if result.decision is GateDecision.BLOCK:
            self._event("commitment_blocked", result.reason)
        else:
            self._event("commitment_authorized", "verified founder approval accepted")
        return result

    def _delegation_is_current_and_verified(self, now: datetime) -> bool:
        delegation = self.delegation
        if delegation.status is not DelegationStatus.ACTIVE:
            return False
        issued_at, expires_at = delegation.issued_at, delegation.expires_at
        if any(
            not isinstance(value, datetime)
            or value.tzinfo is None
            or value.utcoffset() is None
            for value in (now, issued_at, expires_at)
        ):
            return False
        current = now.astimezone(timezone.utc)
        issued = issued_at.astimezone(timezone.utc)
        expires = expires_at.astimezone(timezone.utc)
        if issued > current or expires <= issued or current >= expires:
            return False
        verifier = self._delegation_verifier
        if verifier is None or not callable(verifier):
            return False
        try:
            return verifier(delegation) is True
        except Exception:
            return False

    def stop(self) -> None:
        self._capture = False
        self._speaking = False
        self._state = SessionState.STOPPED
        self._event("runtime_stopped", "Capture and speech disabled.")

    def snapshot(self) -> RuntimeSnapshot:
        return RuntimeSnapshot(
            self._state, self._consent, self._capture, self._speaking,
            False,
            self._founder_present, self._handover_reason, tuple(self._events),
        )

    def _require_active_consent(self) -> None:
        if self._state not in (SessionState.ACTIVE, SessionState.FOUNDER_CONTROL) or self._consent is not ConsentState.GRANTED:
            raise RuntimeError("Active participant consent is required.")
