# ADR-0027 — Dashboard-driven integration setup with OS credential storage

- Status: ACCEPTED FOR IMPLEMENTATION
- Date: 2026-12-18
- Related requirements: FR-41–FR-53, FR-58–FR-62
- Related issue: #108

## Context

The local operations dashboard can refresh previously configured Hostinger and Google integrations, but setup still requires terminal commands and environment variables. This makes the dashboard incomplete as the founder's primary control surface.

The founder requested credential entry and live connection from the dashboard. The request also proposed writing passwords and client secrets to a `.env` file. That storage mechanism is rejected for secrets: a plaintext project-local environment file can be copied, backed up, committed accidentally or read by unrelated local processes. The accepted platform is macOS Keychain, already used by Google OAuth and Hostinger mailbox credentials.

## Decision

1. Add a loopback-only Integrations dashboard section for Hostinger IMAP and Google Calendar OAuth.
2. Hostinger mailbox address, IMAP username and password are submitted over same-origin loopback HTTP. Password is stored in macOS Keychain; selected mailbox/username metadata is stored in the same protected credential vault. The UI immediately clears the password field and receives no secret echo.
3. Hostinger connection performs actual read-only IMAPS synchronization after save. It reports connected, backfill pending or failed; it never sends, replies, forwards, moves, flags or deletes messages.
4. Google Desktop OAuth Client ID/secret are accepted by the loopback UI and used to start the existing PKCE/state-protected browser consent flow. Tokens and client credentials are stored in macOS Keychain only after the approved identity and read-only scopes are verified. Dashboard reports only non-secret account/status metadata.
5. Google Calendar sync remains read-only. OAuth failure, wrong account or missing scopes fail closed.
6. Disconnect removes the app's local Keychain credential only and must explicitly state that it does not revoke remote Google consent.
7. Non-secret operational preferences may remain environment variables. Secrets are not written to `.env`, source, browser storage, query strings, logs, reports, issues or API responses.
8. The server remains bound to loopback, validates Host and same-origin Origin on all POST routes, bounds request size, and returns `Cache-Control: no-store`.
9. Gmail message-content synchronization remains disabled in this phase; Google OAuth is used for Calendar/Meet identity. No additional Google scopes are requested here.

## Consequences

- The founder can configure and test the two accepted integrations without a shell credential prompt.
- macOS Keychain availability and permissions are required for credential storage.
- Browser OAuth still requires a human to complete Google's consent screen.
- A successful credential save is not a verified connection: Hostinger requires an actual IMAP sync and Google requires verified OAuth plus successful Calendar sync.
- Live Mac acceptance remains separate from unit tests and GitHub Actions.
