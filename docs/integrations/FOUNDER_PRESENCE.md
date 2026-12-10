# Founder presence monitor

Status: identity-matching and debounce logic implemented; Google OAuth and live API polling are not integrated.

Google Meet's participants resource represents a signed-in participant with a stable Google user resource ID (users/{id}); anonymous and phone participants expose display names but no equivalent signed-in identity. The monitor therefore requires the founder's configured Google user resource ID and matches only signed-in active participants whose latestEndTime is null.

- Requires two consecutive valid snapshots by default before declaring present or absent.
- Ignores display names, transcript speaker labels, voiceprints and anonymous users.
- Malformed snapshots reset debounce and return UNKNOWN.
- Caller must obtain every page from the authenticated Google Meet participants.list API and then explicitly pass the complete response.
- This is not live founder detection until Google OAuth scopes, conferenceRecord discovery, paginated API calls and real account tests are implemented.
