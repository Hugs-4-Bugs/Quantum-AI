# 2026-12-22 — authoritative execution status after PR #131

This entry supersedes the older 2026-12-22 header that labels PR #131 NOT MERGED and any older statement that production HTTP/XPC route mediation is still only on a work branch.

- PR #131 is merged to `main` as `f334fedca97c6f4b7b031d2added91a07ff7a206`. The merged source implements protected dashboard route proof verification, the native WKWebView bridge, split XPC trust domains, helper-mediated Keychain operations, App Group migration and founder report review/correction.
- PR #134 is the current mainline-based Docker host-boundary follow-up. It adds rendered pinned-Compose host-boundary enforcement, adversarial DockerBackend worker-create payload tests, broker crash/restart and ad-hoc signed upgrade/rollback contract tests, dashboard accessibility contracts, localized visible Google Meet admission selectors, and stale-document reconciliation. It is not merged yet.
- **Phase 0:** crosswalk validator passes (70 normative FR IDs, 73 crosswalk rows, 240 named test references on the prior PR #134 head), but exhaustive clause-by-clause source/test line coverage and full historical status reconciliation are not proven; do not claim the entire PRD is 100% complete.
- **Phase 1:** implementation has materially advanced, but exit remains BLOCKED by #119 pending production signing/entitlement, App Group SIP, real Keychain ACL/process chain, production-signed release recovery, live Docker/host review, VoiceOver/contrast acceptance and founder-Mac adversarial acceptance. CI now covers broker restart/upgrade/rollback contracts, accessibility source contracts and rendered Compose/worker payload policy.
- **Phase 2:** code exists; live Hostinger, Google OAuth/Calendar and macOS LaunchAgent acceptance remains.
- **Phase 3:** real supported live Meet admission, consent, audio/transcript, reconnect/leave and report path remains unaccepted; Google's automated browser rejection is not to be bypassed.
- **Phase 4:** participant-facing inference/speech is blocked unless the intended ChatGPT Go use is officially authorized. Do not substitute a paid API, alternate model or unofficial endpoint.
- **Phase 5:** report-review code exists; retention/deletion, privacy/redaction and live founder usability acceptance remain partial.
- **Phase 6:** not ready. No pilot or production claim.
- Do not change the dependency order or move to live Mac/Meet acceptance as a substitute for outstanding code-level Phase 1 gates. When the code gates pass, live Mac testing is the next separate acceptance stage, not proof of completion by itself.

## 2026-12-22 — Phase 1 implementation addendum (PR #131; NOT MERGED)

- The existing Quantum-AI dashboard remains the sole founder-facing UI and is now hosted by the one-app native WKWebView shell. No separate recorder/meeting client/companion application is added.
- The single-app package now contains separate XPC trust domains: approval/request broker → signed native host only; Keychain broker → signed Keychain helper only. The helper checks the signed backend → host parent-process chain before requesting allowlisted Keychain get/set/delete. The approval broker does not export Keychain RPC.
- Founder approval receipts are native-confirmed, short-lived, exact-meeting/type/action-bound Ed25519 proofs. The Python verifier checks the current XPC session key and OS UID and consumes receipts through durable append-once audit events. The active capture runner remains CAPTURE_ONLY, and the supervisor returns a decision only; external actions are not implemented or enabled.
- Foundation #1222 passed 594 tests and traceability passed 70 normative FR IDs / 73 crosswalk rows / 233 resolved test references on exact head `66cab70bd7bc295470f907dd240e16fb1d137c77`; GitGuardian passed. macOS dual-XPC bundle #134, peer isolation #181, WKWebView bridge #235 and optional legacy importer contract #119 passed. The bundle launched through LaunchServices and exercised a read-only helper-to-Keychain XPC probe; the XPC harness verified Swift-to-Python request and approval receipts, one-use replay denial and a rogue same-UID rejection. WKWebView acceptance remains a synthetic-page test, not founder-Mac dashboard acceptance. Vexa authenticated Compose #650 passed patched worker/runtime image builds, DockerBackend checks and a spawned workload-to-local-STT-health network probe. No Whisper model or live Meet admission/transcription is inferred. The separate recorder build was retired; the legacy importer is optional only.
- Phase 1 remains blocked by issue #119 until exact-head native CI, real production signing/App Group entitlement, macOS 15+ SIP-denial, Keychain ACL/process-chain, Docker-boundary, recovery and founder-Mac acceptance all pass. Do not proceed to later phase exit or client pilot on the basis of unit tests alone.

---

The separate Vexa Desktop/ScreenCaptureKit build workflow is retired and replaced by optional legacy importer contract #114. Quantum-AI does not require or build a second recorder application. The optional SQLite importer is read-only legacy experiment code only and earns no Phase 3/live-meeting acceptance credit. Preserve existing Vexa data and user assets; the actual live meeting runtime remains an open Phase 3 requirement inside the single Quantum-AI application.

## 2026-12-21 — Requirement audit reconciliation

The requirement audit at [REQUIREMENT_COMPLETION_AUDIT_2026-12-21.md](requirements/REQUIREMENT_COMPLETION_AUDIT_2026-12-21.md) is the current status reconciliation. Phase 0's initial inventory/crosswalk exists, but full assertion-by-assertion coverage and complete exact source/test line evidence are not finished; therefore Phase 0 is not treated as fully closed for the 100% completion claim. Phase 1 remains blocked by issue #119. Phase 2 has code with live acceptance pending; Phase 3 is blocked on supported live Meet join/media; Phase 4 is blocked on officially authorized inference; Phase 5 is partial; Phase 6 is not ready.

FR-73 is mandatory: one Quantum-AI product/application and one responsive founder dashboard. No separate recorder/meeting/companion app may be required. Native XPC/broker/worker processes are internal components of that same application only.

# Canonical execution order — Phase 0 through Phase 6 (2026-12-18)

**Authority:** This is the founder-approved, mandatory end-to-end execution sequence for the complete Quantum-AI product. It supersedes older phase groupings and interim milestone ordering elsewhere in this roadmap. Older numbered entries below remain historical work records, not a replacement execution sequence. Do not reduce scope to a capture-only or post-meeting-only product.

1. **Phase 0 — Complete repository audit**
   - Audit every requirement, design decision, architecture detail, integration, security constraint and acceptance criterion in the repository.
   - Map each requirement to exact source paths, exact test functions, ADRs, CI evidence and founder-side live evidence.
   - Identify gaps, duplicates, contradictions, missing identifiers, stale documentation and unverified claims.
   - Establish the complete dependency-ordered implementation backlog. No requirement is silently dropped.

2. **Phase 1 — Architecture and security**
   - ADR-0032 selects one signed Quantum-AI application bundle with the existing dashboard in WKWebView, a narrow code-signature-authenticated XPC broker, and macOS 15+ App Group SIP for sensitive local data. This is an implementation direction, not proof of completion.
   - Production GET/POST routes now fail closed unless a one-use Ed25519 proof from the XPC broker verifies; proofs bind method, raw path/query and body, and the broker rotates its key at each dashboard session. The existing dashboard UI now calls APIs through the WKWebView native bridge; the host starts the backend from within the signed app bundle and fails closed on child failure. Direct loopback HTTP denial is covered by a real HTTP test. This closes the HTTP authorization bypass in the branch, not the whole Phase 1 gate.
   - Reconcile architecture and ADR conflicts without weakening accepted constraints.
   - ADR-0029 founder decision (2026-12-19): YES — malicious processes running under the same macOS user are inside the threat model. The work branch now contains the one-bundle build script/workflow, embedded XPC service packaging, XPC peer signing and per-request proof enforcement, broker Keychain methods/helper adapter, and App Group migration code. Remaining gates are production signing and the founder's authorized App Group entitlement, actual macOS SIP denial and Keychain process-chain acceptance, Docker boundary review, crash/restart/upgrade recovery and founder-Mac adversarial acceptance.
   - Verify trust boundaries, identity, delegation, consent, tenant/data isolation, secrets, privacy, auditability, prompt-injection resistance, threat model and security findings.
   - Resolve remaining security work with evidence. CodeQL issue #110 is CLOSED after alert-level triage; CodeQL is disabled at founder direction, and issue #119 (production same-user caller isolation) is the active Phase 1 blocker.
   - Record any external platform/policy constraint explicitly; never bypass it.

3. **Phase 2 — Core integrations**
   - Implement and validate Google Calendar, approved Google identity/OAuth, Hostinger and optional Gmail read-only integrations, mailbox monitoring, event discovery, dashboard configuration, context ingestion and local operational monitoring.
   - Preserve read-only/no-outbound/no-calendar-mutation boundaries and per-event founder delegation.

4. **Phase 3 — Meeting runtime**
   - Implement and validate the meeting lifecycle: exact event resolution, authenticated platform adapter, lobby/host controls, participant roster, join/reconnect/leave, disclosure/consent, audio capture/output, streaming transcription, speaker attribution and safe stop.
   - Test the real configured runtime; mocks and healthy containers alone do not prove live meeting capability.

5. **Phase 4 — Intelligence and conversation**
   - Implement the authorized reasoning path, meeting playbooks, adaptive discovery, grounded responses, turn management, barge-in, speech, founder-presence detection, handover and bounded business authority.
   - The intended ChatGPT Go route must be officially eligible and explicitly authorized for this app and use. No API billing, alternate/local model, unofficial endpoint, cookie reuse or inference proxy. If authorization is unavailable, record the dependency as BLOCKED; do not fake completion or silently substitute a model.

6. **Phase 5 — Reports and governance**
   - Complete evidence normalization, fact/assertion/decision/request/commitment separation, founder review/correction, private report generation/export, audit ledger, retention/deletion, provenance, client-safe redaction and governance documentation.
   - No automatic external report sharing or outbound communication.

7. **Phase 6 — Full acceptance**
   - Run exact-head Foundation/Vexa/CodeQL and all prescribed static, unit, contract, integration, adversarial and regression tests.
   - Complete founder-Mac acceptance for integrations, identity, consent, live meeting lifecycle, audio audibility/latency/echo/barge-in, transcript, speech/reasoning authorization, handover, remote leave, private report, zero-cost operation and failure recovery.
   - Verify all mandatory release gates on the exact deployment configuration; resolve severity-1/2 security/privacy issues; record evidence and obtain explicit founder pilot approval.

## Founder deployment and security decisions — 2026-12-19

- ADR-0029 decision: **YES**. Malicious processes under the same macOS user account are in scope. The current branch implements the native request-proof boundary, single-bundle host/XPC package, Keychain broker path and App Group migration code. Production signing/entitlement, actual SIP denial, Keychain ACL, Docker boundary and founder-Mac adversarial acceptance are still pending; issue #119 remains the Phase 1 exit blocker.
- **Selected macOS isolation direction (ADR-0032):** one Quantum-AI app bundle with the existing dashboard in WKWebView, embedded XPC broker, and macOS 15+ App Group System Integrity Protection for sensitive files. The current branch includes the build/packaging and copy-and-verify migration code; production entitlement/signing, outside-group denial prompt, actual Keychain/XPC and founder-Mac acceptance remain pending. Do not treat ad-hoc CI as production or App Group validation. 
- Immediate operating target: local-first on the founder's Mac. The founder requested a persistent Docker-based local runtime where containerization is appropriate; retain macOS-native host services for Keychain and host-device capabilities until a secure broker boundary is implemented. Docker packaging alone is not a security boundary for same-user host processes.
- Dashboard requirement: the browser dashboard is the single primary control surface. The eventual mobile experience is the responsive web dashboard in the phone browser; no separate native phone app is required.
- Remote-access requirement is future work (issue #120). Do not bind the current local dashboard to `0.0.0.0`, publish its raw port, or start a tunnel until local caller isolation, remote identity validation, origin-side token validation, command authorization and audit controls are designed and accepted.
- Cloudflare Tunnel + Access is a candidate for secure browser access to a Mac-hosted local service; it is not the same as deploying the application into Cloudflare Containers. A future cloud-hosted control plane must be separated from the Mac-resident execution agent where Keychain/local-device access is required.
- No change to current product authority is implied: exact-event delegation, explicit consent, CAPTURE_ONLY, no automatic email/Calendar mutation, no unapproved model/inference and no false claim of live Vexa/Meet join remain binding.

## Execution governance

- Execute phases strictly in order, resuming from the first incomplete dependency. Work may be parallelized within a phase only when dependencies and the single-checkout Git rule permit it.
- A requirement is complete only with implementation, exact positive and negative test evidence, documentation/status updates, and live evidence where the requirement needs a real provider, account, device or meeting.
- Keep statuses truthful: DESIGNED, IMPLEMENTED, UNIT-TESTED, INTEGRATION-TESTED, END-TO-END-VERIFIED or PILOT-APPROVED.
- Preserve the founder's ₹0 incremental-spend limit, existing local data, one canonical checkout, transparent AI identity, explicit per-event delegation, consent, and no automatic outbound mail or Calendar mutations.
- Never bypass Google/browser/platform security, misrepresent identity, use an unauthorized model, or claim an external blocker is solved by a mock or CI pass.
- Do not merge to main or deploy without the founder's explicit instruction and the required reviewed exact-head gates.

---

## 0.9 Dashboard integration configuration — CODE IMPLEMENTED / CI + MAC ACCEPTANCE PENDING (2026-12-18)

- Add dashboard-first Integrations control surface for Hostinger and the approved Google Calendar identity.
- Hostinger: validate form input, save mailbox/password in Keychain, perform actual read-only IMAPS sync, and show connection/backfill/failure status.
- Google: launch state/PKCE OAuth from the loopback dashboard, verify the pinned account and read-only scopes, store OAuth record in Keychain, and perform Calendar sync.
- The status route returns no secrets. Disconnect deletes only local app credentials, not remote provider grants.
- Secrets are intentionally not persisted in .env; non-secret environment overrides remain supported. See ADR-0027.
- Targeted regression tests added. Exact-head CI and Mac/live-provider acceptance remain pending.

## 0.8 Dashboard activity and task-state truthfulness — CODE COMMITTED / EXACT-HEAD CI PENDING (2026-12-18)

- Read the existing privacy-minimized hash-chained audit ledger through a bounded read API that verifies the complete chain before exposing recent event type/time/reason only.
- Exposed audit integrity state in the local dashboard; symlink/shared/wrong-owner files are not read and corrupt ledgers do not produce an apparently healthy feed.
- Separated Calendar history (scheduled end time elapsed) from real completed meeting operations (`MeetingRegistry.status='completed'`). Dashboard task counts now derive from actual meeting registry and attendance-intent states.
- Added Overview panels for the actual meeting-operation queue and verified audit activity; no generic AI task executor or external action capability is claimed.
- Added ledger and dashboard regression tests. Exact-head CI and founder-Mac acceptance remain pending.

## 0.7 Exact-head validation — Foundation PASS / Vexa validation IN PROGRESS (2026-12-18)

- PR #107 branch head `df8033a2eb8438db68343a546ecd36437bc882a8`.
- Foundation run #874 (`50281632532`) passed on the exact head: JSON contracts, dependency install, macOS bootstrap checks, **454 deterministic tests**, and required context validation.
- GitGuardian found no secrets on the same head.
- Vexa run #417 (`50281632460`): script checks, prohibited-behavior checks, pinned module tests/builds, and patched bot worker image build passed. Runtime image build/inspection, spawned-workload local-STT network proof and storage contract are still pending.
- Do not merge while Vexa required checks are incomplete. CI does not replace founder-Mac live Hostinger, Calendar or meeting acceptance.

## 0.6 Phase 2 Hostinger backfill operability — CODE COMMITTED / EXACT-HEAD CI PENDING (2026-12-18)

- Defect: bounded scan_once could leave a large Inbox/Sent backfill with backlog=true, while dashboard refresh and monitor once only executed one pass.
- Change: cursor-resumable scan_until_caught_up with 1–25 bounded passes, cumulative counters, UIDVALIDITY-aware cursor progress detection and a no-progress stop.
- Dashboard: up to 3 passes and explicit partial status/instruction when backlog remains. CLI: monitor once up to 5 passes; mail catch-up --max-scans N up to 25 passes.
- Tests added for resumed cursor scans, no-progress handling, maximum limits, dashboard partial-state visibility and CLI exit status.
- Live Hostinger catch-up and Google Calendar sync remain founder-Mac acceptance items; no live result is inferred from code or CI.

# Quantum-AI Master Delivery Roadmap

## 0.3 Exact-head Foundation verification — PASS / Vexa validation pending (2026-12-18)

- Exact branch head: `3b3a1171847f6bafc06b09bc4d397ffb9fef558d`.
- Foundation validation run #803 (`50211394558`) passed: JSON contracts, dependencies, 426 deterministic tests and mandatory context validation.
- The earlier Foundation failure on `9b26e94` and follow-up failure on `cf70903` were corrected: report correction errors now use ReportExportError; original evidence limitation wording is retained; LaunchAgent test supplies an executable fake launchctl in the temporary PATH.
- Vexa validation run #347 (`50211394692`) is still running. Do not mark Phase 1 CI complete until it returns.
- Live Mac Hostinger/Calendar and launchctl checks remain PENDING. Live authenticated Meet joining remains BLOCKED by the previously documented Google automated-browser rejection.



## 0.4 Exact-head Foundation verification — PASS (2026-12-18)

- Current code/test head: `956798f11a4c5b8965aa5bd656d2115ed311a562`.
- Foundation run `50212355387` passed: 435 deterministic tests, JSON contracts and mandatory context-file validation.
- The new report correction CLI is tested for source immutability, exact reference, owner-only source/output, symlink refusal, no-overwrite and founder review history.
- FR-36 capture negative coverage asserts CAPTURE_ONLY, no inference, no approved speech/media route, no TTS/enqueue and no empty report.
- Phase 2 contract tests assert metadata-only durable mailbox index and read-only Calendar GET sync.
- Vexa authenticated Compose run `50212355923` remains in progress. Phase 1 is not CI-closed until its image build and spawned local-STT network proof complete.
- Phase 0 remains IN PROGRESS for exhaustive line-level requirement crosswalk and identifier integrity (FR-28–FR-30 reserved; FR-42–FR-48 section-qualified); green CI does not exit the phase.
- Founder-side live Mac/Hostinger/Google and consented Meet acceptance remain separate requirements.


## 0.2 Phase 0 requirement remediation — CODE COMMITTED / EXACT-HEAD CI PENDING (2026-12-18)

- FR-11: added `EvidenceKind` taxonomy (fact, participant assertion, hypothesis, inference, request, decision, commitment, open question). Raw transcript material is conservatively classified as participant assertion with evidence reference, speaker and confidence. No decision/commitment is inferred.
- FR-19: added immutable founder correction operations requiring one unique evidence reference and a founder note. Corrections append history and derive decision/open-question projections. The `quantum-ai report correct` CLI workflow is implemented; dashboard editing remains a separate UX item.
- FR-20: added CLI parser regression tests that reject mail send/reply/forward/invite and Calendar create/update/delete/invite command surfaces.
- FR-36: added capture/report and prohibited-command regression coverage. Full explicit no-model/no-speech/no-send call-graph spies remain a Phase 0 gap.
- FR-51: added deterministic LaunchAgent installer tests for RunAtLoad + 3600-second monitor, loopback dashboard plist, owner-only modes, PATH guard and refusal to overwrite existing LaunchAgents. Mac launchctl/login/sleep-wake acceptance remains pending.
- Added `tests/test_monitor_launch_agent.py` and `tests/test_cli_side_effects.py`; report/evidence coverage updated in `tests/test_evidence_report.py`, `tests/test_report.py`, `tests/test_report_export.py`.
- Installer additionally rejects a non-absolute executable path before writing plists.
- Exact-head CI is pending. These repository edits are not marked PASS until Foundation validation runs on the exact current branch SHA.
- Phase 0 remains IN PROGRESS: source-line-level traceability, exhaustive positive/negative tests, duplicated FR-42–FR-48 controlled context remediation and reserved FR-28–FR-30 disposition remain open.

## 0.1 Google CLI vault-backed sync defect — CODE COMMITTED / CI PENDING (2026-12-18)

- Phase: Phase 2 (Google Calendar integration); this targeted defect fix does not close Phase 0 traceability.
- Requirement: FR-41 (read-only Calendar sync using the approved connected identity).
- Defect: `google calendar-sync` and `google resolve` demanded OAuth client ID/secret environment variables again after `google auth-login` had stored them in the OS credential vault.
- Change: both commands now construct the provider with `GoogleTokenProvider.from_vault()`; regression tests cover both paths with empty shell credential variables.
- Commits: `432206b4a14669c211e529a59fe47390ec4fec6f` (implementation), `e5442a54c5f76f401c69202a8a36c09409f76732` (tests).
- Evidence: GitHub Actions exact-head run lookup returned no runs for the test commit at update time. CI and live Google account sync remain PENDING.
- Next dependency remains Phase 0: resolve FR-11, FR-19, FR-20, FR-36 and FR-51 coverage gaps and complete test-name/source-line traceability.




Status: ACTIVE — mandatory execution control
Owner: Project engineering
Last updated: 2026-12-14
Source of truth: this roadmap plus the normative product requirements, blueprint, ADRs and quality gates listed below.

## 0. Latest exact-head validation note — 2026-12-18

- PR #106 exact head `e6f5f59c347600c519a69656aca3b7a90dad7354` failed Foundation validation run #768 because a test-file syntax error prevented importing `tests/test_dashboard.py` (line 434). The implementation test assertions did not execute. A follow-up commit corrects the malformed line continuation; exact-head CI must be rerun before any status upgrade.

## 1. Mandatory project execution rule

This roadmap is the required entry point for every implementation, bug-fix, integration, documentation, testing, release or operational task in Quantum-AI.

Before starting any task:
1. Read this roadmap from the beginning and identify the first incomplete dependency.
2. Read the exact applicable requirement(s) in `docs/PRODUCT_REQUIREMENTS.md`, architecture document, blueprint, ADR, integration guide and quality gate.
3. Record the phase, requirement IDs, dependencies, expected evidence and scope of the change.
4. Preserve all non-negotiable constraints and existing local data.
5. Implement the smallest complete change that satisfies the source requirement.
6. Run focused tests, relevant full validation and `git diff --check` where applicable.
7. Update this roadmap and every affected existing status, integration, architecture, runbook or quality-gate document in the same change set.
8. Record exact test commands/results, commit SHA, PR/CI references and remaining live-acceptance evidence. Never claim a check passed unless its output exists.
9. Mark a requirement accepted only when its defined acceptance evidence exists. Code, mocks, synthetic tests and green CI do not prove live platform/hardware acceptance.
10. End each task by stating the next incomplete dependency. The next session resumes here; do not restart discovery or skip phases.

No task is considered complete until the corresponding documentation updates are included in the same PR/change set. Documentation-only changes must not change implementation status or imply runtime acceptance.

## 2. Product objective and release boundary

Quantum-AI is the founder-controlled business meeting and operations assistant described by `docs/PRODUCT_REQUIREMENTS.md`. It integrates approved mail and Calendar context, meeting discovery/delegation, authenticated meeting capture, transcript evidence, founder-review reports, operational dashboard and controlled handover.

Current release boundary is CAPTURE_ONLY. The system may join only an exact founder-delegated meeting after identity, access, disclosure, consent, deployment, storage, local STT and cost gates pass. It may capture/transcribe and produce a private founder-review report. It must not trigger participant-facing model inference or speech, make commitments, send email, mutate Calendar, invite participants or autonomously perform external actions.

The approved operating constraints remain authoritative in the PRD, ADRs and PROJECT_STATUS: ₹0 incremental spend; no paid APIs/services, VPS, hosted transcription, extra/local model or auto-charge; no guest fallback; no stealth/fingerprint spoofing or permission bypass; manual host admission; explicit participant consent; preserve existing databases, Docker volumes, model assets and local data; preserve the Paragonel $1B Goal automation.

## 3. Normative source documents

- `docs/PRODUCT_REQUIREMENTS.md` — functional and non-functional requirements; normative requirement IDs.
- `docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md` — authenticated Vexa architecture and deployment contract.
- `docs/PROJECT_STATUS.md` — implementation and evidence ledger.
- `docs/implementation/REMAINING_INTEGRATIONS.md` — outstanding live integrations and release gates.
- `docs/testing/QUALITY_GATES.md` — mandatory tests and release criteria.
- `docs/FOUNDER_SETUP_RUNBOOK.md` — founder-operated setup and live acceptance steps.
- `docs/architecture/MEETING_RUNTIME.md` — meeting runtime lifecycle.
- `docs/adr/ADR-0023-dual-mailbox-calendar-authenticated-identity.md` — identity and mailbox/Calendar boundaries.
- `docs/adr/ADR-0024-hourly-mail-monitoring-dashboard-and-attendance-modes.md` — monitoring and attendance intent.
- `docs/adr/ADR-0025-authenticated-vexa-join-compliance-gate.md` — authenticated join constraints.
- `docs/knowledge/DECISION_LOG.md` — durable decisions.

If this roadmap conflicts with a normative requirement or accepted ADR, stop and resolve the conflict in the source documents before implementation. Do not silently weaken a requirement.

## 4. Phase-by-phase delivery plan

Statuses use the vocabulary in QUALITY_GATES. Initial status reflects the repository evidence recorded on 2026-12-14; live gates remain pending unless the repository contains explicit founder-side evidence.

### Phase 0 — Release baseline and traceability
Status: IN PROGRESS
Scope:
- Verify current `main`, merged PR #62 commit `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`, and current PR/CI state.
- Reconcile stale/conflicting historical status entries; retain history but label superseded states clearly.
- Verify PR #53 transcript hardening and all later merged work against exact commits and required checks.
- Verify issue references #58–#61 and founder live acceptance #27.
- Map every PRD requirement to implementation path, test(s), phase, dependency and acceptance evidence.
- Separate CODE, CI, integration, live Mac, security/operations and founder-approval status.
Exit evidence:
- One exact release baseline and current CI evidence.
- Requirement traceability matrix with no unowned/unmapped requirement.
- Status documents agree and historical records are clearly marked.
Next dependency: complete exact source line ranges for every referenced positive/negative test; resolve or formally disposition the explicit FR-11, FR-19, FR-20, FR-36 and FR-51 coverage gaps; reconcile issue references #58–#61 and founder live acceptance #27. The first-pass crosswalk does not satisfy Phase 0 exit.

### Phase 1 — Authenticated Vexa Compose deployment
Status: CODE + CI IMPLEMENTED / LIVE ACCEPTANCE PENDING
Scope:
- Use pinned, reviewed Vexa v0.12.28 Compose; Lite is not authenticated-capable.
- Preserve existing Lite containers, volumes, databases and Whisper service; do not migrate or delete.
- Configure dedicated userdata storage credentials scoped to the approved userdata prefix.
- Prove own-prefix read/write and denial to recordings and all other prefixes; never give bot root/admin credentials.
- Provision browser profile through the human-operated login flow in a dedicated profile.
- Bind same-context Google OIDC subject and verified email to signed receipt; verify Keychain HMAC, freshness, current OAuth identity and pinned profile generation.
- Verify profile restore and clean-teardown write-back; surface failures as terminal.
- Verify ordinary transparent browser automation and actual built worker image; no stealth, spoofing, fake media, permission bypass or guest fallback.
- Verify Compose health, Vexa API auth and local Whisper reachability from spawned bot.
Exit evidence:
- Founder-run authenticated preflight passes on exact Mac configuration.
- Storage isolation, identity receipt, generation, restore/write-back and worker image evidence recorded.
- Any failed gate blocks bot creation.
Dependencies: Phase 0 baseline; founder-operated local credentials and Google login.
Code/CI update — 2026-12-14:
- PR #63 merged to main as `5b741511ff98054ade8bbf460add884cb9c660f9`.
- Reconciled against main after PR #64/#65; current PR head had zero commits behind main.
- Foundation run #49333002349 and Vexa authenticated Compose run #49333002222 both passed on exact PR head `29b4a7876a137390d3be6e71dc1859f8b7490141`.
- CI built the patched Vexa bot worker and runtime images and exercised a real spawned workload reaching an HTTP STT endpoint over two isolated Docker networks.
- Added a dedicated `quantum-ai-stt` network contract and hardened the reversible Whisper helper to attach only to that dedicated network while preserving `vexa-lite-net`.
- These results establish code/CI evidence only. They do not prove the founder's Mac configuration, real Whisper container attachment, authenticated Google identity restore/write-back, Google admission, consent, transcript delivery or report generation.
Next dependency: founder-run provisioning and authenticated preflight on the Mac, followed by the short consented internal Meet acceptance. Phase 0 governance exit remains separately open.

## 0.5 Phase 2–6 current acceptance boundary (2026-12-18)

- Phase 2 code/contract coverage includes Hostinger Inbox/Sent read-only scanning, bounded UID/UIDVALIDITY backfill/resume, metadata-only persistent index, Calendar GET-only sync, sync-token recovery, exact occurrence/attendance-intent invalidation, and tested hourly LaunchAgent plist generation. **Live Hostinger IMAPS backfill, live Google OAuth/Calendar sync, macOS launchctl bootstrap and sleep/wake catch-up are not verified.**
- Phase 3 code covers exact event delegation, approved Google identity receipts, manual-host-admission boundary, disclosure/consent state, refusal/withdrawal/stop/purge and CAPTURE_ONLY. **A live consenting meeting has not passed.** Vexa browser-profile provisioning/live join is blocked after Google's explicit automated-browser rejection; no evasion is permitted.
- Phase 4 post-meeting Meet REST transcript artifact import and founder-report generation are implemented. The API is organizer-scoped; invitee-only meetings are not guaranteed. **This is not live Vexa audio capture.** Actual Google transcript artifact availability on the founder's account and real report acceptance remain pending.
- Phase 5 has local PCM/VAD/AEC/audio-host primitives and unit/contract tests. **No physical microphone/speaker/loopback, Meet audibility, echo, latency, barge-in or founder handover acceptance is claimed.** CAPTURE_ONLY remains silent.
- Phase 6 includes keychain storage, redaction, metadata-only local audit, private/non-overwriting reports, prompt-injection boundaries and regression tests. **Full cross-client isolation, network-egress inventory/capture, retention/deletion across cache/backup, crash/restart, CPU/RAM/disk and zero-cost operational acceptance remain pending.**
- Client pilot remains BLOCKED. No single CI suite can replace the live Mac/provider/participant-consent gates above.

### Phase 2 — Mail, Calendar, monitoring and meeting discovery
Status: CODE + FOUNDATION CI VERIFIED / LIVE HOSTINGER + GOOGLE ACCOUNT ACCEPTANCE PENDING
Scope:
- Validate Hostinger Inbox and server-identified Sent read-only IMAPS monitoring, folder discovery, UID/UIDVALIDITY, backfill, hourly cursor and retry behavior.
- Validate approved Google identity, read-only Calendar sync, OAuth refresh/revocation, recurrence, timezones and exact Meet event resolution.
- Validate attachment/PDF/DOCX/ICS extraction and on-demand BODY.PEEK retrieval without storing message bodies in metadata index.
- Validate local hourly monitor/LaunchAgent and dashboard pagination, search, agenda, health/backlog and exact mail/Calendar reconciliation.
- Validate attendance-intent queue and statuses; mail-only invitations never prove Meet access.
- Preserve no outbound mail, no meeting creation/invites, and no Calendar mutation.
Exit evidence:
- Live mailbox and Calendar tests on founder-approved accounts.
- Correct deduplication, cursor recovery, event identity and dashboard evidence.
- Mail-only/ambiguous/unaccepted access remains blocked.
Dependencies: Phase 0; founder-side account configuration.
Next dependency: complete real mailbox and Calendar integration checks.

### Phase 3 — Delegation, access, disclosure and consent
Status: POLICY + UNIT/CONTRACT TESTS IMPLEMENTED / LIVE MEET ACCEPTANCE BLOCKED
Scope:
- Validate exact founder delegation bound to one meeting/event, URL, platform, occurrence and time window.
- Revalidate source event/invitation before join; reject ambiguous, changed, revoked, expired or wrong-platform events.
- Require exact approved Google identity to be organizer, accepted attendee or independently verified authorized member as specified by PRD.
- Keep host admission manual; do not automate or bypass waiting-room admission.
- Deliver AI disclosure before capture and obtain explicit consent from every participant.
- Test refusal, withdrawal, stop, remote leave and in-memory evidence purge.
- Ensure no bot request occurs before all gates pass.
Exit evidence:
- Real consenting internal meeting demonstrates delegation, manual admission, disclosure and consent.
- Refusal/withdrawal test reliably prevents or terminates capture and purges evidence.
Dependencies: Phases 1 and 2.
Next dependency: run live delegation/consent tests only after authenticated Compose preflight passes.

### Phase 4 — Transcript artifacts, speaker attribution and reports
Status: POST-MEETING ARTIFACT + REPORT CODE/CI VERIFIED / LIVE TRANSCRIPT CAPTURE BLOCKED OR PENDING
Scope:
- Verify real Vexa bot audio delivery to local Whisper and finalized transcript retrieval.
- Verify absolute/relative timestamp handling, timezone correctness, deduplication, completion and audit events.
- Verify no empty report if finalized transcript is absent or remote leave is unconfirmed.
- Treat diarization IDs as unverified clusters; map human identity only with authenticated platform evidence or explicit founder confirmation in a consenting test.
- Expose the read-only Google Meet participant roster (stable participant resource, sanitized platform display label, participant kind and signed-in Google user resource ID when present) to Quantum-AI callers. Do not infer speaker identity from display labels or auto-map diarization clusters.
- Enforce registry-backed identity mapping in transcript evidence; reject free-form speaker-label assignment. Carry verified participant resource and attribution basis into founder reports. The dashboard's verified participant-context field shows only registry-confirmed mappings; a separate live roster panel may show platform display labels but must never present them as speaker identities.
- Implement FR-69–FR-72 participant identity/name propagation and time-aware greeting policy. Reuse the existing explicit speaker attribution registry; never infer identity from display names or voice. Greeting formatting must use the meeting timezone and remain gated behind active consent + FULL_DELEGATION. CAPTURE_ONLY remains silent.
- Verify evidence-linked report claims, uncertainty labels, owners/dates, consent metadata and privacy classification.
- Verify private atomic DOCX/PDF export, file permissions, retention and deletion.
Exit evidence:
- One real internal meeting yields finalized transcript, confirmed remote leave and a non-empty evidence-backed private report.
- Unknown speakers remain explicitly unverified.
Dependencies: Phases 1 and 3.
Next dependency: prove the complete real capture-to-report path.

Code update — 2026-12-15:
- PR #73 merged `6cb2ab25ecb8f65cf2d2c15e03042dc10a485785`: verified participant provenance now appears in DOCX/PDF, and imported JSON cannot self-assert it. Foundation #606 and post-merge #607 passed.
- PR #76 merged `0d2af1d6165b267bd63d3fa63bafc9687212a49d`: approved read-only Meet roster is connected to consented capture, identity-bound to the Vexa browser receipt, refreshed approximately every 15 seconds, displayed in the founder terminal and carried separately into private reports. Foundation #614 and post-merge #615 passed.
- Roster API errors are non-fatal and never create guessed identities. No roster-to-diarization auto-mapping, greeting, inference or speech is enabled.
- Live Google OAuth, Meet API availability, actual roster refresh, transcript correlation and client-session acceptance remain PENDING.

### Phase 5 — Mac audio, interruption and founder handover
Status: AUDIO/DSP PRIMITIVES + UNIT TESTS IMPLEMENTED / PHYSICAL HARDWARE ACCEPTANCE PENDING
Scope:
- Verify macOS microphone/speaker permissions and selected input/output devices.
- Verify virtual loopback and actual Meet audibility with a second consenting participant.
- Measure echo, latency, clock alignment and acoustic quality.
- Verify interruption/barge-in cancellation and immediate stop behavior.
- Verify founder arrival using authenticated participant/session evidence and transfer of control; no identity inference from display name.
- Keep AI speech disabled in the current CAPTURE_ONLY release. Hardware validation does not authorize participant-triggered inference or speech.
Exit evidence:
- Physical Mac + Meet test records audibility, echo, latency, interruption, stop and handover outcomes.
Dependencies: Phase 3; audio route configuration.
Next dependency: perform real hardware validation after capture-only live acceptance is stable.

### Phase 6 — Security, resilience, privacy and cost
Status: CODE CONTROLS + ADVERSARIAL TESTS PARTIAL / FULL OPERATIONAL ACCEPTANCE PENDING
Scope:
- Test credential isolation, secret redaction, OAuth expiry/revocation and identity/profile mismatch.
- Test prompt injection and untrusted instructions in email, PDFs, calendar content and transcripts.
- Test cross-client data isolation, unauthorized tool/action escalation and sensitive-data requests.
- Verify append-only audit integrity and document its local tamper limitations.
- Test network/storage/service failures, crash/restart, duplicate events, concurrency conflict and safe shutdown.
- Verify retention/deletion across primary records, indexes, caches and backup expiry.
- Record CPU, memory, disk, network egress, provider destinations and incremental spend.
- Confirm no paid services, hosted transcription, VPS, extra model, auto-charge or external side effects.
Exit evidence:
- All critical adversarial and operational tests pass.
- No unresolved severity-1/2 privacy/security defect.
- Reproducible backup, rollback, cleanup and resource/cost evidence.
Dependencies: Phases 1–5.
Next dependency: complete failure-path and operational evidence before pilot approval.

### Phase 7 — Internal pilot, release decision and controlled client pilot
Status: BLOCKED / NOT APPROVED
Scope:
- Run an internal, pre-existing meeting with consenting participants; do not use a client meeting as the first test.
- Verify Google OAuth/conference discovery, manual host admission, disclosure, consent, exact delegated join, finalized transcript, safe leave, private report and deletion.
- Record exact commit, commands/output, macOS version, device names, Vexa release, approved account, consent outcomes, latency/echo, resource use, report path/permissions and failures. Redact secrets and personal data.
- Resolve all critical defects and re-run affected gates.
- Obtain explicit founder approval for a limited CAPTURE_ONLY client pilot.
Exit evidence:
- All critical acceptance gates pass on exact deployment and founder signs off.
- If any external capability remains blocked, client pilot remains blocked.
Dependencies: Phases 0–6.
Next dependency: only start internal pilot after all prior critical gates pass.

## 5. Deferred capability — autonomous conversational employee

Participant-triggered ChatGPT Go inference and participant-facing autonomous speech are NOT part of the current permitted release. The repository's SIWC terms analysis prohibits another participant's activity from triggering requests to the founder's plan. Do not proxy, batch, relabel, use another model or API billing as a workaround. A future conversational employee requires a separately reviewed and compliant provider/authorization architecture, updated requirements, threat model, ADR, tests and explicit founder approval. Until then the product remains CAPTURE_ONLY and founder-reviewed.

## 6. Requirement tracking template

For every PRD requirement, maintain:
| Field | Required value |
|---|---|
| Requirement ID | Exact FR/NFR/ADR reference |
| Requirement text | Faithful summary; do not weaken source |
| Phase | 0–7 or deferred |
| Implementation | Exact file/module/PR/commit |
| Automated tests | Exact test names/commands |
| CI evidence | Workflow/run and exact commit |
| Live evidence | Exact environment and founder-supplied result, or PENDING |
| Status | NOT STARTED / IN PROGRESS / BLOCKED / CODE COMPLETE / CI PASS / LIVE ACCEPTANCE PENDING / ACCEPTED |
| Blocker/dependency | Explicit and actionable |
| Last updated | Date and change reference |

## 7. Change control and session handoff

- Every task starts by reading this file and relevant source requirements.
- Every completed slice updates this file and affected existing docs in the same change.
- Do not mark a whole phase complete when only one requirement passed.
- Do not overwrite local user changes, secrets, .env files, browser profiles, databases, Docker volumes or unrelated branches.
- Do not execute destructive Docker/Git/database operations without explicit authorization.
- Preserve the existing Paragonel $1B Goal automation.
- When evidence is unavailable, mark PENDING/BLOCKED; never infer success.
- At the end of each task, append a dated progress entry with scope, changed files, tests and outcomes, commit/PR/CI references, outstanding items and the next exact step.

## 8. Progress log

### 2026-12-14 — Roadmap governance established
- Created the mandatory phase-based delivery control document.
- Based initial phase states on the repository's existing PROJECT_STATUS and REMAINING_INTEGRATIONS evidence; no runtime acceptance is newly claimed.
- Pending: PRD FR-by-FR traceability audit and repository-wide reconciliation against exact current main.

### 2026-12-14 — Phase 0 CI baseline: remove wall-clock-dependent dashboard fixture
- PR #64 Foundation validation run #49301283990 failed in the existing deterministic suite: 319/320 passed; `test_snapshot_separates_inbox_sent_and_uses_calendar_as_schedule` expected one upcoming meeting but its fixed 2026-12-14 10:00 Asia/Kolkata fixture was already in the past when CI ran.
- Updated the fixture to derive a future timestamp at test runtime in Asia/Kolkata. Production dashboard behavior is unchanged.
- Foundation validation run #49306196711 (run 553) passed on the final PR head; all six steps passed, including deterministic core tests and mandatory context-file validation.
- PR #64 merged to `main` as `47407cbe1a950f0cf2c7352863fa9d75c2470ca3`.
- Next: continue the Phase 0 PRD requirement-to-code/test/evidence matrix and reconcile current-main PR/issue history.

### 2026-12-14 — Phase 0 initial PRD traceability audit
- Read the full current PRD, roadmap, authenticated Vexa blueprint, ADR-0023/0024/0025, meeting runtime, founder runbook, quality gates and integration ledger before the audit.
- Added `docs/requirements/TRACEABILITY_MATRIX.md` mapping FR-01–FR-27, FR-31–FR-68 and unnumbered NFRs to capability groups, repository evidence, CI evidence and remaining live acceptance.
- Audit found PRD identifier collisions: FR-42–FR-48 are reused with different meanings in the authenticated Vexa section; FR-28–FR-30 are absent. NFRs have no stable IDs. Do not silently renumber; a controlled PRD revision/decision is required.
- PR #65 reconciliation CI run #49306574432 (run 555) passed all six steps, including deterministic core tests and mandatory context-file validation. PR #65 merge is still pending.
- Phase 0 remains IN PROGRESS: matrix is grouped, not yet test-function/source-line granular; issue #58–#61 stale history needs current-status addenda; ID remediation needs explicit decision.
- Next: reconcile issues #58–#61; then expand exact module/test mapping and prepare a controlled PRD ID normalization change.

### 2026-12-14 — Phase 0 source-path mapping and issue reconciliation
- Expanded `docs/requirements/TRACEABILITY_MATRIX.md` with verified current-main implementation/documentation paths and the exact confirmed dashboard regression test name. This is still not a complete test-function/line-level map.
- Appended current-status corrections to issues #58–#61: PR #62 merged as `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`; post-merge Foundation #49105705625 and dedicated Vexa workflow #49105705680 passed. Live Mac/Meet acceptance remains pending.
- PRD identifier integrity note now records duplicate FR-42–FR-48, missing FR-28–FR-30 and unnumbered NFRs; no silent renumbering.
- PR #65 run #49306574432 (run 555) passed on its earlier docs head. A fresh Foundation run #49307501815 (run 557) was in progress before the latest matrix updates; exact final-head CI must be checked before merge.
- Phase 0 remains IN PROGRESS. Next: enumerate exact test function names/negative cases from current main, then prepare controlled FR identifier normalization and update all cross-references.

### 2026-12-14 — Phase 0 test-function inventory
- Expanded `docs/requirements/TRACEABILITY_MATRIX.md` with exact test function names from current-main suites: Calendar, mail/IMAP, transcript, capture, consent/supervisor, authenticated Vexa identity, audio/DSP, report, policy, audit and dashboard.
- Core positive/negative test names are now mapped by requirement group; exhaustive per-requirement coverage and source line ranges remain open. This is not yet Phase 0 exit.
- Issues #58–#61 have current-status addenda with PR #62 merge SHA and both successful post-merge workflows; historical stale Draft notes remain preserved and superseded.
- Next: normalize duplicate PRD identifiers and address missing FR-28–FR-30 via a controlled source change, then update all cross-references and re-run CI.


### 2026-12-15 — PRD identifier audit and participant-intelligence additions
- Preserved legacy functional requirement numbers and added mandatory section-qualified labels for the duplicate FR-42–FR-48 definitions (ADR-0023 vs ADR-0025).
- Recorded FR-28–FR-30 as unassigned gaps rather than inventing requirements.
- Indexed every current functional requirement FR-01–FR-72 in the traceability matrix, explicitly marking reserved gaps and deferred conversational capabilities.
- Added participant intelligence scope from PR #67 and roster exposure from PR #68 to the Phase 4 workstream.
- This is an initial ID/inventory repair; exhaustive per-requirement source-line and positive/negative test mapping remains open. No Phase 0 exit or live acceptance is claimed.

 
### 2026-12-15 — Current-main evidence reconciliation
- PR #67 merged as `b4ecce772eda4cdcd50f90bbc37892641c47c866`; Foundation PR run #589 and post-merge run #590 passed.
- PR #68 merged as `639bb5b76f478809b4d80daa89560813372e9633`; Foundation PR run #592 (333 tests) and post-merge run #593 passed.
- PR #69 merged as `a3f0f601bf2f4a7bdd52cca0129805965c8b50f2`; Foundation PR run #596 and post-merge run #597 passed.
- Phase 0 remains IN PROGRESS: FR inventory and section-qualified duplicate IDs are repaired, but exhaustive one-requirement-to-source/test/positive-negative/live-evidence mapping remains incomplete. Legacy status text that marks #67/#68 unmerged is historical and superseded by the current status baseline.
- No founder Mac, Docker, database, report, Google profile or mailbox state was changed.


## FR-70 report-export provenance correction — 2026-12-15
- DOCX/PDF export now renders the `MeetingReport.participant_context` collection through the shared section builder, matching Markdown output. Each row retains display label, participant resource reference and attribution basis.
- The JSON export importer deliberately does not accept a caller-supplied `participant_context` field: imported JSON cannot self-assert verified identity provenance. Verified context must originate from the consent-gated evidence pipeline and trusted speaker registry.
- Added a regression test for the shared DOCX/PDF section data. CI pending; no live transcript or client acceptance is implied.


### Local report library — client-demo usability slice
- Added a read-only local report metadata index for private DOCX/PDF artifacts in `QUANTUM_REPORTS_DIR` or `~/.local/share/quantum-ai/reports`.
- Dashboard Reports view lists filename, format, size, modified time and local path. The API does not expose report contents, downloads, arbitrary path reads, delete or rename.
- Symlinks, non-report files and group/world-readable files are omitted; listing is bounded to 200.
- CI pending. This feature does not establish capture-to-report correctness or live Mac acceptance.

## Client-demo report destination integration — 2026-12-15
- CLI capture and JSON report export now default to the same private directory indexed by the dashboard: `QUANTUM_REPORTS_DIR` or `~/.local/share/quantum-ai/reports`.
- Default directory creation uses owner-only permissions; an existing directory with group/world permissions or a symlink is rejected rather than silently chmodded or followed.
- Explicit `--output` remains supported. Existing report files are never overwritten; filenames are timestamped and sanitized.
- CI pending. Founder must still verify the actual Mac directory permissions.


## Live Google Meet roster propagation — implementation submitted 2026-12-15
- The capture-only CLI now resolves the active conference through the approved Google OAuth vault and polls the read-only Meet participant API. Initial roster is displayed in the founder terminal and refreshed approximately every 15 seconds while capture continues.
- Roster API failure is non-fatal to transcript capture and disables further roster polling; it never falls back to guessed names.
- Platform display labels and signed-in Google user resource verification are kept separate from diarization speaker identity. No participant is assigned to a transcript speaker automatically.
- The platform roster is carried into the private founder report as a distinct section, explicitly labelled as platform display metadata rather than speaker attribution. Imported JSON cannot self-assert roster provenance.
- CAPTURE_ONLY remains silent. The time-aware greeting helper remains gated; no participant-facing speech or inference is enabled.
- Foundation and authenticated Compose CI pending. No live Google OAuth, Meet roster, Mac capture or client demo acceptance is claimed.

## Phase 0 traceability crosswalk — first pass submitted 2026-12-15
- Added requirement-by-requirement positive/negative automated test references for FR-01–FR-72, explicitly marking reserved IDs and requirements without dedicated tests.
- This is a first-pass audit, not Phase 0 exit: exact source line ranges, exhaustive assertion-level review, historical issue/PR reconciliation and live acceptance evidence remain outstanding.



## Live roster dashboard surface — implementation submitted 2026-12-15
- The capture process publishes only sanitized platform display labels and participant kind to an owner-private ephemeral state file (`~/.local/share/quantum-ai/active-roster.json`, mode 0600 under a 0700 directory). Google user resource IDs and session IDs are not exposed to the dashboard.
- The loopback dashboard polls a dedicated `/api/participant-roster` endpoint every five seconds and renders the live roster separately from verified transcript speaker attribution.
- The state is cleared when capture ends and expires after 45 seconds of missed refresh. The panel explicitly says platform display labels are not proof of who spoke.
- CI pending; live Mac/dashboard and Google OAuth acceptance remain pending.


## Live roster dashboard delivery — 2026-12-15
- PR #80 merged `ec2ef734f836aaf2c6646805f5ad3f072c795f1b`; Foundation #624 and post-merge #625 passed.
- The dashboard now polls `/api/participant-roster` every five seconds and displays the live platform roster separately from speaker attribution. The capture state is owner-private, sanitized, session-cleared and stale-expiring.
- Live Mac dashboard, Google OAuth, actual roster refresh and speaker-to-roster confirmation remain founder acceptance gates.


## Private report retrieval delivery slice — 2026-12-15
- Add a basename-only report download route for owner-private DOCX/PDF artifacts, confined to the configured reports directory.
- Validate file type, containment, regular-file status, no symlink traversal and owner-only permissions; stream attachments with no-store/nosniff headers.
- Add direct Download actions to the dashboard Reports panel. Founder-local access only; no public hosting or automatic email/share delivery.
- CI pending; live generated-report acceptance remains a founder-run gate.


## Founder-confirmed speaker mapping — implementation submitted 2026-12-15
- When a new Vexa diarization cluster first appears during consented CAPTURE_ONLY, the founder terminal presents the current read-only Meet roster and asks for an explicit `YES <number>` confirmation.
- A blank/invalid response leaves the cluster as `Unverified speaker`. No display-name matching, voice inference or automatic roster-to-diarization mapping occurs.
- A founder-confirmed mapping is applied retroactively to earlier retained segments for that cluster so transcript labels and report participant context remain consistent.
- Registry-issued identity proof is required by the evidence pipeline; directly constructed/forged `SpeakerIdentity` objects are rejected.
- CI pending. Live founder confirmation and real Meet acceptance remain pending.


## Private report download origin hardening — 2026-12-15
- Enforce same-origin Fetch Metadata and Origin/Referer checks on the local report download route. Cross-site and browser requests without same-origin context evidence are rejected.
- CI pending; browser compatibility remains a founder-side check.


## Founder-confirmed speaker mapping and private report retrieval — 2026-12-15
- PR #86 merged `7b8b89017052ed37eeaf2435f545a91a5046056b`; Foundation #638 and post-merge #641 passed. New diarization clusters can be mapped only after the founder explicitly types `YES <number>` for a current roster entry. Invalid/blank input remains unverified; confirmed mappings backfill retained transcript segments.
- PR #88 merged `dbdde169b7952c3cb8d56f2996c5b4a0196ecbd6`; Foundation #642 and post-merge #643/#644 passed. Private report downloads now require same-origin request context in addition to path, symlink and file-permission checks.
- These changes do not enable automatic voice recognition, participant-facing speech, inference or TTS. Live founder confirmation, Google Meet roster and browser download acceptance remain pending.


## Client demo readiness — 2026-12-15
- Added docs/CLIENT_DEMO_RUNBOOK.md with the current code path: exact event discovery/approval, Vexa local STT preflight, dashboard startup, consented CAPTURE_ONLY capture, roster display, founder speaker confirmation and private report download.
- The demo is capture/roster/report, not an autonomous talking agent. Live Mac and real Meet acceptance remain pending.


## Phase 5 audio device capability diagnostics — implementation submitted 2026-12-15
- Add non-invasive macOS device enumeration for input/output capabilities and host API, plus a structured candidate loopback check.
- Diagnostics must not open devices or mutate audio routing. Real two-person Google Meet audibility, echo, latency, interruption and cancellation remain live acceptance gates.
- Exact-head CI pending; no hardware acceptance is claimed.


## Remaining release gates — explicit disposition, 2026-12-15

1. **Automatic voice recognition:** no automatic voice-to-person recognition is implemented. Diarization cluster IDs are not people. The existing manual founder confirmation is restricted to the exact signed-in Google identity resource and remains unavailable for client mapping without an independently authenticated correlation source. Do not use voiceprints or display-name matching.
2. **Automatic participant conversation:** blocked. The current approved runtime is CAPTURE_ONLY and must not invoke inference or speak. FULL_DELEGATION requires an independently authorized, terms-compliant inference path; current founder Go plan use is not approved for participant-triggered requests. No alternative model/provider, proxy, batching or spend is allowed under current constraints.
3. **Authenticated Google profile live acceptance:** code/CI is implemented. Mac-side storage prefix isolation, human same-context Google sign-in, OIDC receipt, profile generation, restore/write-back and per-join identity revalidation must be evidenced on the founder's Mac.
4. **Real Meet/transcript acceptance:** code/CI is implemented. Requires a pre-existing internal Meet, explicit disclosure and all-participant consent, manual host admission, finalized Vexa transcript, confirmed remote leave, evidence-linked report and report review.
5. **Mac audio acceptance:** code/unit tests are implemented. Requires physical Mac permission/device check, virtual loopback, actual remote audibility, echo/latency/interruption and stop behavior with a second consenting participant. Device enumeration is not acceptance.

Exit rule: do not relabel any live gate PASS based on mocked tests, CI, synthetic STT smoke, screenshots of a device list or a report generated from synthetic evidence. The client demo remains capture-only until all critical gates and founder approval are recorded.

 
## PR #96 review corrections — 2026-12-15
- Speaker-confirmation provenance now survives roster refreshes using stable participant resource IDs; no display-name or voice inference is introduced.
- Local loopback success now requires correlation with the emitted 440 Hz test tone; unrelated nonzero input is rejected.
- Foundation run #49537020445 (run 685) passed all 367 deterministic tests on `47ddbcefb062334e1af8f238b73cec7b7101b19f`.
- Dedicated authenticated Compose/Vexa validation on the same head remains in progress. Phase 4/5 live acceptance remains pending.

 
## PR #96 final CI reconciliation — 2026-12-15
- Exact PR head `52dcfbfb86950886586b2657fd03560644c9e525` passed Foundation run #686 (367 deterministic tests), dedicated authenticated Compose/Vexa run #239, and GitGuardian.
- The Vexa workflow built/inspected the patched worker and runtime images and proved a DockerBackend-spawned workload retained the primary network, joined the dedicated STT network before start, and reached a disposable local HTTP STT health endpoint.
- This closes the CI/code validation for the Docker runtime image and spawned-bot network implementation slice. It does not close founder-Mac connectivity to the actual Whisper container, real transcription, Google Meet admission, finalized transcript, remote leave, report or audio acceptance.

Founder Mac execution baseline — 2026-12-15:
- Local Git remains untouched: founder-reported HEAD `386a25f29dee4ff40f545e4fc3089ba06cc0567f`; after fetch origin/main `0eafabed4921fd28d6504027b3b9acee784c6f85` (50 commits ahead). Preserve local tracked edit and report files; inspect merge-base/diffs before any fast-forward.
- Authenticated Compose is NOT configured: required BOT_AUTHENTICATED, userdata prefix, endpoint and scoped S3 credentials are blank/missing. Storage-init isolation proof and identity receipt do not exist yet; provisioning and bot creation are blocked.
- Whisper is attached to `vexa-lite-net` and `vexa-v012_vexa`; dedicated `quantum-ai-stt` is absent. Preserve existing memberships until dedicated topology is explicitly configured and validated.
- PR #96 merged. PR #95 remains open pending exact-head CI after latest CLI fixes. PR #92 remains open/non-mergeable against stale base; reconcile independently.
- 7.7 GiB free disk requires Docker image/cache inspection before additional local builds.
- No live Meet, Google identity restore, finalized transcript/report, acoustic audibility or handover is verified by terminal evidence.


## Scheduled report privacy hardening — submitted 2026-12-15
- Scheduled reports now resolve through the same private output helper as direct capture. Explicit report directories are supported while retaining `QUANTUM_REPORTS_DIR` behavior.
- Shared or symlinked directories fail before capture; regression tests cover owner-only directory creation and fail-closed behavior. CI pending.

## Founder acceptance preflight command — implementation submitted 2026-12-15
- Added read-only `quantum-ai acceptance preflight` for authenticated Vexa Compose/Google identity, Whisper network configuration and macOS audio-device enumeration.
- The command distinguishes local configuration checks from unproven spawned-bot connectivity, live Meet admission, finalized transcript/report, and physical Meet audio acceptance. It preserves CAPTURE_ONLY, no voiceprint-based identity recognition and no participant-triggered autonomous conversation under the current authorization boundary.
- The command does not mutate Docker, browser profiles, credentials, networks or audio routing. It returns non-zero while required acceptance gates remain blocked/pending.


## Current PR reconciliation — 2026-12-15
- Scheduled report privacy hardening merged as PR #99 (`3c7f70236fc38cd94a3cedd06d4769fea621cf12`); exact-head Foundation #698 passed and post-merge Foundation #701 passed.
- Founder acceptance preflight code is on a branch based on the post-PR #99 main commit. Fresh exact-head Foundation and Vexa checks are required before merge.
- PR #92 and PR #95 are superseded by their rebased replacements; do not merge stale branches.

- Acceptance preflight readiness is scoped to local CAPTURE_ONLY prerequisites. The CLI returns success only when authenticated Compose/Google identity, dedicated Whisper network configuration and audio enumeration all pass. Manual Meet admission, consent, finalized transcript/report, remote leave and physical audio remain pending live acceptance; JSON never marks production/client release ready.


## 2026-12-17 execution update — PR #103 transcript artifact importer

- Implementation branch: `feat/google-meet-transcript-artifact-import`; PR #103; exact head `2090d1d7a7a7cfc10e46f5893cc496e723471246`.
- Foundation validation #747 (run `50067220410`) PASSED: 397 deterministic tests, JSON contract checks and mandatory context-file validation.
- Vexa authenticated Compose / transparent-browser validation #311 (run `50067220650`) PASSED: pinned Vexa tests/builds, prohibited-behavior checks, actual patched worker/runtime image build and inspection, and spawned-workload-to-local-STT network proof.
- Implemented a founder-invoked, read-only Google Meet REST v2 post-meeting transcript importer. It binds to one existing primary Calendar event with explicit retained founder delegation, re-fetches that exact event from Calendar immediately before Meet retrieval, rejects changed/cancelled/deleted events, bounds pagination and payloads, enforces the 30-day transcript-entry window, validates conference/participant resource paths, deduplicates entries, distinguishes missing from generated-empty transcripts, and writes private non-overwriting JSON plus optional founder-review PDF/DOCX.
- Transcript entries flow through the existing evidence pipeline. Participant resources remain unverified speaker grouping keys; decisions/actions are not fabricated. No meeting join, live media, email, Calendar mutation, external sharing, model inference or speech is enabled.
- Google API contract limitation: `conferenceRecords.list` exposes only meetings where the authenticated user is organizer. Invitee-only client/partner meetings are not guaranteed to be discoverable. No additional scopes or workaround are authorized.
- These CI results close the PR #103 code/CI slice only. They do not prove live Google API permissions, transcript existence, local Mac artifact export or end-to-end meeting acceptance.

### Next incomplete dependencies (resume here; do not restart implementation)

1. Complete PR #103 review/merge and reconcile PR #102, whose ADR-0026 decision is already an ancestor of the implementation branch.
2. On the founder's Mac, run the importer only against an exact existing founder-delegated, organizer-owned Calendar event for which Google has generated a transcript; confirm JSON 0600, report output, source timestamps and manual review. Do not paste tokens or secrets into chat/GitHub.
3. Keep invitee-only meeting import marked unsupported unless Google changes its documented API contract; do not add scopes or browser/session workarounds.
4. Keep Vexa automated Google browser provisioning and live bot joining BLOCKED after Google's explicit rejection. Preserve existing Vexa/Whisper containers, volumes, networks, profiles, caches and local files.
5. Phase 0 remains IN PROGRESS: finish exact source-line references for every positive/negative test, resolve or formally disposition FR-11, FR-19, FR-20, FR-36 and FR-51 coverage gaps, and reconcile issues #58–#61 plus founder acceptance #27. Green CI does not exit Phase 0.
6. Phases 1–7 and founder/client release remain subject to their independent live acceptance, security, operational and founder-approval gates. CAPTURE_ONLY remains the only approved mode.


## 2026-12-18 — PR #104 dashboard integration defect correction
- Inspected the actual PR #104 dashboard refresh implementation and its existing Google OAuth/mail adapters.
- Fixed Calendar refresh to construct `GoogleTokenProvider.from_vault()`, matching the established secure login flow that stores both OAuth client configuration and tokens in the OS keyring. The previous dashboard path incorrectly required `QUANTUM_GOOGLE_CLIENT_ID` and `QUANTUM_GOOGLE_CLIENT_SECRET` to be re-exported in the dashboard process, even when the approved account was already connected in the vault.
- Fixed mail refresh diagnostics: sanitized `MailIntelligenceError` messages (for example, missing mailbox credentials) are now surfaced with an error code; arbitrary exception text is replaced with a generic safe message to avoid leaking credentials.
- Added regression tests for vault-backed Calendar refresh without shell secrets, surfaced sanitized mailbox configuration errors, and suppression of arbitrary exception text.
- Code commits on `feat/quantum-ai-full-operations-voice`: dashboard fix `84056ba8946293dd692374b2d9c45f3f400c75ac`; regression tests `874f73ef9985a256e79a9843d538943ccd91376f`.
- Automated tests/CI and local Mac verification: PENDING at documentation update time. Do not treat this slice as accepted until exact-head checks pass and the founder verifies the already-configured Google vault + Hostinger IMAP account on the Mac.
- This is a targeted dashboard integration fix, not completion of Phase 0/2, not live OAuth/IMAP acceptance, and not enablement of conversational participant-facing speech.
- Next exact dependency: run the Foundation suite on this exact PR head; then execute the read-only live Calendar and Hostinger refresh checks on the founder's existing Mac configuration, recording redacted results only.


### 2026-12-18 — PR #104 dashboard mailbox failure visibility
- Fixed the dashboard snapshot boundary so a mailbox database/adapter exception no longer masquerades as a healthy empty inbox. Snapshot output now includes a failed state, bounded exception class, zeroed counts and a redacted error message; only the adapter's explicitly sanitized `MailIntelligenceError` text is surfaced.
- Added regression coverage: `test_snapshot_preserves_mail_store_failure_as_redacted_health_error` and `test_snapshot_exposes_only_sanitized_mail_adapter_error`.
- Also retained the earlier PR #104 corrections for keyring-backed Google Calendar refresh and redacted mail sync diagnostics.
- Code commits: `197361fb6771c8efe77a5e2491c1ccb5a202a5d5` (dashboard) and `86a81e1c66d04279a61c88039e6a574738ac61f` (tests).
- Verification: NOT RUN in a local checkout; GitHub Actions runs and commit statuses were not returned for the test commit at inspection time. No CI PASS or live Hostinger/Google acceptance is claimed.
- Next dependency: run the complete Foundation suite on the exact PR head, then continue Phase 0 FR-11/19/20/36/51 traceability and implementation gaps before advancing to live Phase 2 acceptance.


### 2026-12-18 — Testing branch: dashboard sync diagnostics
- Created branch `testing/quantum-ai-employee` from PR #104's existing head; no worktree was created.
- Calendar sync failures now carry a bounded error code and only adapter-sanitized OAuth/Calendar messages. Untrusted exception strings are redacted.
- Overall sync status is `partial` when any selected source fails; it is no longer incorrectly reported as `complete`.
- Dashboard refresh status displays the error code alongside actionable safe guidance.
- Tests added: `test_calendar_refresh_exposes_sanitized_oauth_setup_guidance_and_partial_status`; `test_calendar_refresh_redacts_untrusted_exception_text`.
- Commits: `049f12b2dfa4b94b3e18b41fe09bcdb32a355196` (implementation), `af4c92852e21414713b18647362e8c11aa35a8e0` (tests).
- Verification: exact-branch unit suite and live OAuth/mailbox integration not yet run. CI pending PR creation.
- Existing Mac checkout/local testing is not accessible from this remote repository operation; no claim that local testing was performed.


## 2026-12-18 — dashboard authentication documentation correction
- Status: DOCUMENTED / implementation unchanged.
- Hostinger dashboard monitor resolves the mailbox password from macOS Keychain through `mailbox_from_environment()`; credentials exported in a different shell do not configure the dashboard process. Runbook now directs use of `quantum-ai mail auth-save`, `mail status`, `mail test`, and `monitor once` before dashboard use.
- Google dashboard refresh calls `GoogleTokenProvider.from_vault()`; Desktop OAuth client ID/secret are required for initial `quantum-ai google auth-login`, not every dashboard launch. Runbook now distinguishes initial OAuth setup from subsequent vault-backed dashboard startup.
- Hostinger and Google live connectivity are not verified by this documentation change.


## 2026-12-18 — PR #106 exact-head CI evidence
- PR #106 head at time of Foundation validation run #770: `f950c47ff65f7a146ae2da04b3c9fe6236449f3d`.
- Run #770 (`50144901141`) passed: JSON contract validation, dependency installation, deterministic core tests, and mandatory context-file validation. This is CI evidence only; not local Mac or live Hostinger/Google integration acceptance.
- Documentation follow-ups on the branch clarify Hostinger Keychain setup (`quantum-ai mail auth-save`) and initial Google Desktop OAuth vs subsequent dashboard vault use. These later docs commits require a fresh exact-head CI run before the PR can be considered green at its latest SHA.
- Meeting speech remains unavailable: PRD FR-08/09/10 and FR-31–36/55/72, ADR-0024, system architecture and quality gates keep CAPTURE_ONLY. Current Go-plan use is not established as eligible for third-party-triggered inference; local macOS TTS playback is not verified Meet injection. No permission or model-policy bypass was implemented.


## 2026-12-18 — PR review correctness follow-up

- Fixed date-only Google Calendar lifecycle classification in the dashboard, including event-timezone handling and exclusive all-day end dates.
- Fixed transcript report chunk preservation: ingestion can retain exact chunk whitespace for the artifact adapter, and stable sorting preserves ingestion order for equal timestamps.
- Added regression tests for future/past all-day events, whitespace across 8,000-character chunk boundaries, and source order across equal-time chunks.
- Exact branch head `3f3d89cfa4a5170a763ef535fe47f0c79eab0128`; Foundation #778 / Vexa #322 pending at documentation time. No local run on the canonical checkout or live integration acceptance is claimed.


## Phase 0 closure and Phase 1 architecture/security baseline — 2026-12-18

- Phase 0 closed after PR #111 merged as `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f`.
- Exact PR head `997265384154839de3312f2f3804a06076ff55c4`: Foundation #891 passed 468 deterministic tests and the traceability validator (69 normative FR IDs, 72 crosswalk rows, 203 cited test names resolved); CodeQL Advanced #10 passed JavaScript/TypeScript, Python and Actions.
- Post-merge Foundation #892 and CodeQL #11 also passed on the merge commit.
- Phase 1 is active on `phase1/commitment-authorization-hardening`. Targeted change replaces caller-asserted boolean approval with meeting/action-scoped, time-bounded evidence plus a trusted verifier; unknown action types fail closed; runtime must be active, consented and under AI control.
- No production approval verifier is wired yet, so restricted commitments remain blocked. The broader Phase 1 checklist is in `docs/phase1/PHASE1_ARCHITECTURE_SECURITY_REVIEW.md`.


## 2026-12-18 — Phase 1 ADR reconciliation: supported Meet artifact path

- ADR-0026 is ACCEPTED as the founder-approved architecture direction: stop retrying Google's rejected automated Chromium login/profile-provisioning route; preserve the transparent/no-evasion patch and existing Vexa/Docker state; prioritize supported Meet REST post-meeting transcript artifacts.
- ADR-0025's explicit delegation, identity, consent, no-evasion, no-guest-fallback and fail-closed constraints remain binding. Its browser-profile provisioning path is superseded where it assumes the current automation route can be made reliable.
- Post-meeting transcript artifact import is not live bot attendance and does not deliver live audio, real-time intervention, participant conversation or host handover.
- Live Vexa stays BLOCKED until an ordinary, supported, non-evasive sign-in and real Meet admission/transcript are verified on the founder's exact Mac. No browser-security bypass is permitted.


## 2026-12-18 — Phase 1 SIWC metadata path hardening

- SIWC tokens remain in the OS credential vault. Local host-id and chatgpt-client-id are metadata pointers only.
- Hardened ~/.config/quantum-ai and pointer files against symlinks, non-owner files, non-private modes and oversized/malformed data.
- Replaced predictable truncating temp-file writes with random exclusive no-follow temporary creation, owner-only mode, fsync and atomic replace.
- Regression tests cover symlinked directories/files, shared file modes, malicious temp-name collision and the actual SIWC _save_credentials integration.
- This does not validate the founder Mac's Keychain ACLs or protect against malware running as the same OS user.


## Phase 1 SIWC credential-save failure handling

- SIWC metadata directory permissions now use an opened O_DIRECTORY|O_NOFOLLOW descriptor plus fchmod.
- If Keychain credential creation succeeds but the client-ID pointer cannot be atomically committed, the app attempts to delete the just-created Keychain item; it returns a sanitized failure either way.
- Regression test: tests/test_siwc.py::test_save_credentials_rolls_back_vault_entry_if_pointer_write_fails. The Keychain rollback remains best-effort if the OS vault itself errors; Mac ACL acceptance is still pending.


## Phase 1 execution evidence update — 2026-12-18

- Current PR #112 head at recorded update: `e3dc0bf1cdc868e2422afbe27f922ac726108e39`.
- Foundation #915: PASS — 486 deterministic tests; traceability validator passed with 69 normative FR IDs, 72 rows and 213 cited test names resolved.
- CodeQL Advanced #34: PASS — Python, JavaScript/TypeScript and Actions.
- Three prior Codex findings (meeting-mode authorization, stale non-binding claim and Markdown line breaks) fixed and review threads resolved; fresh adversarial review of the final head still running.
- Phase 1 remains IN PROGRESS. See `docs/phase1/PHASE1_ARCHITECTURE_SECURITY_REVIEW.md` and proposed ADR-0029 for unclosed threat model / approval / CodeQL alert / Keychain gates.


## 2026-12-19 — Phase 1 reauthorization rollback correction

- Independent review found a data-loss defect in the first Keychain rollback implementation: reauthorization could replace an existing item and then delete it if pointer writing failed.
- Corrected credential saving to snapshot the old Keychain value before writing. On pointer failure it restores an existing item or deletes only a newly created item. If reading the old value fails, no overwrite occurs.
- Login now reads the client-ID reference through the hardened no-follow helper rather than direct Path.exists/read_text.
- New tests cover existing-value restoration and fail-closed behavior when the vault cannot be inspected.


## 2026-12-19 — Reauthorization rollback and listener-order hardening
- Existing Keychain record is preserved during reauthorization rollback; a failed Keychain read prevents overwrite, and a newly created entry is deleted only when no previous entry existed.
- The SIWC login flow validates the stored client-ID metadata before opening the local callback server.
- PR #112 head `806dd7e61c6292cea212b104134efcd8db05036e` passed Foundation #922 (488 tests; traceability validator 69 normative FR IDs, 72 rows, 213 named tests) and CodeQL #41 (Python, JavaScript/TypeScript and Actions). The following status-reconciliation documentation commit requires its own exact-head CI.


## 2026-12-19 — SIWC parent-directory permission hardening
- Validates home and `.config` parent directory ownership and rejects group/world-writable modes.
- Creates and opens `.config` / `quantum-ai` relative to validated file descriptors, using `O_NOFOLLOW`; forces the app directory to 0700 by descriptor.
- Added three tests covering writable-parent rejection and ordinary secure creation.
- Same-user malicious process protection remains out of scope pending ADR-0029. Exact-head CI is required for these new changes.


## 2026-12-19 — Parent-directory hardening regression and correction
- Foundation #925 and #926 exposed two test failures in the symlink diagnostic path. O_NOFOLLOW blocked the symlink as intended, but a generic error was returned because Linux reported ENOTDIR, not ELOOP.
- Corrected error classification using no-follow stat on the directory entry and added explicit symlinked-home coverage. Existing tests were not weakened.
- Latest source/test commits require a new exact-head Foundation and CodeQL cycle; previous green results do not cover them.


## 2026-12-19 — Final Phase 1 branch verification
- Exact PR #112 head: `0a6ee8c32445f3912e273d62b6d89e2585e4c805`.
- Foundation #929 PASS: 492 deterministic tests; traceability 69 normative FR IDs, 72 crosswalk rows and 217 cited test names resolved.
- CodeQL Advanced #48 PASS: Python, JavaScript/TypeScript and Actions.
- Foundation #925/#926 had two strict symlink diagnostic assertion failures; no tests were relaxed. Portable no-follow-stat error classification was applied, then #929 passed all 492 tests.
- Current PR remains open. Merge is blocked under the repository contract until Issue #110's original high CodeQL alert is triaged by rule ID, affected file/line and dataflow. Green CodeQL workflow completion is not an alert-inventory attestation.
- Other remaining Phase 1 gates: ADR-0029 founder threat-model decision; validated exact-event delegation must be the source of runtime mode; production founder approval verifier/UI; full data-flow review; real Mac Keychain ACL and lifecycle acceptance. The automated final Codex review service hit its usage limit; no clean final automated review receipt exists.



## Superseding Phase 1 current-head record — 2026-12-19

The earlier `0a6ee8c` / Foundation #929 / CodeQL #48 entries above are historical, not the current PR head.

- Keychain post-replace pointer/fsync rollback remediation and regression tests are present through code commit `2929e39dddb4cbd1924a1d3f30369008c6cc7cf5`.
- The Phase 1 review reconciliation commit is `58cd6f7541138d6db31ef8628dbbae96f4758263`.
- Foundation #932 passed on `58cd6f7541138d6db31ef8628dbbae96f4758263`: 494 deterministic tests; traceability validation passed (69 normative FR IDs, 72 crosswalk rows, 217 cited test names resolved).
- CodeQL Advanced #51 was still running when this status note was prepared. Do not treat it as passed until all configured language jobs complete successfully.
- This roadmap documentation update itself changes the PR head; fresh exact-head Foundation and CodeQL checks are required after this commit.
- Issue #110 remains open pending alert-level rule ID, file/range and source-to-sink evidence. A successful CodeQL workflow does not establish an empty alert inventory.



## Current-main execution record — 2026-12-19

- Current main: `3fa2e7b318b1c9406d488fbd998b28e1f84855cb`.
- Phase 0 COMPLETE: PR #111 merged; Foundation #891 / CodeQL #10 passed on exact PR head and Foundation #892 / CodeQL #11 passed after merge.
- Phase 1 IN PROGRESS: PR #112 merged scoped policy and SIWC Keychain hardening. Foundation #934 passed 494 tests and traceability validation; CodeQL #53 passed all configured languages on exact main.
- Issue #110 remains OPEN because the original CodeQL alert has not been retrieved and classified at rule/file/range/dataflow level. Successful scans do not prove an empty alert inventory. The PR #112 merge exception was explicitly founder-directed and does not close #110.
- ADR-0029 remains PROPOSED pending founder/security-owner decision on the same-user local-process threat boundary.
- Remaining Phase 1 gates: production delegation-bound runtime mode; authenticated founder approval verifier/UI; full trust-boundary/data-flow review; Google/Hostinger credential lifecycle and revocation; actual Mac Keychain acceptance.
- Phases 2–6 remain in the founder-prescribed order. No phase is marked complete from unit tests alone; live acceptance remains a separate requirement.
- Product/release: NOT READY.



## Current Phase 1 implementation update — 2026-12-19

- PR #114 binds MeetingRuntime mode and meeting identity to the exact immutable Delegation object; supervisor rejects a mismatched delegation before remote join.
- Consequential commitments require a current active delegation and a trusted verifier returning literal True. Production verifier is not wired; consequential commitments remain blocked.
- Exact-head Foundation #939 passed 498 tests and traceability validation (69 normative FR IDs, 72 crosswalk rows, 221 test references). CodeQL #58 passed all configured languages on the same head.
- Phase 1 remains IN PROGRESS: Issue #110 is open, ADR-0029 is proposed, production founder approval/delegation verifiers are not wired, and live Mac/Meet acceptance is outstanding.
- Product release remains NOT READY.



PR #115 follow-up: runtime delegation and meeting identity are immutable read-only properties backed by the frozen Delegation object; the FR-13 traceability matrix includes the new regression. Fresh exact-head CI is required.

## Current-main Phase 1 execution record — 2026-12-19

- Current main: `7e87546fb391ef6da4b0004345cc45970e9bf324`.
- PRs #115, #116 and #117 are merged.
- PR #115 exact-head Foundation #943: PASS, 499 tests (exact-event immutable runtime delegation binding).
- PR #116 exact-head Foundation #946: PASS, 504 tests; traceability PASS (69 normative FR IDs, 70 source identifiers including duplicates, 72 crosswalk rows, 222 cited test names). Google OAuth refresh-token rotation and strict token/expiry validation are covered.
- PR #117 exact-head Foundation #948: PASS, 506 tests; traceability PASS (same 69/70/72/222 counts). Post-merge Foundation #949 on current main: PASS, 506 tests and traceability PASS.
- IMAP LIST folder parsing now uses disjoint escaped-character and ordinary-character alternatives; adversarial malformed input is tested in an isolated process with a deadline.
- CodeQL issue #110 is CLOSED after alert-level review. Alert #3 is dismissed as a documented false positive; historical alerts #1/#2 remain dismissed as previously mitigated, and their source regex ambiguity is now structurally removed by PR #117.
- Current open CodeQL alert API result: zero open alerts. **CodeQL is currently disabled**, not green: Default Setup is `not-configured`, and `.github/workflows/codeql.yml` was deleted by founder direction in commit `8ca024ba6b5097627ee5895069b8c4edbec832f0`. No ongoing CodeQL coverage is configured.
- ADR-0029 remains PROPOSED pending founder/security-owner decision on same-user local processes.
- Production authenticated delegation verification and founder approval UI/receipts remain unimplemented; consequential commitments remain fail-closed.
- Google/SIWC local disconnect is not remote OAuth-grant revocation. Hostinger local password deletion is not remote provider password rotation/revocation.
- Actual macOS Keychain ACL/restart/reauthorization/deletion and live Google/Hostinger acceptance remain outstanding; no founder Mac credentials or live provider accounts were accessed.
- Full data-flow and egress/telemetry/developer-path acceptance remains open. See `docs/phase1/PHASE1_GATE_EVIDENCE_2026-12-19.md`.

**Phase status:** Phase 0 COMPLETE; Phase 1 IN PROGRESS; product/release NOT READY. Phase 2 is not authorized by these CI results alone.

## Founder execution order — authoritative status snapshot (2026-12-19)

The founder-approved execution order remains unchanged: Phase 0 repository audit → Phase 1 architecture/security → Phase 2 core integrations → Phase 3 meeting runtime → Phase 4 intelligence/conversation → Phase 5 reports/governance → Phase 6 full acceptance. Do not reorder the phases or report a later phase complete as a side effect of an earlier phase's prototype.

**Verified main:** `a0b0d55b864ab32581c7a7780085e4ed533be4fe`.

- **Phase 0:** COMPLETE. PR #111 is already merged as `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f`.
- **Phase 1:** IN PROGRESS / BLOCKED by #119. ADR-0029 founder decision is YES (same-UID malicious processes are in scope). The current branch implements the production Python dashboard request-proof checks, native XPC issuer, WKWebView bridge, one-bundle app/XPC packaging, broker Keychain adapter and App Group copy-and-verify migration. The older PR #122/#124 prototypes are historical component evidence, not the current production path. Remaining gates: founder-identity signing and authorized App Group entitlement; actual macOS 15+ hostile-app denial; real Keychain process/ACL acceptance; exhaustive Docker socket/ports/mounts audit; crash/restart/upgrade recovery; founder-Mac adversarial/usability acceptance. Phase 1 remains blocked.
- **CodeQL #110:** CLOSED after alert-level triage. Alert #3 is documented as false positive; #1/#2 remain historically dismissed as mitigated, with the regex ambiguity structurally fixed in PR #117. CodeQL is disabled at founder direction; do not claim fresh scans or current CodeQL coverage.
- **Exact-main CI:** Foundation `50472220947`, Vexa authenticated Compose `50472220839`, and macOS WKWebView/XPC bridge `50472220770` passed on the exact main head. Prototype CI is not production API mediation or founder-Mac acceptance.
- Production delegation verifier and founder approval UI remain absent; consequential commitments remain fail-closed. Full trust/data-flow/egress/telemetry/developer-tool and Docker/host boundary review, founder-Mac Keychain acceptance, provider-side revocation and production signing/update proof remain open.
- Phone-browser access is now a required product capability tracked by #120, but remote exposure remains blocked pending local isolation and remote identity validation.

**Gate:** Do not start Phase 2 until Phase 1 implementation and acceptance gates are complete. A Mac prototype, unit tests or green CI alone do not close the same-UID threat.



## Post-PR #125 current-main verification — 2026-12-19

- Main: `4bea5c067b5d0e58488b0ef0bda1081ad35e7344` (PR #125 merged).
- Foundation validation run `50473427787` passed on the exact merge commit.
- Current execution remains Phase 0 COMPLETE; Phase 1 IN PROGRESS / BLOCKED by #119; Phases 2–6 remain in founder-prescribed order and are not authorized to start ahead of the Phase 1 exit.
- CodeQL #110 is CLOSED after alert-level disposition; CodeQL remains disabled at founder direction and no current scan coverage is claimed.
- ADR-0029 is ACCEPTED YES; the current branch has implemented the same-UID HTTP/XPC mediation and the one-bundle integration code, but **production acceptance is not complete**. PRs #122/#124 remain historical prototype evidence; issue #119 stays open until signed release, App Group/SIP, Keychain, Docker and founder-Mac acceptance all pass.
- Production delegation verifier/founder approval UI, full egress/telemetry/developer-tool and Docker/host review, founder-Mac Keychain acceptance and provider-side revocation remain open.
