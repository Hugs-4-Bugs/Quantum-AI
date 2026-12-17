"""Read-only import of completed Google Meet transcript artifacts.

This adapter never joins a meeting or treats artifact retrieval as live capture.
The caller must first prove exact founder delegation for the Calendar occurrence.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Callable


API_ROOT = "https://meet.googleapis.com/v2/"
MAX_PAGE_BYTES = 1_000_000
MAX_PAGES = 100
MAX_ENTRIES = 10_000
TRANSCRIPT_RETENTION = timedelta(days=30)


class MeetArtifactError(RuntimeError):
    """Safe, non-secret-bearing Meet artifact import error."""


@dataclass(frozen=True, slots=True)
class TranscriptEntry:
    resource_name: str
    text: str
    start_time: str
    end_time: str
    participant: str | None
    language_code: str | None


@dataclass(frozen=True, slots=True)
class TranscriptArtifact:
    conference_record: str
    space: str
    conference_start: str
    conference_end: str
    transcript_resource: str
    entries: tuple[TranscriptEntry, ...]
    imported_at: str
    source: str = "Google Meet REST API v2"


def _parse_time(value: object, label: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise MeetArtifactError(f"Google Meet omitted {label}.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise MeetArtifactError(f"Google Meet returned malformed {label}.") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise MeetArtifactError(f"Google Meet returned timezone-naive {label}.")
    return parsed.astimezone(timezone.utc)


def _resource(value: object, prefix: str, label: str) -> str:
    if not isinstance(value, str) or not value.startswith(prefix):
        raise MeetArtifactError(f"Invalid {label} resource name.")
    tail = value[len(prefix):]
    if not tail or "/" in tail or any(c in tail for c in "?#"):
        raise MeetArtifactError(f"Invalid {label} resource name.")
    return value


class GoogleMeetTranscriptArtifactImporter:
    """Fetch only completed transcript artifacts for one verified conference."""

    def __init__(
        self,
        token_provider: Callable[[], str],
        *,
        opener=urllib.request.urlopen,
        timeout: int = 20,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        if not callable(token_provider):
            raise ValueError("A Google access-token provider is required.")
        self.token_provider = token_provider
        self.opener = opener
        self.timeout = timeout
        self.clock = clock

    def _get(self, path: str, params: dict[str, str] | None = None) -> dict:
        token = self.token_provider()
        if not isinstance(token, str) or not token.strip():
            raise MeetArtifactError("Google access token is unavailable.")
        url = API_ROOT + path.lstrip("/")
        if params:
            url += "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(
            url, headers={"Authorization": "Bearer " + token, "Accept": "application/json"}
        )
        try:
            with self.opener(request, timeout=self.timeout) as response:
                raw = response.read(MAX_PAGE_BYTES + 1)
            if len(raw) > MAX_PAGE_BYTES:
                raise MeetArtifactError("Google Meet response exceeded the size limit.")
            value = json.loads(raw)
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                raise MeetArtifactError("Google authorization expired or was revoked; reconnect the approved account.") from None
            if exc.code == 403:
                raise MeetArtifactError("Google denied access to this meeting artifact.") from None
            if exc.code == 404:
                raise MeetArtifactError("The requested Meet artifact is not available.") from None
            if exc.code == 429:
                raise MeetArtifactError("Google Meet API rate limit reached; retry later.") from None
            raise MeetArtifactError(f"Google Meet API request failed (HTTP {exc.code}).") from None
        except MeetArtifactError:
            raise
        except Exception as exc:
            raise MeetArtifactError(f"Google Meet API unavailable ({type(exc).__name__}).") from None
        if not isinstance(value, dict):
            raise MeetArtifactError("Google Meet returned an invalid response.")
        return value

    def discover_conference_record(
        self, *, expected_space: str, expected_start: str, expected_end: str,
    ) -> str:
        """Resolve exactly one completed record matching the delegated Calendar occurrence."""
        space = _resource(expected_space, "spaces/", "space")
        delegated_start = _parse_time(expected_start, "delegated event start")
        delegated_end = _parse_time(expected_end, "delegated event end")
        escaped = space.replace("\\\\", "\\\\\\\\").replace('"', '\\"')
        page_token = None
        matches: list[str] = []
        seen_tokens: set[str] = set()
        for _ in range(MAX_PAGES):
            params = {"pageSize": "100", "filter": f'space.name = "{escaped}"'}
            if page_token:
                params["pageToken"] = page_token
            page = self._get("conferenceRecords", params)
            records = page.get("conferenceRecords", [])
            if not isinstance(records, list):
                raise MeetArtifactError("Google returned an invalid conference-record list.")
            for item in records:
                if not isinstance(item, dict) or item.get("space") != space:
                    continue
                name = item.get("name")
                if not isinstance(name, str):
                    continue
                try:
                    start = _parse_time(item.get("startTime"), "conference start time")
                    end = _parse_time(item.get("endTime"), "conference end time")
                except MeetArtifactError:
                    continue
                if (end > start and start >= delegated_start - timedelta(minutes=15)
                        and start <= delegated_end and end <= delegated_end + timedelta(hours=4)):
                    matches.append(_resource(name, "conferenceRecords/", "conference"))
            next_token = page.get("nextPageToken")
            if not next_token:
                break
            if not isinstance(next_token, str) or not next_token or next_token in seen_tokens:
                raise MeetArtifactError("Google returned an invalid or repeated conference page token.")
            seen_tokens.add(next_token)
            page_token = next_token
        else:
            raise MeetArtifactError("Conference-record pagination exceeded the safety limit.")
        unique = tuple(dict.fromkeys(matches))
        if not unique:
            raise MeetArtifactError("No completed conference record matches the delegated Calendar occurrence.")
        if len(unique) != 1:
            raise MeetArtifactError("Multiple conference records match this event; import is blocked as ambiguous.")
        return unique[0]

    def import_conference(
        self,
        conference_record: str,
        *,
        expected_space: str,
        expected_start: str,
        expected_end: str,
    ) -> TranscriptArtifact:
        record = _resource(conference_record, "conferenceRecords/", "conference")
        space = _resource(expected_space, "spaces/", "space")
        delegated_start = _parse_time(expected_start, "delegated event start")
        delegated_end = _parse_time(expected_end, "delegated event end")
        if delegated_end <= delegated_start:
            raise MeetArtifactError("Delegated event end must be after its start.")

        details = self._get(record)
        actual_space = _resource(details.get("space"), "spaces/", "conference space")
        if actual_space != space:
            raise MeetArtifactError("Conference record does not belong to the delegated meeting space.")
        conference_start = _parse_time(details.get("startTime"), "conference start time")
        conference_end = _parse_time(details.get("endTime"), "conference end time")
        if conference_end <= conference_start:
            raise MeetArtifactError("Conference record is not a completed meeting.")
        if conference_start < delegated_start - timedelta(minutes=15) or conference_start > delegated_end:
            raise MeetArtifactError("Conference record does not match the delegated Calendar occurrence.")
        if conference_end > delegated_end + timedelta(hours=4):
            raise MeetArtifactError("Conference duration exceeds the delegated event safety window.")

        now = self.clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise MeetArtifactError("Importer clock must be timezone-aware.")
        now = now.astimezone(timezone.utc)
        if now - conference_end > TRANSCRIPT_RETENTION or conference_end > now + timedelta(minutes=5):
            raise MeetArtifactError("Transcript entries are outside the supported 30-day post-meeting window.")

        transcripts: list[dict] = []
        token = None
        for _ in range(MAX_PAGES):
            params = {"pageSize": "100"}
            if token:
                params["pageToken"] = token
            page = self._get(record + "/transcripts", params)
            items = page.get("transcripts", [])
            if not isinstance(items, list):
                raise MeetArtifactError("Google returned an invalid transcript list.")
            transcripts.extend(item for item in items if isinstance(item, dict))
            next_token = page.get("nextPageToken")
            if not next_token:
                break
            if not isinstance(next_token, str) or next_token == token:
                raise MeetArtifactError("Google returned an invalid or repeated transcript page token.")
            token = next_token
        else:
            raise MeetArtifactError("Transcript pagination exceeded the safety limit.")

        completed = [item for item in transcripts if item.get("state") == "FILE_GENERATED"
                     and isinstance(item.get("name"), str)]
        if not completed:
            raise MeetArtifactError("Transcript not available: Google has not generated a transcript for this meeting.")
        if len(completed) != 1:
            raise MeetArtifactError("Multiple transcript artifacts found; explicit artifact selection is required.")

        transcript_name = _resource(completed[0]["name"], record + "/transcripts/", "transcript")
        entries: list[TranscriptEntry] = []
        seen: set[str] = set()
        token = None
        for _ in range(MAX_PAGES):
            params = {"pageSize": "100"}
            if token:
                params["pageToken"] = token
            page = self._get(transcript_name + "/entries", params)
            items = page.get("transcriptEntries", [])
            if not isinstance(items, list):
                raise MeetArtifactError("Google returned an invalid transcript-entry list.")
            for item in items:
                if not isinstance(item, dict):
                    raise MeetArtifactError("Google returned a malformed transcript entry.")
                name = item.get("name")
                if not isinstance(name, str) or not name.startswith(transcript_name + "/entries/"):
                    raise MeetArtifactError("Transcript entry has an invalid resource name.")
                if name in seen:
                    continue
                seen.add(name)
                text = item.get("text")
                if not isinstance(text, str) or not text.strip() or len(text) > 20_000:
                    raise MeetArtifactError("Transcript entry text is empty or exceeds the size limit.")
                start = _parse_time(item.get("startTime"), "transcript entry start time")
                end = _parse_time(item.get("endTime"), "transcript entry end time")
                if end < start or start < conference_start - timedelta(minutes=1) or end > conference_end + timedelta(minutes=1):
                    raise MeetArtifactError("Transcript entry timestamp is outside the conference bounds.")
                participant = item.get("participant")
                if participant is not None and (
                    not isinstance(participant, str)
                    or not participant.startswith(record + "/participants/")
                ):
                    raise MeetArtifactError("Transcript entry participant is not bound to this conference.")
                language = item.get("languageCode")
                entries.append(TranscriptEntry(
                    name, text, start.isoformat(), end.isoformat(), participant,
                    language if isinstance(language, str) else None,
                ))
                if len(entries) > MAX_ENTRIES:
                    raise MeetArtifactError("Transcript exceeds the maximum entry count.")
            next_token = page.get("nextPageToken")
            if not next_token:
                break
            if not isinstance(next_token, str) or next_token == token:
                raise MeetArtifactError("Google returned an invalid or repeated entry page token.")
            token = next_token
        else:
            raise MeetArtifactError("Transcript-entry pagination exceeded the safety limit.")

        entries.sort(key=lambda item: (item.start_time, item.resource_name))
        if not entries:
            raise MeetArtifactError("Transcript artifact exists but contains no entries.")
        return TranscriptArtifact(
            record, space, conference_start.isoformat(), conference_end.isoformat(),
            transcript_name, tuple(entries), now.isoformat(),
        )
