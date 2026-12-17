# Authenticated Vexa Runtime Blueprint

Status: HISTORICAL IMPLEMENTATION; automated Google browser provisioning BLOCKED by actual Google security rejection on founder Mac (2026-12-17).
CI state: Earlier Foundation and authenticated Compose/transparent-browser workflows passed on PR #62. These runs do not prove Google accepts the automated browser.
Release state: BLOCKED. Do not run the profile provisioner or attempt browser-security workarounds. See ADR-0026; prioritize Meet REST post-meeting artifacts.
Scope: one local Mac, one Google Meet bot identity, CAPTURE_ONLY, zero incremental spend.

## 1. Non-negotiable product boundaries

- The only allowed Google identity is the founder-selected mailtoprabhat72@gmail.com.
- A Vexa API key authenticates Quantum-AI to Vexa; it does not authenticate the browser to Google.
- No anonymous/guest fallback, alternate account, imported Chrome cookies, silent account switch, lobby bypass or automatic admission.
- Use only the upstream-supported Vexa Compose deployment surface for authenticated bots. Vexa Lite v0.12.28 does not package the userdata store or provisioning flow.
- No stealth plugin, fingerprint spoofing, automation masking, fake camera/microphone, permission bypass, autoplay bypass or OS-level humanized input intended to defeat platform checks.
- If ordinary browser automation is blocked by Google, stop and report the platform limitation. Do not restore evasion code.
- Host admission remains manual. Participant disclosure and explicit consent precede capture.
- Runtime remains CAPTURE_ONLY. No participant-triggered ChatGPT inference, participant-facing speech, autonomous commitments, mail sending or calendar mutation.
- No VPS, hosted transcription, paid storage, paid API, extra model or local model. Preserve existing databases, Docker volumes and local data.

## 2. Upstream compatibility decision

Pinned source: Vexa v0.12.28.

The upstream authenticated-bots guide historically documented this Compose flow, but the Google browser sign-in stage was rejected on the founder's Mac. This sequence is NOT currently executable/approved; it is retained as historical architecture context:
1. Provision a session through a human-operated make login flow.
2. Store the auth-essential browser profile below a dedicated BOT_USERDATA_S3_PATH.
3. Configure BOT_AUTHENTICATED=true on meeting-api.
4. Configure BOT_S3_ENDPOINT, BOT_S3_BUCKET, BOT_S3_ACCESS_KEY and BOT_S3_SECRET_KEY.
5. The Compose storage-init service creates a dedicated storage account and a bucket policy scoped to the userdata prefix.
6. storage-init proves the account can read/write its own prefix and is denied access to recordings and other prefixes.
7. Vexa restores the profile before browser launch and writes rotated state back on clean teardown.

Important endpoint distinction: the deployment .env must keep BOT_S3_ENDPOINT=http://storage:9000 so meeting-api and spawned bots resolve the Compose service. The host-run make login provisioner needs the loopback-published storage endpoint instead (default http://127.0.0.1:18900, controlled by STORAGE_HOST_PORT). Override BOT_S3_ENDPOINT only in the make login process; never persist the host-loopback endpoint into Compose .env or the bot containers will point at their own localhost.

The upstream guide explicitly says this flow is not available on Lite. The existing Lite stack must not be treated as authenticated-capable, and it must not be deleted or silently migrated.

## 3. Target deployment topology

Quantum-AI (local Mac, Python)
  -> loopback Vexa API key; exact delegated meeting only
  -> Vexa Compose gateway / meeting-api
     -> storage-init (one-shot, fail-closed)
        -> VersityGW storage
           - recordings/root account
           - separate scoped userdata account
           - userdata/<identity>/ only
     -> runtime -> one bot container
        -> restore authenticated browser profile
        -> standard Playwright interaction only
        -> capture/transcript transport
        -> write rotated profile back on clean stop

Local self-hosted STT (existing Whisper container) receives Vexa bot audio only.
The existing local Whisper container can be attached to the Compose bot network through a reversible, explicit-approval script. The read-only quantum-ai vexa compose-stt-preflight command verifies that Whisper is attached to the explicitly configured extra network and that Compose selects the patched runtime image. It does not probe from the runtime container or claim that a spawned bot can reach Whisper. Network attach/detach commands are not executed by CI or preflight.

No external storage, hosted STT or hosted Vexa endpoint is allowed.

## 4. Credentials and profile boundaries

| Material | Storage | Rule |
|---|---|---|
| Vexa API key | macOS Keychain | Local gateway only |
| Google OAuth client secret | macOS Keychain / protected process environment | Never print or commit |
| Google OAuth refresh token for identity proof | macOS Keychain | Minimum scopes; identity verification only |
| Vexa userdata S3 access/secret | Vexa Compose .env with owner-only permissions | Dedicated prefix-scoped user; distinct from root/admin keys |
| Browser profile/cookies | Vexa local storage volume under userdata prefix | Treat as live credential material |
| Identity receipt | Local protected state + profile-generation binding | No bearer/refresh token in receipt |
| Audit | Local metadata-only hash chain | No cookies, tokens, transcript or participant PII |

Do not include .env, profile directories, browser cookies, Vexa logs containing credentials, tokens, meeting links or participant information in GitHub issues, PRs, Discussions, Actions artifacts or ordinary reports.

## 5. Browser transparency patch

The pinned Vexa source includes stealth plugin registration, fingerprint mutation, automation-masking flags, fake-media flags and an OS-level humanized interaction layer described upstream as defeating Meet input-authenticity detection.

Quantum-AI's patch must:
- Use the unmodified Playwright browser identity.
- Remove stealth plugin and fingerprint mutation.
- Preserve automation disclosure/automation signals; do not suppress them.
- Remove fake media and permission bypass flags.
- Remove OS-level humanized/XTEST input and use ordinary Playwright interactions only.
- Fail with an explicit join error when ordinary interaction is rejected.
- Keep browser profile persistence for authentication, but never import an unrelated Chrome profile.
- Keep Vexa's signed-out guard; signed-out detection is a hard failure, never a guest fallback.

A passing source build proves only that the patch compiles. It does not prove that Google Meet allows the bot to join.

## 6. Google identity binding — required design

A separate Google OAuth login in another browser is not sufficient. A visible display name is not sufficient. Vexa /auth/me is not sufficient.

Required binding flow:
1. Launch Vexa's dedicated provisioning browser/profile.
2. Human signs into Google in that exact profile.
3. In the same browser context, complete a least-privilege Google OIDC authorization using state + PKCE and the approved Desktop OAuth client.
4. Validate the returned ID token/userinfo and require email_verified=true, exact expected email and stable sub.
5. Store the minimum identity refresh credential in macOS Keychain; do not store tokens in source, .env, profile manifest, log or GitHub.
6. Bind the stable subject and verified email to a profile generation/fingerprint receipt. The receipt must be invalidated when the profile is replaced or re-provisioned.
7. Before each join, refresh/revalidate identity and profile binding. Missing, expired, revoked, stale, changed or mismatched proof blocks the join.
8. After a consented internal join, independently verify the actual participant identity using a supported Google platform identity signal. If no supported stable signal can correlate the joined participant to the OAuth subject, keep authenticated joining disabled.

The following same-context OIDC provisioning bridge is historical code, not an approved runnable workflow after Google's browser rejection: the Vexa provisioning browser completes PKCE authorization, verifies email_verified + exact email + stable sub, writes a Keychain-HMAC-signed receipt into the same browser profile, and syncs that receipt under the dedicated userdata prefix. At runtime the worker first navigates to the requested Google Meet URL, then opens Google Account in that same persistent context and validates the restored receipt, stable subject, profile generation and visible account email. Only after that check succeeds does it return to the Meet URL and continue the join flow. The ephemeral profile path is passed explicitly from browser launch to the join driver; there is no blank-page identity probe. Quantum-AI independently downloads the S3 receipt and verifies its signature and current Keychain OAuth identity before any bot request. The provisioner applies the identity and transparent-browser patches before make login, builds the patched worker image, and writes that local image tag to BROWSER_IMAGE. CI must build and inspect the actual spawned worker image, not merely the TypeScript packages. This remains code-level implementation only; post-merge CI passed, but live Mac/browser acceptance must pass before it is enabled.

### Implementation boundary and current verification

The same-context OIDC callback returns the provisioning Playwright page to https://myaccount.google.com/ before the login validator checks the visible account. This is required because the OAuth callback itself is served by the local loopback listener and its page body does not contain the Google account identity. A dedicated smoke test covers this return-to-account step and rejects a mismatched visible email.

The signed receipt is verified by Quantum-AI on the host using the macOS Keychain HMAC key before any POST /bots request. The profile_generation UUID is also pinned in the protected Compose .env and passed to each spawned bot; the host and restored-profile validator require an exact generation match. Receipts older than 90 days or future-dated beyond the clock-skew allowance are rejected and require explicit re-provisioning. The Vexa bot container does not receive that Keychain key; its startup check validates the restored receipt's identity fields and the visible Google account. Do not describe this as an in-container HMAC verification.

Automated coverage includes tampered signed receipt payloads (the HMAC fails when a signed profile-generation field changes), stale receipt timestamps even when correctly re-signed, revoked refresh-token revalidation, expired-refresh-token rejection, callback state mismatch/access-denied/missing-code/wrong-path rejection, PKCE S256 challenge/verifier binding plus token-endpoint rejection without credential persistence, unverified or mismatched userinfo, missing receipt, wrong subject, wrong visible account and stale/replaced profile generation. These are deterministic failure-path tests, not live Google OAuth acceptance. The live Mac provisioning, storage-init prefix proof, profile restore/write-back, Whisper network attachment and real Meet admission remain separate founder acceptance gates.

CI evidence is commit-specific. The workflow must pass on the exact review-fix commit, including the Docker build of the actual patched worker image and its compiled post-navigation identity gate. Earlier green runs do not validate later commits. Live Mac provisioning and Meet admission remain unverified until performed on the founder Mac.



## 7. Runtime preflight and join gates

All gates must pass before Quantum-AI sends POST /bots:
- Vexa Compose deployment is the pinned supported revision.
- BOT_AUTHENTICATED=true.
- Scoped userdata S3 credentials are present and distinct from storage root/admin credentials.
- storage-init completed successfully and its prefix isolation proof passed.
- Provisioned profile exists and can be restored.
- Same-context Google identity receipt is valid and matches the pinned subject/email.
- Browser transparency patch is applied and its static audit passes.
- Local Vexa API authentication passes.
- Local STT route passes when transcription is enabled.
- Exact Google Meet URL/event occurrence matches the founder's active delegation.
- AI disclosure has been delivered and participant consent is active.
- Zero-cost policy passes.
- No concurrent bot uses the same Google browser identity/session.
- Human host controls lobby admission.

Any missing gate returns a typed blocker and makes no remote bot request. No guest fallback is allowed.

## 8. Failure and recovery behavior

| Failure | Required behavior |
|---|---|
| Compose is Lite or wrong tag | Block; do not mutate existing deployment |
| Missing scoped S3 values | Block before Compose up |
| storage-init fails | Do not start authenticated runtime |
| Prefix access test fails | Block; do not widen policy |
| Human login times out | Leave durable profile unchanged |
| Google OAuth email/sub mismatch | Delete temporary receipt only; require explicit re-provisioning |
| Profile missing/corrupt | Block; human re-provisioning required |
| Session restore/write-back fails | Mark bot failed; never join signed-out |
| Browser automation rejected | Stop; no stealth/humanized fallback |
| Lobby admission needed | Wait for human host; never click Admit |
| Consent denied/withdrawn | Stop capture, leave safely and purge transient evidence |
| First finalized transcript absent | Stop and create no empty report |
| Remote leave unconfirmed | Keep evidence/report blocked until leave is confirmed |

## 9. GitHub work breakdown

- #58 — Compose authenticated storage and human provisioning.
- #59 — Transparent browser patch and prohibited behavior regression gates.
- #60 — Same-browser Google OIDC identity binding and profile-generation proof.
- #61 — Quantum-AI runtime preflight, authenticated-only join and capture integration.
- #27 — Founder-side configuration and live acceptance; remains open until real Mac evidence and founder sign-off.

This repository currently has no milestone/discussion write API available to the connected GitHub integration. This blueprint and the linked Issues are the durable project plan; issue comments/PR conversation will carry decisions and evidence. Do not claim a GitHub Discussion or Milestone was created unless it is visible on GitHub.

## 10. Completion definition

Code completion requires all four issues' code and automated tests merged with CI green. Live acceptance is separate and must be run once on the founder's Mac:
- Preserve existing Lite deployment and volumes until backup and migration plan is reviewed.
- Provision the new Compose profile interactively.
- Verify account identity, storage prefix policy and restore/write-back.
- Run a short pre-existing internal Meet with disclosure and consent.
- Verify host admission, finalized transcript, remote leave and private report.
- Verify no hosted transcription/media egress, no fake media, no stealth/fingerprint spoofing and no hidden browser permissions.
- Record resource use, audit, retention, deletion and shutdown evidence.
- Founder approves or rejects the internal pilot explicitly.

No client meeting or production readiness claim before every critical acceptance gate passes.


## 11. Spawned-bot local STT network — production contract

The runtime is the control plane and is not itself the transcription client. The runtime's
DockerBackend creates a short-lived bot container through the Docker Engine socket. Therefore,
a health probe executed inside the runtime container cannot prove that a spawned bot can reach
Whisper. Do not report that probe as bot-to-STT acceptance.

The supported topology is dual-homed bot containers:

- The runtime service remains attached only to the Vexa Compose control-plane network.
- `DOCKER_NETWORK` remains the primary network passed as Docker `HostConfig.NetworkMode`.
  This preserves access to meeting-api callbacks and Redis.
- `DOCKER_EXTRA_NETWORK` is an explicit, separately configured local Docker network.
  The production target is a dedicated STT-only bridge (for example `quantum-ai-stt`) shared
  only by the local Whisper service and ephemeral Vexa bots. Do not use the existing
  `vexa-lite-net` for production: it may expose unrelated Lite control-plane services to bots.
  The existing Lite network can be a temporary development exception only, with that wider
  lateral-access risk understood.
- The runtime attaches a newly created bot container to the STT-only network while the container
  is stopped, using Docker Engine API `POST /networks/{id}/connect`, then starts the container.
  The existing Whisper container must be attached to the dedicated network as a separate,
  reversible operator action; provisioning and preflight never mutate persistent containers or
  create networks implicitly.
- The bot never replaces its primary network with the STT network. The runtime itself is not
  attached to the STT network. The host Docker socket remains a privileged control-plane boundary.
- An invalid, equal-to-primary, missing or unreachable extra network fails closed. A failed
  attachment prevents container start and triggers best-effort removal of the unstarted container.
  Cleanup errors are logged without hiding the original attach failure.
- No network is guessed, created, or attached to the existing Lite services by the patcher or
  preflight. The operator explicitly configures the network and verifies Whisper membership.

The runtime image and authenticated bot image are separate immutable local build outputs.
The provisioning command applies exact-version, sentinel-checked patches; builds the runtime and
bot images; renders `docker compose config --format json`; checks the resolved runtime image and
extra-network value; and only then atomically updates `RUNTIME_IMAGE` and `BROWSER_IMAGE` in
the owner-only Compose `.env`. It does not start, recreate or restart Compose services.

### Evidence levels (never collapse these)

| Evidence | What it establishes | What it does not establish |
|---|---|---|
| Compose config validation | Runtime image and extra-network setting resolve as intended | Network exists or bot can connect |
| Whisper container inspection | Whisper is attached to the configured extra network | A newly spawned bot attaches successfully |
| Runtime image build + patch sentinel | Patched DockerBackend is present in the selected runtime image | Docker Engine accepts the attach operation |
| Backend API tests | Create → attach → start ordering, failure cleanup and no-start-on-failure | Live daemon/network behavior |
| Actual spawned-bot smoke | The Vexa-created bot has both networks and reaches Whisper | Google admission, participant consent or transcript quality |
| Consented live Meet acceptance | Real join, disclosure/consent, audio capture and local transcript delivery | Autonomous conversation (which remains disabled) |

The read-only STT preflight verifies only the first two configuration/evidence layers and reports
`spawned_bot_live_connectivity=not_proven`. It does not execute a runtime health probe and must
never return a PASS claim for actual bot-to-Whisper traffic. A separate explicit acceptance run
must create a real Vexa bot and verify the Whisper health/stream endpoint from inside that bot,
then verify finalized transcript delivery through the existing Vexa callback path.

### Operational hardening requirements

- Keep runtime and bot images versioned and reproducible; do not mutate a running image tag in place.
- Keep Docker Engine socket access limited to the runtime service. Treat this as host-level privilege,
  not ordinary application access.
- Keep the bot's network set allowlisted and explicit. Do not expose Postgres, admin-api, runtime API
  or unrelated host services on the STT network.
- Preserve the existing Lite network and containers. Any network attach/detach of a persistent
  service requires a separate, explicit operator action and rollback plan.
- Record structured lifecycle events (workload ID, image reference, primary/extra network names,
  create/attach/start outcomes and terminal reason); never log OAuth tokens, S3 secrets, cookies,
  meeting URLs or transcript content.
- Bound startup and cleanup timeouts; retain the original failure cause if cleanup also fails.
- Add an alertable distinction between create failure, network attach failure, start failure,
  bot-to-STT connectivity failure and transcript-delivery failure.

A production Google identity is a dedicated, administrator-managed Workspace bot account with
least-privilege access, MFA and a documented recovery/rotation owner. The currently configured
personal Gmail identity is not silently promoted to that role. Production provisioning remains
blocked until the founder explicitly selects and provisions the intended managed bot identity,
or explicitly accepts a documented non-production exception.
