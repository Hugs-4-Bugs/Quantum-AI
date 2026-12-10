"""Resolve a Google Meet URL to its current conference record using Meet REST API."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable


class ConferenceDiscoveryError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class ActiveConference:
    space_name: str
    conference_record_name: str
    start_time: str | None


class GoogleMeetConferenceDiscovery:
    def __init__(self, token_provider: Callable[[], str], *, opener=urllib.request.urlopen, timeout: int = 15):
        if not callable(token_provider):
            raise ValueError("A Google access-token provider is required.")
        self.token_provider, self.opener, self.timeout = token_provider, opener, timeout

    def _get(self, path: str, params: dict[str, str] | None = None) -> dict:
        token = self.token_provider()
        if not isinstance(token, str) or not token.strip():
            raise ConferenceDiscoveryError("Google access token is unavailable.")
        url = "https://meet.googleapis.com/v2/" + path.lstrip("/")
        if params:
            url += "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
        try:
            with self.opener(request, timeout=self.timeout) as response:
                raw = response.read(1_000_001)
            if len(raw) > 1_000_000:
                raise ConferenceDiscoveryError("Google Meet response exceeded the size limit.")
            value = json.loads(raw)
        except urllib.error.HTTPError as exc:
            raise ConferenceDiscoveryError(f"Google Meet API request failed (HTTP {exc.code}).") from None
        except ConferenceDiscoveryError:
            raise
        except Exception as exc:
            raise ConferenceDiscoveryError(f"Google Meet API unavailable ({type(exc).__name__}).") from None
        if not isinstance(value, dict):
            raise ConferenceDiscoveryError("Google Meet returned an invalid response.")
        return value

    @staticmethod
    def _meeting_code(meeting_url: str) -> str:
        from .vexa import parse_google_meet_url
        ref = parse_google_meet_url(meeting_url)
        return ref.native_meeting_id

    def discover_active(self, meeting_url: str) -> ActiveConference:
        code = self._meeting_code(meeting_url)
        space = self._get("spaces/" + urllib.parse.quote(code, safe=""))
        space_name = space.get("name")
        if not isinstance(space_name, str) or not space_name.startswith("spaces/"):
            raise ConferenceDiscoveryError("Google Meet did not return a valid space resource.")
        active = space.get("activeConference")
        if isinstance(active, dict):
            record = active.get("conferenceRecord")
            if isinstance(record, str) and record.startswith("conferenceRecords/"):
                return ActiveConference(space_name, record, active.get("startTime"))
        # Fallback to the documented organizer-scoped conferenceRecords filter.
        escaped = space_name.replace("\\", "\\\\").replace('"', '\\"')
        records = self._get("conferenceRecords", {"filter": f'space.name = "{escaped}"', "pageSize": "100"})
        matches = []
        for item in records.get("conferenceRecords", []):
            if not isinstance(item, dict) or item.get("space") != space_name:
                continue
            if item.get("endTime") is None and isinstance(item.get("name"), str):
                matches.append(item)
        if len(matches) != 1:
            raise ConferenceDiscoveryError(
                "Could not identify exactly one active conference. The account may not be the organizer, "
                "the meeting may not have started, or Google may not expose its active record."
            )
        item = matches[0]
        return ActiveConference(space_name, item["name"], item.get("startTime"))
