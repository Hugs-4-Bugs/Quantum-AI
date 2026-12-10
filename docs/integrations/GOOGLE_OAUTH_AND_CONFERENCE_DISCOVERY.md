# Google Meet OAuth and conference discovery

## Configure a Google OAuth Desktop client
1. In Google Cloud Console, create/select a project and enable Google Meet REST API.
2. Configure OAuth consent screen and add the founder account as a test user if the app is in testing.
3. Create an OAuth Client ID of type **Desktop app**.
4. Set `QUANTUM_GOOGLE_CLIENT_ID` and `QUANTUM_GOOGLE_CLIENT_SECRET` in the local shell, then run `quantum-ai google auth-login`; the CLI reads these values and prompts only when missing. Approve read-only Meet access.
5. Google credentials are stored in the macOS Keychain via keyring. No token is written to the repository.

The requested scope is `https://www.googleapis.com/auth/meetings.space.readonly`. Google may require OAuth app verification or test-user configuration depending on account and deployment. This code does not bypass Google's consent or verification requirements.

## Resolve an active conference
Set the OAuth client values in the current shell (do not commit them):
```bash
export QUANTUM_GOOGLE_CLIENT_ID='...apps.googleusercontent.com'
read -s QUANTUM_GOOGLE_CLIENT_SECRET
export QUANTUM_GOOGLE_CLIENT_SECRET
quantum-ai google resolve --meeting-url 'https://meet.google.com/abc-defg-hij'
unset QUANTUM_GOOGLE_CLIENT_SECRET
```

The resolver calls `spaces.get` using the meeting-code alias, then uses the active conference resource or an exact `conferenceRecords.list` filter fallback. The API only returns conference records visible to the authenticated organizer for list operations; non-organizer accounts may not resolve the active record. It fails closed if there is not exactly one active record.

## Limitations
- This is read-only Google Meet API access. It does not admit lobby guests, control browser UI, or join the meeting.
- Google Meet REST API participant/conference records are not a real-time audio transport.
- Google OAuth client creation, consent-screen configuration and live API verification must be completed by the account owner. CI uses mocked HTTP responses.
- Local logout removes the Keychain credential only; revoke the OAuth grant separately in the Google Account security settings if required.
