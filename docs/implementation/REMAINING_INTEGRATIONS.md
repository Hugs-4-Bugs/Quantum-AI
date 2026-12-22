# 2026-12-22 — current integration disposition

This entry supersedes older repository-state snapshots below. PR #131 is merged to `main` as `f334fedca97c6f4b7b031d2added91a07ff7a206`; its production dashboard route-proof and one-app XPC/Keychain/App Group/report-review implementation is in main. PR #134 is the current mainline-based Docker host-boundary follow-up and is not yet merged.

The remaining items in this document are not all code tasks. Founder-Mac and provider acceptance cannot be fabricated by CI:
- Hostinger and Google OAuth/Calendar: real credentials, read-only sync, Keychain persistence/restart and LaunchAgent behavior on the founder Mac.
- Meet: actual supported platform access, disclosure, participant consent, manual host admission, live media/transcript, remote leave and evidence-backed report.
- Participant-facing inference: blocked until the intended ChatGPT Go use is officially authorized; no API or alternate-model substitution.
- Audio: physical device selection, loopback audibility, echo, latency, interruption and cancellation tests on the founder Mac.
- Reports/governance: live report evidence, founder correction/export, privacy separation, retention/deletion and rollback acceptance.
- Security: production signing/App Group/SIP, Keychain ACL/process chain, broker lifecycle recovery, Docker daemon/worker boundary and accessibility acceptance.

A code test or successful container health check is not a live meeting acceptance result. No live Mac resource or user data is changed by PR #134.

# 2026-12-18 — Dashboard integration setup implementation note

Dashboard → Integrations now provides Hostinger and Google Calendar credential setup. Hostinger credentials and mailbox selection are stored in macOS Keychain, followed by a bounded real read-only Inbox/Sent sync. Google Desktop OAuth credentials are passed to the existing PKCE/state browser flow; after identity/scope verification, the OAuth record is stored in Keychain and Calendar sync runs. The UI reports non-secret status only.

Still required on the founder Mac:
1. Connect Hostinger using the real mailbox-specific credential and prove Inbox and server-identified Sent folders authenticate, scan and backfill; confirm backlog clears after repeat refresh.
2. Connect Google Desktop OAuth, verify the exact approved account and read-only scopes, and confirm real Calendar events and sync token persist.
3. Restart the dashboard and confirm both integrations remain connected from Keychain without re-entering secrets.
4. Disconnect/reconnect and verify local app credential lifecycle without claiming remote Google grant revocation.
5. Verify no password, OAuth client secret or token appears in browser responses, logs, .env, reports or Git.

The feature is code-level only until the above Mac acceptance is recorded. It does not enable Gmail content sync, outbound mail, Calendar writes, bot joining or participant-facing speech.

---

# 2026-12-18 — Dashboard audit activity and meeting task-state notes

Overview now reads the local audit ledger at `QUANTUM_AUDIT_PATH` (default `~/.local/share/quantum-ai/audit.jsonl`) through a read-only, complete-chain verification path. Only event type, timestamp and reason code are returned. If the ledger is absent, it shows "not started"; if corrupt, unsafe, symlinked or shared, the dashboard surfaces an unavailable/failed state rather than inventing activity.

Meeting task states are sourced from the local `MeetingRegistry` and explicit attendance-intent store. A past Google Calendar event is not counted as a completed meeting. Only a registry terminal status of `completed` counts as completed; failed/running/approval-needed records remain distinct. This is not a general background task runner and does not authorize joins, mail sends, Calendar changes, speech or external actions.

Live Mac validation must confirm the dashboard is reading the configured audit path and that a completed capture generates the expected audit events/report state. No existing log is rewritten or migrated by this dashboard view.

---

# 2026-12-18 — Hostinger initial-backfill execution note

The Hostinger monitor now provides a bounded, cursor-resumable multi-pass path. Dashboard refresh performs up to 3 passes; quantum-ai monitor once performs up to 5; quantum-ai mail catch-up --max-scans 25 can continue the initial Inbox/Sent backfill in one bounded invocation. Exit code 3 means a backlog remains after the selected pass limit; rerun safely because folder/UIDVALIDITY/last-UID cursors persist.

The durable index remains metadata-only. Message bodies and extracted attachment text are fetched on demand through read-only BODY.PEEK and are not persisted by this catch-up path. It introduces no IMAP write operations.

Live acceptance still requires a founder-Mac run that demonstrates: Inbox and server-identified Sent counts increase across passes; backlog eventually clears; the scan resumes correctly after interruption; and an indexed message can be opened on demand without persisting its body. A successful IMAPS handshake or one partial pass is not end-to-end mailbox acceptance.

---

# Current integration evidence — 2026-12-17 (PR #103)

- Post-meeting Google Meet transcript artifact importer: IMPLEMENTED in PR #103; exact head before documentation reconciliation `2090d1d7a7a7cfc10e46f5893cc496e723471246` passed Foundation validation #747 (397 tests) and Vexa authenticated Compose / transparent-browser validation #311. The PR's latest documentation-only commits are undergoing fresh CI.
- The importer revalidates the exact delegated primary Calendar event against the live read-only Calendar API, then retrieves only matching organizer-accessible Meet conference/transcript artifacts. It is post-meeting only, not bot attendance or live media.
- Google documents conference-record discovery as organizer-only. Invitee-only client/partner meetings are not guaranteed to be discoverable. Do not add scopes or attempt browser/session workarounds.
- Founder Mac live Google API permission and transcript availability test for an organizer-owned delegated event remains PENDING. Local report permissions and review remain PENDING until founder evidence exists.
- Authenticated Vexa browser provisioning/live joining remains BLOCKED by Google's explicit automated-browser rejection. Preserve all existing Vexa/Whisper assets; no local infrastructure changes are authorized by this PR.
- CAPTURE_ONLY, ₹0 incremental spend, read-only Calendar/Meet access, explicit consent and founder review remain mandatory.

---

# Remaining integrations: current acceptance and release gates

> **2026-12-17 release correction — Vexa live provisioning BLOCKED.** Google's sign-in rejected the automated Chromium browser as insecure. Do not run `scripts/provision-vexa-authenticated-profile.py`, start the authenticated Vexa live-capture sequence, or attempt browser/security workarounds. The steps below describing profile provisioning and live Vexa capture are historical and NOT actionable under ADR-0026. The Meet REST post-meeting transcript-artifact importer is IMPLEMENTED in PR #103; Foundation validation #743 passed 396 tests, while Vexa Compose validation #306 is still running. Live Google API / founder-Mac acceptance remains pending. Live bot attendance and real-meeting capture remain BLOCKED.

Last reconciled: 2026-12-13 against merged PR #62 commit `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`; live acceptance remains separate.

This document separates implemented code from integration evidence and founder-side
acceptance. A green CI run is not proof of a live Google Meet, hardware, mailbox or
provider workflow. Do not mark an item end-to-end verified without evidence from
the exact Mac configuration.

## Current repository state — reconciled 2026-12-15

- Current main baseline: `a3f0f601bf2f4a7bdd52cca0129805965c8b50f2`.
- PR #67 merged; Foundation PR run #589 and post-merge run #590 passed.
- PR #68 merged; Foundation PR run #592 (333 tests) and post-merge run #593 passed.
- PR #69 merged; Foundation PR run #596 and post-merge run #597 passed.
- These results do not establish Mac, live Google Meet, mailbox or hardware acceptance. Issue #27 and issues #58–#61 remain live acceptance tracking.

## Repository state

- PR #53, **Harden live Vexa capture and transcript ingestion**, was merged to
  `main` as commit `abc39a0b6174b2eaa67f215af062c21eec2c43cd`.
- Post-merge GitHub Actions run #267 completed successfully for that commit:
  JSON contract validation, dependency installation, deterministic core tests
  and mandatory context-file validation all passed.
- The later `main` status-record commit is
  `4acc4f0230696295821f517ac25376c4f017fd33`.
- PR #62, Implement authenticated Vexa Compose runtime foundation, merged into `main` as
  `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`. Post-merge Foundation run #49105705625 and
  authenticated Vexa Compose/transparent-browser run #49105705680 both passed on that
  exact commit. The Vexa run passed the prohibited-behavior scan, pinned upstream tests,
  TypeScript builds, actual patched worker-image build/inspection and Compose storage
  contract. Issue #27 remains open for founder-side configuration and live acceptance.

## Implemented and automated-test covered

- Founder-scoped meeting state, disclosure/consent/withdrawal gates, authority
  checks, commitment blocking and handover state transitions.
- Google OAuth and Meet conference/participant adapters with mocked contract tests.
- Read-only Hostinger IMAPS using EXAMINE and BODY.PEEK; bounded message/MIME
  parsing, local attachment metadata extraction and founder-reviewed briefs.
- Local meeting invitation registry with explicit per-event founder approval,
  duplicate/reschedule/cancellation handling and foreground watcher.
- Speaker identity registry that requires explicit confirmation or authenticated
  participant evidence; diarization cluster labels are not treated as identities.
- Consent-gated, bounded, deduplicated in-memory transcript evidence ingestion.
- Vexa transcript bridge supports current `start`/`end` and legacy
  `start_time`/`end_time` fields, validates timezone-aware absolute timestamps,
  rejects conflicting aliases and distinguishes bot-request acceptance from
  first finalized transcript evidence.
- Capture startup now gates the approved meeting scheduler and direct capture path
  on the pinned authenticated Compose runtime, successful storage-init, host-verified
  Keychain-HMAC receipt, current Google OAuth subject/email, pinned profile generation,
  local Whisper Compose-network route and Vexa API authentication. It waits a bounded
  interval for the first finalized transcript and stops without exporting an empty report.
- Same-context OIDC provisioning uses PKCE/state and verified userinfo; the receipt
  generation is pinned in Compose .env and propagated to the spawned bot. The host
  verifies HMAC; the bot checks restored receipt fields, generation and visible account.
  This is code/CI only, not live Mac proof.
- Evidence-linked founder-review report construction and local DOCX/PDF export.
- macOS duplex audio/DSP, VAD-triggered playback cancellation and offline TTS
  primitives with unit tests; physical audio and Meet routing are not thereby
  verified.
- Metadata-only, hash-chained local audit ledger and read-only security checks.

## Evidence that exists, but is narrower than end-to-end proof

- Founder-supplied Docker evidence showed Vexa and the local Whisper STT container
  on the same Docker network, in-container DNS resolution, HTTP 200 from the
  local STT health endpoint, and two successful upstream synthetic
  `make stt-smoke` runs. This proves local STT health/synthetic transcription
  only; it does not prove that a Vexa bot receives live Meet audio or that
  Quantum-AI ingests a real finalized transcript.
- PR #52's post-merge Actions run #265 passed 216 deterministic tests.
- PR #53's post-merge Actions run #267 passed its validation job. Neither run
  proves live Meet admission, participant consent, live diarization, Mac audio,
  or a complete real-meeting report.

## Remaining founder-side and live acceptance work

1. **Google OAuth and conference discovery:** complete a live test using the
   intended Google account and the existing Desktop OAuth client. Confirm the
   authorized account, requested scopes and active conference resolution.
2. **Authenticated Vexa Compose:** after confirming PR #62's post-merge Foundation and dedicated Vexa workflows are green,
   prepare the separate pinned Compose checkout.
   Configure the separate Compose .env and scoped userdata credentials without
   changing the existing Lite stack. Start only storage + storage-init, then run
   compose-storage-preflight. **BLOCKED — do not run** `scripts/provision-vexa-authenticated-profile.py`; the founder's actual Google browser sign-in was rejected. The remaining profile/receipt steps are historical only. Verify the signed receipt,
   profile-generation pin and S3 restore/write-back. Start/recreate the remaining
   Compose services only after provisioning succeeds. Then run
   quantum-ai vexa authenticated-preflight --vexa-dir "$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"
   and quantum-ai vexa compose-stt-preflight --vexa-dir "$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28". The legacy
   quantum-ai vexa doctor command checks the existing Lite endpoint only and is not
   proof of authenticated Compose readiness.
3. **Live Meet capture:** run a short, already-created internal meeting selected
   from the founder-approved Attendance Queue/scheduler in CAPTURE_ONLY mode, with
   every participant informed and consenting and the actual host admitting manually.
   Verify the bot joins as the approved Google account, at least one finalized
   transcript segment arrives, remote leave is confirmed and a non-empty private
   report is exported. No client meeting.
4. **Reports:** verify the captured transcript's evidence references, timestamps,
   uncertainty labels, private file permissions and DOCX/PDF contents on the real
   test output. A synthetic example is not acceptance.
5. **Hostinger Mail:** run the read-only mailbox test using founder-provided
   credentials, then verify the brief and locally extracted attachments. No
   outbound mail capability is permitted.
6. **Speaker attribution:** map a speaker only through a separately confirmed
   authenticated participant resource or explicit founder confirmation in a
   consenting test. Otherwise retain "Unverified speaker".
7. **Mac audio:** validate microphone/speaker permissions, selected devices,
   virtual loopback, actual Meet audibility, echo, latency, interruption and
   cancellation with a second consenting participant. Device enumeration or
   route-check alone is not proof of audible Meet injection.
8. **Host admission:** keep waiting-room admission manual. The documented Meet
   REST API exposes spaces, members, participants and sessions, but no
   waiting-room Admit/Deny action is established by this integration.
9. **Handover:** demonstrate founder arrival through authenticated participant
   identity/session evidence, immediate handover, no AI speech while founder has
   control, and explicit founder return. Display-name matching is forbidden.
10. **Operations/security:** record CPU, memory, disk, network egress, provider
   destinations, audit integrity, stop behavior, retention and deletion results
   from the exact Mac configuration. Redact secrets and participant data.
11. **Pilot approval:** founder explicitly approves only after all critical gates
    pass. No client deployment before that approval.

## Hard provider and product boundaries

- **CAPTURE_ONLY is the only presently permitted meeting runtime.** It can
  disclose, capture/transcribe with consent, stop safely and produce a private
  founder-review report. It must not call a model, speak to participants,
  respond autonomously or make commitments.
- The local SIWC OAuth implementation and a granted plan-use scope do not prove
  Go-plan inference entitlement for this app or this use case. The current
  Sign in with ChatGPT Terms prohibit another user's activity from triggering
  requests to the authenticated user's plan. A client participant's utterance
  must therefore not trigger Quantum-AI inference on the founder's Go account.
  Do not bypass this with batching, proxying, browser automation, a second model
  or API billing. See
  https://openai.com/policies/sign-in-with-chatgpt-terms/revisions/2026-11-04/
  and https://developers.openai.com/siwc/quickstart.
- Google Meet's documented REST API supports conference/participant metadata
  and meeting-space/member controls, but this repository does not automate
  waiting-room moderation. The human host remains responsible for admission.
  See https://developers.google.com/workspace/meet/api/reference/rest/v2.
- Vexa is used here as a capture/transcription adapter. Do not assume it provides
  participant-facing speech injection. Offline macOS TTS is local playback,
  not proof that Google Meet receives the audio.
- Preserve the zero-incremental-spend constraint: no paid API, paid bot minutes,
  hosted transcription, VPS, trial with auto-charge, extra/local model or
  replacement reasoning provider.
- Preserve existing databases, Docker volumes, model files and local data.
  Do not modify the separate **Paragonel $1B Goal** automation.
- Do not send email, schedule/invite meetings, share reports or make commercial,
  legal, financial, hiring or delivery commitments automatically.

## Release decision

- **Internal CAPTURE_ONLY test:** conditionally ready to attempt only after the
  founder completes local readiness checks, a pre-existing meeting is delegated,
  the host admits the bot, and all participants consent.
- **Autonomous conversation / client representative:** BLOCKED. The current
  ChatGPT Go plan-use restriction prevents participant-triggered responses,
  and live audio/handover/attribution gates are not proven.
- **Client pilot:** BLOCKED until all critical acceptance gates above pass and
  the founder explicitly approves the pilot.


## Authenticated Vexa runtime milestone — merged implementation (2026-12-13)

The previous Lite/guest path is not an acceptable authenticated solution. Upstream Vexa v0.12.28 supports authenticated browser sessions on Compose, not Lite. Work is now tracked in:
- #58 Compose storage and human provisioning.
- #59 transparent browser patch and removal of stealth/fingerprint/fake-media/humanized behavior.
- #60 same-browser Google OIDC identity binding and profile-generation proof.
- #61 authenticated-only Quantum-AI join integration and local Whisper network reachability.
- Founder live acceptance remains #27.

Blueprint: docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md.
The patcher, cleanup script, Compose preparation script, read-only preflight module and tests are merged into `main` through PR #62. Post-merge Foundation and Vexa CI passed on merge commit `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`. The adapter remains fail-closed. Mac-side storage configuration, identity provisioning, Whisper routing and real-meeting acceptance remain outstanding. Do not start or migrate the Compose deployment until storage and identity gates are complete. Preserve existing Lite containers, volumes and Whisper service.


## Mandatory roadmap execution and progress updates (2026-12-14)

The phase-by-phase execution order, dependencies, exit evidence, status vocabulary and session handoff are controlled by [`docs/PROJECT_ROADMAP.md`](../PROJECT_ROADMAP.md). This document remains the detailed live-integration checklist; it does not replace the roadmap.

For every assigned task, read the roadmap and applicable PRD/blueprint/ADR first. Record the affected phase and requirement IDs, execute the relevant checks, and update this document, the roadmap and other affected project documents in the same change set. Record exact test output, environment, commit, PR and CI evidence. Do not promote code/CI status to live acceptance without founder-supplied evidence from the exact Mac configuration.

The current release remains CAPTURE_ONLY. Live authenticated Meet, transcript-to-report, speaker, audio/handover, security/operations and founder sign-off gates remain governed by the existing checklist below and the roadmap. This documentation change does not claim those gates passed.

## Phase 0 baseline follow-up — 2026-12-14
- PR #64 CI run #49301283990 failed one dashboard test because its fixed 2026-12-14 10:00 Asia/Kolkata event timestamp had elapsed by runner execution; 319/320 tests passed.
- Updated only the test fixture to compute a future timestamp in Asia/Kolkata at runtime; production behavior unchanged. Test-fix commit: `3d16f17399cab548d1b2e075ba4bfa3a9cd5c8f0`.
- Exact-head Foundation validation run #49306196711 (run 553) passed; PR #64 merged to `main` as `47407cbe1a950f0cf2c7352863fa9d75c2470ca3`. Live Mac, mailbox, Google Meet and hardware acceptance remain separate and pending.

## Phase 0 traceability audit — 2026-12-14
- New matrix: `docs/requirements/TRACEABILITY_MATRIX.md`, grouped mapping for PRD functional requirements FR-01–FR-27 and FR-31–FR-68 plus unnumbered NFRs.
- It records the current CI/live evidence boundary and identifies duplicate FR-42–FR-48 identifiers, missing FR-28–FR-30 and missing test-name-level mapping.
- PR #65 reconciliation CI run #49306574432 (run 555) passed; merge pending.
- Phase 0 remains open. Current next work: issue #58–#61 status addenda, exact source/test mapping, then controlled PRD ID normalization.

## Requirement traceability source-path update — 2026-12-14
- The matrix now names verified modules: `src/quantum_ai/mailbox_monitor.py`, `src/quantum_ai/dashboard.py`, `src/quantum_ai/cli.py`, `src/quantum_ai/capture_runner.py`, plus audio/transcript integration contracts and the authenticated Vexa blueprint.
- Confirmed exact dashboard test: `tests/test_dashboard.py::test_snapshot_separates_inbox_sent_and_uses_calendar_as_schedule`; it passed PR #64 run #49306196711.
- Remaining test mapping must be test-function-level; folder references are not sufficient. PRD ID collisions/missing IDs remain unresolved pending controlled normalization.
- Issues #58–#61 current status addenda now record PR #62 merge and both post-merge workflow passes; live acceptance remains pending.

## Phase 0 exact test inventory — 2026-12-14
- Matrix now lists named tests from `test_google_calendar.py`, `test_mail_intelligence.py`, `test_vexa_transcript.py`, `test_meeting_supervisor.py`, `test_capture_runner.py`, `test_attest_vexa_google_profile.py`, `test_vexa.py`, `test_audio_duplex.py`, `test_macos_audio.py`, `test_evidence_report.py`, `test_evidence_pipeline.py`, `test_policy.py`, `test_audit_ledger.py` and `test_dashboard.py`.
- Requirement-to-test mapping remains grouped and needs individual positive/negative coverage plus source line references. This does not claim all FRs are fully covered.
- Issues #58–#61 now reflect PR #62 merged and its two successful post-merge workflows; actual Mac/Meet acceptance remains pending.

## Vexa spawned-bot STT runtime merge — 2026-12-14
- PR #63 merged as `5b741511ff98054ade8bbf460add884cb9c660f9` after reconciliation with current `main`.
- Exact PR-head Foundation run #49333002349 and Vexa authenticated Compose run #49333002222 passed. The Vexa workflow built the patched worker/runtime images and proved a spawned workload could reach a local HTTP STT endpoint through a separate Docker network in CI.
- Production network contract: set `DOCKER_EXTRA_NETWORK=quantum-ai-stt`; attach only Whisper and ephemeral Vexa bots to that dedicated network. Preserve the existing `vexa-lite-net`; do not expose Lite control-plane services to spawned bots. The reversible helper and founder runbook now enforce/document this contract.
- Still pending on the founder Mac: configure the dedicated network and attach Whisper, run authenticated Compose storage/profile preflight, verify Google identity receipt and restore/write-back, then perform a short disclosed/consented internal Meet and verify finalized transcript, remote leave and private report.
- CI Docker connectivity uses a disposable test HTTP endpoint. It is not evidence of connectivity to the founder's existing Whisper container or Google Meet acceptance.


## Participant identity and meeting-local interaction — 2026-12-15

- FR-69–FR-72 added to the PRD: verified participant naming, consistent Quantum-AI-owned labels, meeting-timezone greetings and natural turn-taking constraints.
- The current speaker registry already requires an explicit founder confirmation or authenticated platform participant resource. No display-name/voice identity guessing is permitted.
- A deterministic meeting-timezone greeting helper and unit tests are added on `feat/meeting-participant-intelligence-v2`. It re-evaluates the existing `evaluate_join` policy against the exact delegation and readiness snapshot (consent, disclosure, zero-cost and official Go inference authorization); it never invokes inference or TTS.
- Foundation CI run #49446823821 (run #588) passed 331 deterministic tests on exact head `9bc061cbde331317d85021e1391b6374c7d5ffdc`; run #587 exposed and led to correction of an expired-delegation test fixture.
- CAPTURE_ONLY remains silent. Participant-triggered reasoning/speech remains blocked pending official provider authorization/eligibility. Live diarization, platform resource identity, dashboard/report label propagation and actual speech remain founder acceptance/provider gates.


## Audio device diagnostics — implementation submitted 2026-12-15
- Added enumeration-only input/output capability and Core Audio host API inspection plus structured candidate-loopback diagnostics.
- This improves device selection but intentionally does not change Mac permissions, open streams, play audio or mark Meet injection accepted. Real audibility, echo, latency, interruption and cancellation remain on founder acceptance issue #27.


## Acceptance matrix correction — 2026-12-15

The following distinctions remain authoritative for release decisions:

| Capability | Code/CI | Founder-side evidence | Release |
|---|---|---|---|
| Automatic voice-to-person recognition | NOT IMPLEMENTED | None | BLOCKED |
| Manual founder speaker confirmation | IMPLEMENTED; constrained to exact authenticated Google subject in capture roster | Real participant/session correlation still required for client identities | PARTIAL |
| Automatic participant conversation | Policy helper only; no runtime inference path | Provider authorization and eligible use not established | BLOCKED |
| Authenticated Google browser profile | IMPLEMENTED / CI | Mac provisioning, storage isolation, profile restore/write-back | PENDING |
| Real Meet capture/transcript | IMPLEMENTED / CI | Consented internal Meet, host admission, actual transcript and confirmed remote leave | PENDING |
| macOS local audio/TTS | IMPLEMENTED / UNIT TESTED | Permission/device/loopback/remote audibility/echo/latency/interruption test | PENDING |

Do not infer a client speaker's identity from the founder's Google subject, a display label, Vexa speaker cluster, voice similarity or a participant list alone. Client diarization clusters remain unverified unless a separately authenticated and tested source correlates the audio track to the participant resource.

Conversation remains prohibited in CAPTURE_ONLY. The official provider-use authorization and eligibility path must be independently established before a participant-triggered inference workflow can be reconsidered. No model substitution or provider bypass is permitted.


## Spawned-bot to local Whisper verification — 2026-12-15

- PR #96 Vexa authenticated Compose run #49529521115 passed. It built and inspected the patched bot worker image and patched runtime image, then executed the patched DockerBackend from inside the runtime image.
- The CI integration test started a real DockerBackend workload across distinct primary and STT bridge networks and successfully called an HTTP health endpoint through the `vexa-lite-whisper:8000` service alias. CI's Whisper endpoint is a disposable HTTP probe, not the founder's Whisper model container.
- Added a safe founder-side command: `bash scripts/test-vexa-docker-backend-live-network.sh`. It verifies the provisioned runtime image and existing Whisper network memberships, launches a UUID-named temporary workload through the real DockerBackend, calls the founder's actual local Whisper health endpoint and removes only that temporary workload.
- Code/CI: PASS. Founder Mac runtime image build, local network attachment and actual Whisper endpoint test: PENDING until the command is run on the founder Mac. This test does not prove speech transcription, bot audio delivery or Google Meet capture.

 
## PR #96 review corrections — 2026-12-15
- Addressed both P2 review findings: roster confirmation provenance is retained across refreshes by stable participant resource; loopback diagnostics correlate captured audio with the emitted 440 Hz tone and reject unrelated signal.
- Added regression tests for confirmed/unconfirmed participants and matching/unrelated audio.
- Foundation validation #49537020445 (run 685) passed all 367 deterministic tests on exact head `47ddbcefb062334e1af8f238b73cec7b7101b19f`.
- Vexa authenticated Compose workflow #49537020530 (run 237) is still running on that same head. Keep the PR unmerged until both required workflows pass.
- These CI checks do not prove live Mac provisioning, actual Whisper model transcription, Google Meet admission, transcript delivery or physical Meet audibility.

 
## PR #96 final CI reconciliation — 2026-12-15
- Exact PR head `52dcfbfb86950886586b2657fd03560644c9e525`: Foundation #49537199059 (run 686) passed 367 deterministic tests; Vexa authenticated Compose #49537199031 (run 239) passed; GitGuardian passed.
- CI built and inspected the patched Vexa bot worker and runtime images, then launched a disposable workload through the actual patched DockerBackend. The workload retained the Vexa primary network, joined the dedicated STT network before start, and reached a disposable HTTP health endpoint named as local Whisper.
- Docker runtime image build and spawned-workload network/HTTP reachability are now **CODE + CI VERIFIED**.
- Still pending: run the same acceptance script on the founder Mac against the existing `vexa-lite-whisper` container after the explicit dedicated-network setup. CI's disposable endpoint is not the actual Whisper model, transcription quality or live Meet audio.
- Authenticated Google profile restore/write-back, real Google Meet admission/consent, finalized transcript, remote leave, private report and physical audio acceptance remain founder-side gates under issue #27.

Founder Mac evidence reconciliation — 2026-12-15:
The pinned Vexa Compose checkout and services exist and are running, but authenticated `.env` values remain blank/missing: BOT_AUTHENTICATED, BOT_USERDATA_S3_PATH, BOT_S3_ENDPOINT, BOT_S3_ACCESS_KEY and BOT_S3_SECRET_KEY. Root/scoped credential separation and storage-init prefix-isolation proof are NOT PROVEN. Do not run human profile provisioning until these gates pass.

The existing Whisper container is attached to `vexa-lite-net` and `vexa-v012_vexa`; dedicated `quantum-ai-stt` is absent. No network mutation has been made. Live spawned-bot-to-actual-Whisper health remains PENDING.

After fetch, local Git is 50 commits behind origin/main. Preserve the startup-script edit and both untracked reports; do not reset/stash/checkout/pull blindly. 7.7 GiB free disk requires Docker image/cache inspection before local image builds.

PR #96 merged. PR #95 is still open; CLI fixes committed through `f360967f50ad54e3d56676aa8cc8fa0ba89b078c`, but exact-head CI has not yet been confirmed. PR #92 private scheduled-report-path fix remains open and non-mergeable against its stale base; reconcile separately.

## Consolidated founder acceptance preflight — implementation submitted 2026-12-15
- Add `quantum-ai acceptance preflight` to collect read-only authenticated Vexa identity/Compose status, Whisper network configuration and macOS audio device enumeration.
- The JSON report labels live bot-to-Whisper connectivity, live Meet admission/transcript/report, physical Meet audio, voice recognition and autonomous conversation separately; it cannot mark these live gates passed from local configuration checks.
- No Docker or audio mutation is performed by the command. CI pending.

- Acceptance preflight exit 0 is limited to local CAPTURE_ONLY readiness (authenticated Compose + Google identity, Whisper dedicated-network configuration and audio device enumeration). It is not release acceptance. Live Meet admission, consent, finalized transcript, remote leave, private report and physical audio remain independently pending; JSON keeps `release_ready=false` until governed live acceptance and founder approval.


## Google Meet post-meeting transcript artifacts — implementation status (2026-12-17)

The founder-invoked importer is implemented in PR #103, branch `feat/google-meet-transcript-artifact-import`:
- Read-only Google Meet REST v2 conference, transcript and transcript-entry retrieval.
- Exact primary Calendar event + retained founder delegation required; the exact event is re-fetched from Google immediately before Meet retrieval and current status, Meet URL and occurrence times are compared.
- Explicit `--consent-confirmed` required.
- Conference, transcript and entry pagination are bounded; duplicate resource names are deduplicated; timestamps, 30-day retention and exact participant resource paths are validated.
- Missing transcript artifact, generated-but-empty transcript, HTTP 401/403, malformed timestamps and repeated pagination tokens fail distinctly and safely.
- Entries flow into the existing consent-gated evidence pipeline. Participant resource IDs remain unverified grouping keys; decisions/actions are not inferred.
- Private non-overwriting JSON plus founder-review PDF/DOCX exports are implemented. No outbound mail, Calendar changes, live joining or participant-facing inference.
- Foundation validation #743 passed on exact PR head `cb712fb07a5b003b0182dc8dbb2686e7f73fd0ff`: 396 tests passed. Vexa authenticated Compose validation #306 is still running.

Google API limitation: `conferenceRecords.list` returns only conferences where the authenticated user is the meeting organizer. Invitee-only client/partner meetings are not guaranteed to be discoverable; do not attempt to bypass this restriction.

Remaining: live Google API permission/artifact acceptance on the founder's Mac for an organizer-owned event. This remains post-meeting artifact import, not live attendance or real-time transcription. Do not claim end-to-end readiness until founder acceptance passes.
