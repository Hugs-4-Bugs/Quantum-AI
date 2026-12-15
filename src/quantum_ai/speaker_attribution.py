"""Speaker diarization attribution with explicit identity-proof boundaries.

Provider speaker labels are cluster IDs, not people. Mapping to a person requires
an explicit founder confirmation or authenticated platform participant resource ID.
Display names and email text alone are never accepted as proof.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


_IDENTITY_PROOF = object()


class AttributionError(ValueError):
    pass


class AttributionBasis(StrEnum):
    FOUNDER_LIVE_CONFIRMATION = "founder_live_confirmation"
    AUTHENTICATED_PLATFORM_RESOURCE = "authenticated_platform_resource"


@dataclass(frozen=True, slots=True)
class SpeakerIdentity:
    speaker_id: str
    participant_resource_id: str
    display_label: str
    basis: AttributionBasis
    confirmed_by: str
    _proof: object = field(repr=False, compare=False)


def is_registry_confirmed_identity(identity: object) -> bool:
    return isinstance(identity, SpeakerIdentity) and identity._proof is _IDENTITY_PROOF


class SpeakerAttributionRegistry:
    def __init__(self) -> None:
        self._identities: dict[str, SpeakerIdentity] = {}

    def __contains__(self, speaker_id: str) -> bool:
        return speaker_id in self._identities

    def confirm(
        self, *, speaker_id: str, participant_resource_id: str,
        display_label: str, basis: AttributionBasis, confirmed_by: str,
    ) -> SpeakerIdentity:
        values = (speaker_id, participant_resource_id, display_label, confirmed_by)
        if any(not isinstance(v, str) or not v.strip() or len(v) > 200 for v in values):
            raise AttributionError("Speaker mapping fields must be non-empty and bounded.")
        if basis not in (AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
                         AttributionBasis.AUTHENTICATED_PLATFORM_RESOURCE):
            raise AttributionError("A recognized identity verification basis is required.")
        if speaker_id in self._identities:
            previous = self._identities[speaker_id]
            if previous.participant_resource_id != participant_resource_id:
                raise AttributionError("Speaker ID is already mapped; conflicting remap rejected.")
            return previous
        identity = SpeakerIdentity(speaker_id.strip(), participant_resource_id.strip(),
                                   display_label.strip(), basis, confirmed_by.strip(), _IDENTITY_PROOF)
        self._identities[speaker_id] = identity
        return identity

    def label_for(self, speaker_id: str) -> str:
        identity = self._identities.get(speaker_id)
        return identity.display_label if identity else "Unverified speaker"

    def identity_for(self, speaker_id: str) -> SpeakerIdentity | None:
        return self._identities.get(speaker_id)

    def clear(self) -> None:
        self._identities.clear()
