"""Read-only Google Meet participant polling using caller-supplied OAuth credentials.

The caller owns Google OAuth, token refresh and scope consent. This module never
persists or logs tokens and never attempts lobby admission or meeting control.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlparse

from .founder_presence import FounderPresenceMonitor, PresenceObservation, PresenceState

API_ROOT = "https://meet.googleapis.com/v2"
MAX_PAGES = 20
MAX_PARTICIPANTS = 250
MAX_DISPLAY_LABEL = 120


class MeetParticipantsError(RuntimeError):
    """Safe-to-display participant API error."""


@dataclass(frozen=True, slots=True)
class MeetParticipant:
    """Platform participant roster entry; a display label is not identity proof."""

    participant_resource_name: str
    display_label: str
    identity_kind: str
    google_user_resource_id: str | None
    identity_verified: bool


@dataclass(frozen=True, slots=True)
class ParticipantSnapshot:
    observation: PresenceObservation
    participant_count: int
    pages_read: int
    participants: tuple[MeetParticipant, ...]


def _safe_display_label(value: object) -> str:
    if not isinstance(value, str):
        return "Unknown participant"
    cleaned = re.sub(r"[\x00-\x1f\x7f]", "", value).strip()
    if not cleaned:
        return "Unknown participant"
    return cleaned[:MAX_DISPLAY_LABEL]


def _participant_roster_entry(record_name: str, raw: dict) -> MeetParticipant | None:
    resource = raw.get("name")
    prefix = record_name + "/participants/"
    if not isinstance(resource, str) or not resource.startswith(prefix):
        return None
    suffix = resource[len(prefix):]
    if not suffix or "/" in suffix or len(suffix) > 256:
        return None

    signed_in = raw.get("signedinUser")
    anonymous = raw.get("anonymousUser")
    phone = raw.get("phoneUser")
    user_resource_id = None
    if isinstance(signed_in, dict):
        identity_kind = "signed_in_user"
        label = signed_in.get("displayName")
        candidate = signed_in.get("user")
        if isinstance(candidate, str) and re.fullmatch(r"users/[A-Za-z0-9_-]{1,256}", candidate):
            user_resource_id = candidate
    elif isinstance(anonymous, dict):
        identity_kind = "anonymous"
        label = anonymous.get("displayName")
    elif isinstance(phone, dict):
        identity_kind = "phone"
        label = phone.get("displayName")
    else:
        identity_kind = "unknown"
        label = None

    return MeetParticipant(
        participant_resource_name=resource,
        display_label=_safe_display_label(label),
        identity_kind=identity_kind,
        google_user_resource_id=user_resource_id,
        identity_verified=user_resource_id is not None,
    )


class GoogleMeetParticipantsClient:
    """Fetch a complete bounded participant snapshot and update founder presence.

    token_provider must return a currently valid Google OAuth access token with
    the Meet read scope required by the deployment. Refresh is the provider's job.
    """

    def __init__(
        self,
        token_provider: Callable[[], str],
        monitor: FounderPresenceMonitor | None = None,
        *,
        timeout: int = 15,
        opener=urllib.request.urlopen,
    ) -> None:
        if not callable(token_provider):
            raise ValueError("A Google OAuth token provider is required.")
        if not 1 <= timeout <= 60:
            raise ValueError("timeout must be between 1 and 60 seconds.")
        self._token_provider = token_provider
        self._monitor = monitor
        self._timeout = timeout
        self._opener = opener

    @staticmethod
    def _validate_record_name(record_name: str) -> str:
        if not isinstance(record_name, str) or not record_name.startswith("conferenceRecords/"):
            raise MeetParticipantsError("A Google Meet conference record resource name is required.")
        parts = record_name.split("/")
        if len(parts) != 2 or not parts[1] or len(parts[1]) > 256 or any(c in parts[1] for c in "?&#"):
            raise MeetParticipantsError("Invalid Google Meet conference record resource name.")
        return record_name

    def _get_page(self, url: str, token: str) -> dict:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname != "meet.googleapis.com":
            raise MeetParticipantsError("Refusing a non-Google Meet API URL.")
        request = urllib.request.Request(
            url,
            headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
            method="GET",
        )
        try:
            with self._opener(request, timeout=self._timeout) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise MeetParticipantsError("Google Meet participant response exceeded the size limit.")
            payload = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403, 404, 429):
                raise MeetParticipantsError(f"Google Meet participant API denied the request (HTTP {exc.code}).") from None
            raise MeetParticipantsError(f"Google Meet participant API failed (HTTP {exc.code}).") from None
        except MeetParticipantsError:
            raise
        except Exception as exc:
            raise MeetParticipantsError(f"Google Meet participant API unavailable ({type(exc).__name__}).") from None
        if not isinstance(payload, dict):
            raise MeetParticipantsError("Google Meet returned an invalid participant page.")
        return payload

    def poll_once(self, conference_record_name: str) -> ParticipantSnapshot:
        record = self._validate_record_name(conference_record_name)
        token = self._token_provider()
        if not isinstance(token, str) or not token.strip() or len(token) > 16_384:
            raise MeetParticipantsError("Google OAuth token provider returned no usable access token.")
        base = API_ROOT + "/" + urllib.parse.quote(record, safe="/") + "/participants"
        page_token = None
        seen_tokens: set[str] = set()
        participants: list[dict] = []
        roster: list[MeetParticipant] = []
        seen_resources: set[str] = set()
        pages = 0
        while True:
            params = {"pageSize": "100"}
            if page_token:
                params["pageToken"] = page_token
            payload = self._get_page(base + "?" + urllib.parse.urlencode(params), token)
            pages += 1
            batch = payload.get("participants", [])
            if not isinstance(batch, list):
                raise MeetParticipantsError("Google Meet participant list has an invalid shape.")
            if len(participants) + len(batch) > MAX_PARTICIPANTS:
                raise MeetParticipantsError("Meeting exceeds the configured participant safety bound.")
            participants.extend(batch)
            for raw in batch:
                if isinstance(raw, dict):
                    entry = _participant_roster_entry(record, raw)
                    if entry and entry.participant_resource_name not in seen_resources:
                        roster.append(entry)
                        seen_resources.add(entry.participant_resource_name)
            next_token = payload.get("nextPageToken")
            if next_token is None:
                break
            if not isinstance(next_token, str) or not next_token or next_token in seen_tokens:
                raise MeetParticipantsError("Google Meet returned an invalid or repeated page token.")
            if pages >= MAX_PAGES:
                raise MeetParticipantsError("Google Meet pagination exceeded the configured page bound.")
            seen_tokens.add(next_token)
            page_token = next_token
        if self._monitor is None:
            observation = PresenceObservation(PresenceState.UNKNOWN, 0, "roster-only snapshot; founder presence monitor not configured")
        else:
            observation = self._monitor.observe({"participants": participants})
            if observation.state.value == "unknown":
                raise MeetParticipantsError("Founder presence is unknown because the participant snapshot was invalid.")
        return ParticipantSnapshot(observation, len(participants), pages, tuple(roster))
