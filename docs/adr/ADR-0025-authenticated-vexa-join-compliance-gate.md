# ADR-0025: Authenticated Vexa browser profile and transparent join compliance gate

- Status: ACCEPTED; implementation in progress on feat/authenticated-vexa-compose-runtime; authenticated join remains BLOCKED
- Date: 2026-12-13
- Builds on: ADR-0023 and ADR-0024
- Dependency: self-hosted Vexa v0.12.28, current local storage sidecar and the exact Google account selected by the founder.

## Context

The founder requires Quantum-AI to join Google Meet using `mailtoprabhat72@gmail.com`, not as a guest. Reviewing the exact Vexa v0.12.28 source confirms an authenticated browser path, but the feature is not achieved by setting one boolean alone.

In this tag:
- The invocation contract has `authenticated`, `userdataS3Path`, `s3Endpoint`, `s3Bucket`, `s3AccessKey`, and `s3SecretKey`.
- The bot's `join-driver.ts` forwards `authenticated` into the Google Meet join adapter.
- `capture-bridge.ts` makes an ephemeral browser profile and restores the auth-essential browser profile from the configured S3 userdata path when authenticated, then writes rotated profile data back on teardown.
- The remote-browser package contains local profile save/load helpers, but the v0.12.28 capture bridge uses the S3 restore/write-back path.
- The browser implementation includes a stealth plugin and browser fingerprint spoofing; the Google join path includes humanized OS-level input and fake-media/autoplay flags. This conflicts with the project's transparent, non-evasive representative requirement.

The founder has already reported a failed local storage bootstrap because the existing VersityGW sidecar and the Makefile's storage image/credentials were inconsistent. Existing local data must be preserved.

## Vexa Lite compatibility finding (verified against upstream v0.12.28)

The upstream `docs/docs/authenticated-bots.mdx` explicitly states that authenticated
mode is **not available on the Lite deployment surface** in v0.12.28. The Lite
Makefile's `storage-up` provisions the recording bucket using the storage root
credentials; it does not run the Compose `storage-init` path that creates and
proves a dedicated userdata account/prefix policy. Therefore, the presence of a
VersityGW sidecar or a healthy S3-compatible endpoint does not make this Lite
deployment capable of authenticated browser-session provisioning.

The supported upstream flow is the Compose surface: provision a browser session
with `make login`, use a dedicated `BOT_USERDATA_S3_PATH`, and configure
`BOT_AUTHENTICATED=true` plus a separate prefix-scoped `BOT_S3_*` credential
pair on meeting-api. Do not reuse recording/admin credentials for browser userdata.
This does not waive the separate identity-correlation or non-evasive-browser
requirements below. A custom Lite port would be a new fork/integration and must
not be represented as upstream-supported or enabled without its own tests and
Mac acceptance.

## Decisions

1. The only allowed joining identity is the verified founder-selected Google account `mailtoprabhat72@gmail.com`. No guest mode, alternate Google account, cookie import from Chrome, or silent account switch.
2. Use the Vexa authenticated path only after a separate Vexa browser session has been explicitly provisioned by the founder through Vexa's supported login flow. The profile must be protected and stored in the local self-hosted storage service; hosted Vexa or paid storage is prohibited.
3. Do not set `authenticated=true` in the Quantum-AI join request until every required profile storage value is present, profile restore has been verified, and a fresh consented internal test proves that the same intended Google identity is signed in.
4. The OAuth identity and the browser's identity are separate credentials. OAuth UserInfo success does not prove the browser profile belongs to the same Google account. A visible account name alone is not a stable identity proof. The account binding remains unverified until a supported platform identity signal is correlated to the OAuth identity or a documented, founder-attested provisioning procedure is independently validated.
5. Remove/disable stealth plugins, WebGL/device-memory/chrome.runtime fingerprint spoofing, and any anti-detection or CAPTCHA-evasion behavior before this Vexa runtime is used as a company representative. Do not falsify browser/device identity to evade a platform's security systems. If removing these features prevents joining, report that as a platform limitation; do not put evasion back.
6. No fake media, hidden camera or microphone activation. Capture and transcription start only after the AI identity and capture disclosure are clearly provided, the required participant consent is present, and platform permission is established.
7. Current supported mode remains CAPTURE_ONLY. No participant-facing speech, AI chat, answer, negotiation, or commitment. ChatGPT Go participant-triggered inference remains blocked unless provider terms and authorization are resolved separately.
8. Normal Google Meet access rules apply. The selected account must be a valid invitee, organizer, or explicitly authorized meeting-space member. Never create invitations automatically, bypass a lobby, or exploit anonymous access.
9. Any person waiting in the lobby requires a decision from the actual meeting host. The host must be identified through a supported authenticated platform signal, not a display name. An invitee list or a vouch from another attendee does not grant Quantum-AI the right to click Admit.
10. On any missing profile, storage error, account uncertainty, sign-out, lobby denial, missing consent, or runtime health failure, do not join or capture; surface the exact blocker in the dashboard and keep the delegation queued/blocked.

## Consequences

- The existing Vexa storage sidecar must be repaired without deleting or migrating existing volumes blindly. The current local storage mismatch blocks profile provisioning.
- The Vexa local storage profile is authentication material. Keep it out of source control, logs, issue reports, email and ordinary meeting reports. Protect it with host/container volume permissions and a separate scoped service identity.
- No authenticated joining should be advertised as implemented until the exact runtime has passed profile provisioning, restore, account verification, leave/write-back and failure-recovery acceptance.
- If the selected personal Google account displays Prabhat's personal name in the attendee list, Quantum-AI must not imply that the AI is Prabhat. The founder must make the AI identity clear to the host/participants before the meeting. The application will not alter the Google account's profile name.
- The current Vexa browser implementation is not approved for client meetings while its stealth/fingerprint-spoofing behavior is present.

## Acceptance criteria

- A new Vexa browser session is provisioned only through the supported explicit human sign-in flow.
- Credentials/profile storage is local and zero-incremental-cost; no cloud or paid storage.
- The correct signed-in account is proven to match `mailtoprabhat72@gmail.com` using a stable supported identity signal, not a display-name guess.
- Vexa join invocation sets authenticated mode and fails closed if profile restore fails.
- No guest fallback is possible.
- All browser anti-detection/fingerprint spoofing behavior is removed and regression tested.
- Host admission remains human-controlled and exact host identity is verified.
- AI disclosure, consent, capture start/stop and private reporting pass a live internal meeting.


## 2026-12-13 implementation amendment — Compose + transparent browser

The implementation plan is now tracked by:
- Issue #58: supported Compose authenticated-session storage and provisioning.
- Issue #59: remove stealth, fingerprint spoofing, fake-media and humanized input.
- Issue #60: same-browser Google OIDC identity binding and profile-generation proof.
- Issue #61: Quantum-AI authenticated-only runtime integration.
- Blueprint: docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md.

The upstream v0.12.28 authenticated-bots guide confirms that authenticated provisioning is supported on Compose and not on Lite. The supported Compose storage-init flow creates a dedicated BOT_S3 account scoped to BOT_USERDATA_S3_PATH and proves allowed access inside the prefix plus denial outside it. This replaces the previous assumption that repairing the Lite storage sidecar alone could enable authenticated mode.

The new feature branch adds a version-pinned transparent-browser patch and CI workflow. The patch removes stealth/fingerprint mutation, automation masking, fake-media and autoplay/permission bypass flags, and OS-level humanized input. It deliberately uses ordinary Playwright interactions; if Google rejects those interactions, the join must fail rather than evade platform controls.

Identity proof is still a hard blocker. The OAuth identity must be authorized in the exact Vexa provisioning browser context and revalidated before every join. A separate OAuth login, visible display name, or Vexa /auth/me response is insufficient. The current join adapter remains fail-closed until issue #60 and issue #61 are complete and tested.

### Implementation boundary clarification — 2026-12-13

PR #62 now implements the same-context Google OIDC flow and host-side signed-receipt preflight. The signed profile_generation UUID is pinned in Compose .env, propagated to the bot, and compared during host preflight and restored-profile validation. Receipts older than 90 days or implausibly future-dated are rejected. The OIDC callback returns the Playwright page to Google Account in the same context before visible-account validation. Quantum-AI verifies the receipt HMAC with macOS Keychain and revalidates the current Google OAuth subject before POST /bots. The bot container itself does not hold the host Keychain key; it checks restored receipt identity fields and the visible Google account. Do not claim that the container independently verifies the HMAC.

The current automated suite still needs explicit tampered-signature, expired/revoked OAuth, OAuth state/PKCE failure and stale/replaced-profile coverage. CI success proves the patch/build and deterministic checks only. No Mac Compose profile, live Google Meet admission, transcript, leave or report acceptance has been demonstrated. Authenticated joining remains BLOCKED for production/client use until those gates pass.


The existing Vexa Lite deployment, containers and volumes must remain untouched while the Compose deployment is prepared and reviewed. No automatic migration, start, stop, rebuild or data deletion is authorized by this code branch.
