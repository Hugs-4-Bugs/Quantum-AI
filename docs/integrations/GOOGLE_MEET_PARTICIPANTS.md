# Google Meet participant API integration

## Scope
This adapter performs read-only participant polling for a known Google Meet
conference record. The caller must supply a valid Google OAuth access token
with the Google Meet read-only scope required by the API. Token acquisition,
refresh, revocation and storage are deliberately outside this module.

## Usage
```python
from quantum_ai.founder_presence import FounderPresenceMonitor
from quantum_ai.google_meet_participants import GoogleMeetParticipantsClient

monitor = FounderPresenceMonitor("users/GOOGLE_USER_RESOURCE_ID")
client = GoogleMeetParticipantsClient(token_provider=my_google_token_provider,
                                      monitor=monitor)
snapshot = client.poll_once("conferenceRecords/CONFERENCE_RECORD_ID")
print(snapshot.observation.state, snapshot.participant_count)\nfor participant in snapshot.participants:\n    print(participant.display_label, participant.identity_kind, participant.identity_verified)
```

Call `poll_once` only from an explicitly delegated, consented meeting session.
The caller controls polling cadence; this adapter creates no background task.
The token provider must refresh expired tokens and return only the access token.
Never log or persist the token in application logs.

## Safety and limitations
- HTTPS requests are pinned to `meet.googleapis.com`; bearer tokens are never
  sent to caller-controlled hosts.
- Pagination is bounded to 20 pages and 250 participants; malformed/repeated
  page tokens fail closed.
- HTTP 401/403/404/429 are surfaced as safe errors. The caller must stop presence
  decisions on any API failure; it must not interpret an error as founder absence.
- Presence matches only the exact signed-in Google user resource ID. The bounded
  participant roster exposes the Meet participant resource name, platform display
  label, identity kind and exact signed-in Google user resource ID when available.
  A display label by itself, anonymous user, phone identity or transcript label is
  not identity proof. The adapter never maps a diarization cluster to a person.
- This does not discover conference records, perform Google OAuth, operate the
  Meet waiting room, admit participants, or control browser UI.
- A successful API response proves only a point-in-time participant snapshot. Roster
  labels are display metadata; only a valid signed-in `users/{id}` resource is marked
  identity_verified, and that still does not prove which diarization cluster spoke.
  It does not prove physical presence, attention, speaking availability or
  founder consent to a particular action.
- No live Google account/API call has been performed by CI. Local integration
  testing with a founder-controlled test meeting remains required.


## Capture-session integration
- During an explicitly delegated, consented CAPTURE_ONLY session, `MeetingRosterReader` resolves the active conference and polls the read-only participant endpoint.
- The CLI displays sanitized platform labels and identity kind; it refreshes approximately every 15 seconds. API errors disable roster enrichment but do not stop transcript capture.
- The private founder report contains a separate platform-roster section. This is not diarization attribution: `identity_verified` describes a signed-in Google user resource in the platform roster, not proof that the person produced a particular transcript segment.
- The capture runtime never maps roster entries to speaker IDs. Such mapping still requires authenticated resource correlation or explicit founder live confirmation.



## Dashboard live roster panel
- During a consented capture, the CLI publishes a short-lived, owner-private state snapshot for the local dashboard. It includes display label, participant kind and whether a signed-in Google user resource is present; it does not persist participant resource IDs or tokens.
- The dashboard polls the loopback-only `/api/participant-roster` endpoint every five seconds and escapes all labels before rendering.
- The snapshot is cleared on capture stop and expires after 45 seconds without refresh. The panel explicitly says this is platform display metadata, not proof of who spoke.
