"""Fetch one exact Google Calendar event from the live read-only API."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

from .google_calendar import API_ROOT, MAX_RESPONSE_BYTES, _parse_event


def fetch_google_calendar_event(
    token_provider: Callable[[], str],
    *,
    calendar_id: str,
    event_id: str,
    opener=urllib.request.urlopen,
    timeout: int = 20,
) -> dict:
    """Fetch the authoritative current event; never rely on a possibly stale local sync row."""
    if not callable(token_provider):
        raise ValueError("A Google access-token provider is required.")
    if not isinstance(calendar_id, str) or not calendar_id or len(calendar_id) > 512:
        raise ValueError("A valid Calendar ID is required.")
    if not isinstance(event_id, str) or not event_id or len(event_id) > 512:
        raise ValueError("A valid Calendar event ID is required.")
    if not isinstance(timeout, int) or not 1 <= timeout <= 60:
        raise ValueError("timeout must be between 1 and 60 seconds.")
    token = token_provider()
    if not isinstance(token, str) or not token.strip() or len(token) > 16384:
        raise RuntimeError("Google access token is unavailable.")
    fields = "id,status,start,end,conferenceData(entryPoints(entryPointType,uri)),hangoutLink,updated"
    url = (
        API_ROOT + "/calendars/" + urllib.parse.quote(calendar_id, safe="")
        + "/events/" + urllib.parse.quote(event_id, safe="")
        + "?" + urllib.parse.urlencode({"fields": fields})
    )
    request = urllib.request.Request(
        url,
        headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
        method="GET",
    )
    try:
        with opener(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise RuntimeError("Google Calendar response exceeded the size limit.")
        payload = json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 401:
            raise RuntimeError("Google authorization expired or was revoked.") from None
        if exc.code == 403:
            raise RuntimeError("Google denied access to the delegated Calendar event.") from None
        if exc.code == 404:
            raise RuntimeError("The delegated Calendar event no longer exists.") from None
        if exc.code == 429:
            raise RuntimeError("Google Calendar API rate limit reached; retry later.") from None
        raise RuntimeError("Google Calendar event lookup failed (HTTP %d)." % exc.code) from None
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError("Google Calendar event lookup unavailable (%s)." % type(exc).__name__) from None
    if not isinstance(payload, dict):
        raise RuntimeError("Google Calendar returned an invalid event.")
    if payload.get("status") not in {"confirmed", "cancelled"}:
        raise RuntimeError("Google Calendar omitted or returned an unsupported event status.")
    event = _parse_event(payload)
    if not event or event["event_id"] != event_id:
        raise RuntimeError("Google Calendar returned a different or invalid event.")
    return event
