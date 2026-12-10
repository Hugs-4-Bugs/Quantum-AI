"""Identity-safe founder presence detection from authenticated Meet participant data.

Google Meet participant resources expose signed-in user resource IDs, not a guaranteed
email address. This monitor matches the configured Google user resource ID only; it
never trusts display names, transcript speaker labels, voiceprints or anonymous users.
"""
from __future__ import annotations
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class PresenceState(StrEnum):
    UNKNOWN = "unknown"
    PRESENT = "present"
    ABSENT = "absent"


@dataclass(frozen=True, slots=True)
class PresenceObservation:
    state: PresenceState
    consecutive_samples: int
    reason: str


class FounderPresenceMonitor:
    """Debounce founder presence from a Google Meet participants.list response.

    Input must come directly from an authenticated Google Meet API response over
    HTTPS, after all nextPageToken pages have been collected by the API adapter.
    """
    def __init__(self, founder_google_user_resource: str, *, consecutive_samples: int = 2):
        if not isinstance(founder_google_user_resource, str) or not founder_google_user_resource.startswith("users/") or len(founder_google_user_resource) > 256:
            raise ValueError("A stable Google user resource ID in users/{id} format is required.")
        if not 1 <= consecutive_samples <= 10:
            raise ValueError("consecutive_samples must be between 1 and 10.")
        self.founder_user = founder_google_user_resource
        self.required_samples = consecutive_samples
        self._present_count = 0
        self._absent_count = 0
        self._stable: PresenceState | None = None

    def observe(self, payload: dict[str, Any]) -> PresenceObservation:
        if not isinstance(payload, dict) or not isinstance(payload.get("participants"), list):
            self._reset_samples()
            return PresenceObservation(PresenceState.UNKNOWN, 0, "invalid participant snapshot")
        participants = payload["participants"]
        if len(participants) > 250:
            self._reset_samples()
            return PresenceObservation(PresenceState.UNKNOWN, 0, "participant page exceeds API bound")
        found = False
        for participant in participants:
            if not isinstance(participant, dict):
                self._reset_samples()
                return PresenceObservation(PresenceState.UNKNOWN, 0, "malformed participant record")
            signed_in = participant.get("signedinUser")
            if signed_in is not None and not isinstance(signed_in, dict):
                self._reset_samples()
                return PresenceObservation(PresenceState.UNKNOWN, 0, "malformed signed-in identity")
            if isinstance(signed_in, dict) and signed_in.get("user") == self.founder_user:
                if participant.get("latestEndTime") is None:
                    found = True
        if found:
            self._present_count += 1
            self._absent_count = 0
            if self._present_count >= self.required_samples:
                self._stable = PresenceState.PRESENT
            return PresenceObservation(
                self._stable or PresenceState.UNKNOWN, self._present_count,
                "exact signed-in Google user resource is active" if self._stable is PresenceState.PRESENT else "awaiting presence debounce",
            )
        self._absent_count += 1
        self._present_count = 0
        if self._absent_count >= self.required_samples:
            self._stable = PresenceState.ABSENT
        return PresenceObservation(
            self._stable or PresenceState.UNKNOWN, self._absent_count,
            "founder absent in consecutive authenticated snapshots" if self._stable is PresenceState.ABSENT else "awaiting absence debounce",
        )

    def _reset_samples(self):
        self._present_count = 0
        self._absent_count = 0
