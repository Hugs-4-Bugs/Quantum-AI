# Vexa self-hosted deployment for Quantum-AI

## Current decision: authenticated Vexa browser provisioning BLOCKED — do not run

**2026-12-17 correction:** The founder's actual provisioning attempt reached Google's sign-in page and Google rejected the automated Chromium browser as insecure. Per ADR-0026, stop the automated browser-profile provisioning workflow. Do not rerun `scripts/provision-vexa-authenticated-profile.py`, change browser fingerprints/flags/timeouts, copy Chrome cookies, or attempt security workarounds. This is a platform rejection, not a missing Docker/Chromium installation. All provisioning and live-run sections below are historical implementation context, NOT executable operator instructions. Live Vexa joining remains BLOCKED. The Meet REST post-meeting transcript-entry importer is NOT IMPLEMENTED; it is the next engineering priority, not an available product workflow. Do not promise transcript import until the adapter, tests, exact meeting binding and private report integration are complete.

Quantum-AI requires the Google browser profile to join as the founder-approved account. The pinned upstream Vexa v0.12.28 documentation states that authenticated-bot provisioning is supported on the Compose deployment surface and is not available on Lite.

Therefore:
- Use a separate pinned Vexa v0.12.28 Compose checkout for the future authenticated runtime.
- Do not treat the existing Vexa Lite deployment or its storage sidecar as authenticated-capable.
- Do not delete, stop, recreate, migrate or overwrite the existing Lite containers, volumes, database or Whisper STT service while preparing Compose.
- Do not build or activate the historical guest-entry overlay. Anonymous/guest fallback is prohibited.
- Do not run a client meeting. CAPTURE_ONLY, disclosure, participant consent and manual host admission remain mandatory.

Authoritative implementation plan: docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md.
Decision gate: docs/adr/ADR-0025-authenticated-vexa-join-compliance-gate.md.
Work breakdown: GitHub issues #58–#61; founder live acceptance remains tracked by #27.

## Upstream authenticated-bot mechanism

The upstream v0.12.28 authenticated-bots guide describes:
1. Human-controlled profile provisioning through make login.
2. Auth-essential browser profile persisted below BOT_USERDATA_S3_PATH.
3. BOT_AUTHENTICATED=true on meeting-api.
4. Dedicated BOT_S3_ENDPOINT, BOT_S3_BUCKET, BOT_S3_ACCESS_KEY and BOT_S3_SECRET_KEY.
5. Compose storage-init creates a separate S3-compatible account and a bucket policy scoped to the userdata prefix.
6. storage-init proves own-prefix read/write and denies access to recordings and other prefixes.
7. Vexa restores the profile before launch and writes rotated state back on clean teardown.

The browser profile contains active Google session material. Treat it as a credential. Never put it in Git, issue text, PR artifacts, logs or reports. Never reuse the storage root/admin credentials for BOT_S3.

## Prepare a separate pinned source checkout

This preparation step does not start Docker or touch existing containers/volumes.

From the Quantum-AI repository root:

    chmod +x scripts/prepare-vexa-authenticated-compose.sh
    ./scripts/prepare-vexa-authenticated-compose.sh

Default destination:

    ~/.local/share/quantum-ai/vexa-compose-v0.12.28

The script:
- Clones exact tag v0.12.28 into a new path.
- Refuses to overwrite a non-Git path or change an existing checkout at another revision.
- Verifies that the upstream root Makefile defaults to Compose.
- Does not create .env, start Docker, provision credentials, run make all or alter the existing Lite deployment.

The old scripts/start-vexa-self-hosted.sh entrypoint now delegates to this safe preparation-only script. It no longer starts a deployment.

## Authenticated storage and login configuration

PR #62 is merged and both post-merge CI workflows passed on merge commit `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`. Do not start the full Compose stack until the separate .env is configured and the storage-only preflight is ready. The required configuration is:
- BOT_AUTHENTICATED=true.
- A dedicated BOT_USERDATA_S3_PATH for the single founder-approved identity.
- BOT_S3_ENDPOINT reachable from Vexa containers (upstream Compose internal endpoint is http://storage:9000).
- BOT_S3_BUCKET.
- A dedicated BOT_S3_ACCESS_KEY and BOT_S3_SECRET_KEY that differ from MINIO_ACCESS_KEY and MINIO_SECRET_KEY.
- Strong non-placeholder root/admin secrets generated locally.
- No hosted Vexa transcription token or paid external STT.

The upstream Compose storage-init service must complete its prefix-isolation proof before meeting-api is allowed to start. A failed policy check must block startup; never widen the bucket policy to make the test pass.

Before opening the provisioning browser, run the read-only storage gate:

    quantum-ai vexa compose-storage-preflight --vexa-dir "$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"

The following provisioning command is HISTORICAL and BLOCKED by ADR-0026. **Do not execute it.** It is not an outstanding setup step and must not be re-enabled by retrying browser configuration:

    # BLOCKED — DO NOT RUN:
    # python3 scripts/provision-vexa-authenticated-profile.py --vexa-dir "$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"

Historical implementation behavior only: this path launches Playwright-controlled Chromium for Google sign-in and was rejected by Google on the founder's Mac. Its code/CI tests do not prove a supported browser session or live meeting access. Do not run it.

The helper writes the expected verified email and stable Google subject into the protected Compose .env. Start/recreate meeting-api only after profile provisioning succeeds so its bot-spawn contract can pass those expected identity values to the bot container. Do not print or share the .env or identity receipt.
 The browser session is tied to the exact Google OAuth identity through the same-context OIDC proof implemented for issue #60. A separate system-browser OAuth login, a visible display name, or Vexa /auth/me alone does not prove the bot profile identity.

## Transparent browser requirement

The pinned upstream source contains browser stealth/fingerprint spoofing, automation-masking flags, fake media/permission bypasses and humanized OS-level input designed to defeat Meet input-authenticity checks. The Quantum-AI overlay removes these behaviors and uses ordinary Playwright interactions only.

If Google Meet blocks standard automation, the bot must fail and report the limitation. Do not re-enable stealth, fake media, humanized input, anti-detection behavior or lobby bypass. The source patch and CI workflow are not proof of live admission.

## Local Whisper STT integration

The founder's existing Whisper container was previously verified on the Vexa Lite Docker network. The new Compose deployment uses a different project network by default. Issue #61's code now includes a read-only runtime-to-Whisper preflight and a safe, reversible way to attach the existing self-hosted Whisper container to the Compose bot network without hosted STT, LAN exposure or destructive container recreation.

A reversible helper is now prepared for the final acceptance window: scripts/manage-vexa-whisper-network.sh. It is read-only until the explicit QUANTUM_APPROVE_STT_NETWORK_CONNECT=YES environment gate is supplied. It preserves the original vexa-lite-net attachment and does not restart/recreate the Whisper container or touch volumes. After the approved attachment, run quantum-ai vexa compose-stt-preflight --vexa-dir "$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28". To roll back, set QUANTUM_APPROVE_STT_NETWORK_DISCONNECT=YES and invoke the same script with --rollback. Do not run either network-changing path before the founder approves the live Mac acceptance step.

Do not change the Whisper container, its volumes or network attachments until the preflight and rollback plan are reviewed and the founder explicitly approves the Mac-side action.

## Historical runtime gates — not currently actionable

The gates below describe the retired Vexa live-capture design. They do not authorize starting services, provisioning a profile, creating a bot or testing a client meeting. All live Vexa gates remain BLOCKED until a separately approved, supported non-evasive route passes founder-controlled Mac acceptance.

Before any bot request (historical design only):
- Exact pinned Compose deployment and healthy local API.
- BOT_AUTHENTICATED=true and storage-init prefix proof passed.
- Profile restore succeeds.
- Same-browser Google OIDC proof is valid and matches the expected verified email and subject.
- Browser compliance patch is applied.
- Local STT route is reachable when transcription is enabled.
- Exact existing meeting occurrence has active founder delegation.
- AI disclosure and participant consent are complete.
- No concurrent bot uses the same identity/session.
- Zero-cost policy passes.

The existing adapter's fail-closed request contract is code/CI behavior only. It does not make the current Google browser rejection pass, does not establish a working bot session, and must not be described as a usable live-meeting workflow.

## Current acceptance status

Code/CI validates configuration parsing, source patching, storage policy contracts, same-browser identity binding, adapter request gating and deterministic tests. Only the founder's Mac can validate actual Keychain access, Docker resource use, profile provisioning, identity persistence, the approved STT network attachment, Google Meet admission, transcript delivery, remote leave and private report export.

Do not label the authenticated runtime ready until both code CI and the founder-controlled live acceptance checklist pass.
