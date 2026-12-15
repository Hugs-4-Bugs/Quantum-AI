"""Read-only Google Meet roster reader for a single active, delegated capture.

Roster display labels are meeting metadata, not speaker attribution. This module
never maps diarization clusters to people and never controls Meet UI.
"""
from __future__ import annotations

from typing import Callable

from .google_meet_conference import GoogleMeetConferenceDiscovery
from .google_meet_participants import GoogleMeetParticipantsClient


class MeetingRosterError(RuntimeError):
    """Safe roster discovery/polling error."""


class MeetingRosterReader:
    def __init__(self, meeting_url: str, token_provider: Callable[[], str]) -> None:
        if not callable(token_provider):
            raise ValueError("A Google access-token provider is required.")
        try:
            discovery = GoogleMeetConferenceDiscovery(token_provider, timeout=5)
            active = discovery.discover_active(meeting_url)
        except Exception as exc:
            raise MeetingRosterError(
                f"Could not resolve the active Google Meet participant roster ({type(exc).__name__})."
            ) from None
        self._conference_record_name = active.conference_record_name
        self._client = GoogleMeetParticipantsClient(token_provider, monitor=None, timeout=5)

    @classmethod
    def from_vault(
        cls, meeting_url: str, *, expected_google_subject: str, expected_google_email: str,
    ) -> "MeetingRosterReader":
        try:
            from .google_oauth import GoogleTokenProvider
            provider = GoogleTokenProvider.from_vault()
            identity = provider.verify_identity()
            if (identity.get("sub") != expected_google_subject
                    or identity.get("email", "").casefold() != expected_google_email.casefold()):
                raise MeetingRosterError(
                    "Google Meet roster OAuth identity does not match the authenticated Vexa browser identity."
                )
            return cls(meeting_url, provider.access_token)
        except MeetingRosterError:
            raise
        except Exception as exc:
            raise MeetingRosterError(
                f"Approved Google Meet read-only authorization is unavailable ({type(exc).__name__})."
            ) from None

    def poll_once(self) -> tuple[dict[str, str | bool | None], ...]:
        try:
            snapshot = self._client.poll_once(self._conference_record_name)
        except Exception as exc:
            raise MeetingRosterError(
                f"Google Meet participant roster polling failed ({type(exc).__name__})."
            ) from None
        return tuple({
            "participant_resource_name": item.participant_resource_name,
            "display_label": item.display_label,
            "identity_kind": item.identity_kind,
            "google_user_resource_id": item.google_user_resource_id,
            "identity_verified": item.identity_verified,
        } for item in snapshot.participants)
