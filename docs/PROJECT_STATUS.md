# 2026-12-24 — release staging verifier false-negative correction (PR #141 MERGED)

- Founder-Mac staging output on main commit `8a88df179fef6ce203fa1ddb6f32ef0c6d457055` showed that the release metadata writer produced App-Group-prefixed XPC service IDs and Team-ID-pinned peer requirements, but the post-sign build step still ran a duplicate legacy assertion that expected validation-only app-bundle IDs and unpinned requirements. The signed staging candidate's printed service IDs and `codesign --verify --deep --strict` both passed; the builder then exited with Python `AssertionError`.
- PR #139 is merged as `f4c7a9fabc5f6a7c3aceb81133adbad34cd4dfd1`. It corrects the broker crash site by applying peer code-signing requirements to each incoming `NSXPCConnection` before resume, restores App-Group-prefixed release service IDs, and adds a mode-aware plist generator/verifier. Exact-head Foundation, WKWebView/XPC, single-app bundle, caller-isolation and GitGuardian checks passed; all four required post-merge workflows passed.
- PR #141 merged as `c6116ee8cb7ea413b49dc081a68839a7d201986a`. It adds `--verify-only` to `scripts/verify_quantum_ai_app_bundle.py` and replaces the duplicate post-sign inline assertions with a read-only verification of the exact sealed plists. PR-head Foundation, WKWebView/XPC, single-app bundle and GitGuardian checks passed; all three post-merge workflows passed on the merge commit. It does not modify the release trust requirements, XPC service identity scheme, entitlements, migration behavior or user data.
- Founder-Mac staging candidate at `~/Applications/.Quantum-AI-staging/Quantum-AI.app` is not accepted or launched. Do not install it: its previous builder run exited non-zero despite a valid signature because of the stale assertion. Rebuild after pulling PR #141. The two old broker crash reports are from pre-PR #139 bundles and show `EXC_BAD_ACCESS` at `NSXPCListener.setConnectionCodeSigningRequirement`; the source correction is in PR #139, but founder-Mac runtime confirmation remains pending.
- The older five app copies remain untouched. Issue #119 stays OPEN and Phase 1 remains BLOCKED pending exact founder-Mac signed-bundle, App Group/SIP, Keychain process-chain, Docker boundary, recovery and adversarial acceptance.

# 2026-12-24 — correction to PR #138 diagnosis; broker SIGSEGV and release verifier fix (PR #139 MERGED)

This entry supersedes the PR #138 explanation immediately below. The App Group service prefix was not itself the cause of the broker crash.

- Founder supplied two broker crash reports (11:30 and 15:01). Both report `EXC_BAD_ACCESS`, `SIGSEGV`, `KERN_INVALID_ADDRESS at 0xE0`. Their faulting frame is `xpc_connection_set_peer_code_signing_requirement`, called by `-[NSXPCListener setConnectionCodeSigningRequirement:]`, from `BrokerServiceMain.main()`. The observed crash point is the listener-level code-signing call. This does not establish a lower-level Apple framework root cause.
- The accepted App Group architecture requires release XPC/Mach service identifiers to use the App Group prefix. The PR #138 change that forced release service identifiers under the host application bundle ID conflicted with that accepted namespace decision. PR #139 restores App Group-prefixed release service IDs; validation-only builds without an App Group continue to use the app bundle namespace.
- PR #139 replaces the listener-wide requirement call in both approval and Keychain brokers with Apple's documented server-side pattern: set the expected code-signing requirement on each incoming `NSXPCConnection` in the listener delegate before calling `resume()`. The approval broker still trusts only the native host; the Keychain broker still trusts only the signed Keychain helper.
- The founder's first PR #139 staging build produced a signed bundle whose displayed XPC IDs and signature verified, but the build script stopped at its Python metadata assertion. The assertion expected the development/validation requirement string and rejected the valid Team-ID-pinned release requirement. PR #139 moves this into a mode-aware verifier and tests both release and validation metadata; no staged bundle has been accepted or launched.
- The five pre-existing app bundles and the staging bundle remain untouched. Their LaunchServices cleanup/consolidation is not authorized until a corrected app passes founder-Mac startup and both XPC paths. No databases, App Group content, Keychain items, reports, Docker resources or browser profiles were modified.
- PR #139 merged as `f4c7a9fabc5f6a7c3aceb81133adbad34cd4dfd1`. Exact PR-head Foundation, WKWebView/XPC, single-app bundle, caller-isolation and GitGuardian checks passed; all four required post-merge workflows also passed on the merge commit. Founder-Mac confirmation remains mandatory. Issue #119 stays OPEN; Phase 1 is not complete.

# 2026-12-24 — release XPC service identity correction (PR #138 OPEN)

- Founder-Mac v5 launch failed before dashboard startup with `NSCocoaErrorDomain:4097` ("Couldn't communicate with a helper application"). Unified logs show the host attempted the approval broker service named `4VLYZ6PAG2.com.paragonel.quantumai.broker`; the app's own `CFBundleIdentifier` is `com.paragonel.quantumai`. The broker process was briefly spawned, then the connection was interrupted.
- Source review found a release-only packaging defect: `build-quantum-ai-app.sh` derived embedded XPC service bundle identifiers from `APP_GROUP_ID` when release mode was enabled. App Group container identity and XPC/LaunchServices bundle identity are separate namespaces. Validation CI used no App Group identifier, so it did not exercise this release-only branch.
- PR #138 keeps both embedded service identifiers stable under the actual host app identifier (`com.paragonel.quantumai.broker` and `com.paragonel.quantumai.keychain-broker`) regardless of App Group ID, and adds generated-plist consistency checks plus a regression test.
- This packaging mismatch is a strong source-supported explanation for the 4097 failure, but it is not yet confirmed on the founder Mac. Rebuild and launch the exact installed bundle after merge to verify.
- The v5 bundle was built at `~/Applications/Quantum-AI-local-release-v5/Quantum-AI.app`, not at the conventional single path `~/Applications/Quantum-AI.app`. Multiple version-named build folders can create multiple same-named LaunchServices entries. No old bundle or data has been deleted; inventory all copies before consolidating.
- PR #137 fixed the separate authenticated-session connection lifecycle. PR #138 addresses the subsequent service-resolution/identity failure. Issue #119 and founder-Mac Phase 1 acceptance remain OPEN.

# 2026-12-24 — production dashboard XPC session lifecycle correction (PR #137 OPEN)

- The founder's v4 app opened a blank native window and then exited. Source-path analysis found a concrete lifecycle defect consistent with that symptom: production startup created an in-memory broker session on one `NSXPCConnection`, invalidated it after receiving the public key, then attached the bridge to a new connection. Broker session keys are process-memory-only, so launchd may retire the broker between connections; the replacement process cannot recognize the previous session ID and the dashboard intentionally terminates on `session_not_found`.
- PR #137 retains the exact XPC connection that created the session and uses the same retention method in test and production paths. Regression checks cover the retained connection and fail/timeout cleanup.
- PR #137 exact-head Foundation, macOS WKWebView/XPC and single-app bundle CI is pending. The initial Foundation run exposed two stale test expectations; both were updated to check the successful handshake path while preserving timeout cleanup.
- The founder's Mac has not yet been re-tested with a rebuilt app containing this fix. The earlier v4 launch is a FAIL; no end-to-end runtime acceptance is claimed.
- Issue #119 remains OPEN. Production App Group/SIP, Keychain, Docker boundary, restart/upgrade and founder-Mac adversarial acceptance remain outstanding. This fix does not change CAPTURE_ONLY, consent, cost or no-external-side-effect restrictions.
 
# 2026-12-22 — authoritative post-merge status reconciliation

This entry supersedes earlier statements below that PR #131 is unmerged or that production dashboard route mediation is absent.

- PR #131 is MERGED into `main` as `f334fedca97c6f4b7b031d2added91a07ff7a206`. Its source includes one-use native XPC-signed dashboard request proofs, production protected-route verification, the one-app WKWebView host, separated approval and Keychain XPC services, helper process-chain checks, App Group migration code and founder report review/correction.
- PR #134 is OPEN against `main`. It adds rendered pinned-Compose boundary enforcement, adversarial worker Docker-create payload assertions, broker crash/restart and ad-hoc upgrade/rollback contracts, dashboard accessibility checks, localized visible Google Meet admission selectors, and status/security-document reconciliation. It remains OPEN until every required exact-head workflow passes and review is resolved.
- The latest Foundation run before this documentation-only commit passed 604 deterministic tests and the traceability validator (70 normative FR IDs, 73 crosswalk rows, 240 resolved test references). PR #134's new exact-head checks must pass again after this commit. Vexa authenticated Compose validation is also required.
- Phase 1 is **NOT COMPLETE**. Production Developer ID signing, authorized App Group entitlement, macOS 15+ outside-group SIP denial, real Keychain ACL/process-chain, signed update/rollback, full live Docker/host boundary and founder-Mac adversarial acceptance remain open in issue #119. Broker sessions are UUID-bound to ephemeral keys with a persistent monitored XPC connection and fail-closed operator-relaunch recovery; the macOS harness exercises broker crash/restart, stale proof rejection and ad-hoc signed upgrade/rollback. Dashboard form labels, ARIA tabs, keyboard navigation, skip link, visible focus and table semantics have deterministic accessibility tests; VoiceOver/screen-reader/contrast acceptance remains pending. Founder approval receipt signing/verification is implemented, but consequential side-effect execution remains disabled under CAPTURE_ONLY.
- Phase 0 is not to be claimed 100% closed: the crosswalk validator passes, but exhaustive clause-by-clause source/test line evidence and reconciliation of all historical claims still need completion.
- Phase 2 has implementation but requires live Hostinger/Google OAuth/Calendar/LaunchAgent validation on the founder Mac. Phase 3 actual supported live Meet admission/media/consent/transcript/leave remains blocked. Phase 4 participant-facing inference/speech remains blocked unless the provider explicitly authorizes the intended ChatGPT Go usage. Phase 5 report/governance acceptance remains partial. Phase 6 is not ready.
- No live Mac service, Keychain item, App Group data, Docker container/network/volume, browser profile, credential or meeting was touched. Do not start a live meeting/pilot until the applicable code and Mac/provider acceptance gates are complete.

## 2026-12-22 — Native XPC split and founder-approval receipt update (PR #131; NOT MERGED)

- The current work remains on `audit/requirements-and-single-application-contract`, PR #131, based on `main`. It is not merged or release-accepted.
- The existing Quantum-AI dashboard and one `Quantum-AI.app` remain the only founder-facing product. The package now contains two distinct internal XPC services: (1) the approval/request broker, which trusts only the signed native host; and (2) the Keychain broker, which trusts only the signed Keychain helper. The helper independently validates the signed backend → host process chain before connecting. The approval broker no longer exports Keychain methods and does not trust the helper.
- The native host can display an AppKit confirmation dialog showing the exact meeting, commitment class and exact action summary. Only an explicit one-time approval asks the host-only XPC broker to sign a short-lived receipt. The Python verifier validates the broker session signature, macOS UID principal, meeting/type/action digest, expiry and nonce. Consumption is recorded through an atomic hash-chain-verified audit-ledger `append_once`, so replay is denied even after verifier reconstruction while the ledger is preserved.
- This receipt is an authorization proof, not an action executor. The supervisor returns only a policy decision and appends an audit outcome; it does not send email, mutate Calendar, make payments, negotiate or execute legal/hiring/resource actions. The actual capture runner remains `CAPTURE_ONLY`, so a valid receipt still cannot authorize a consequential commitment in the active product mode. No participant-facing speech/inference or external commitment adapter is enabled.
- The existing Reports tab now has owner-private structured JSON sources, evidence review/correction with immutable new 0600 artifacts, and reviewed-only local DOCX/PDF export. Report corrections/exports are recorded in the privacy-minimized hash-chained audit ledger.
- Exact current PR-head validation on `66cab70bd7bc295470f907dd240e16fb1d137c77`: Foundation #1222 passed **594 deterministic tests**; traceability passed **70 normative FR IDs / 73 crosswalk rows / 233 resolved test references**; GitGuardian passed. macOS dual-XPC bundle #134, caller isolation #181, WKWebView bridge #235 and optional legacy importer contract #119 all passed. The bundle workflow opened the one app through LaunchServices and performed a read-only helper-to-Keychain XPC probe; caller isolation verified CryptoKit→Python request/approval receipt signatures, one-use consumption/replay denial and rejection of a different same-UID executable. The WKWebView test remains a synthetic bundled-page acceptance, not proof of full production dashboard usability on the founder's Mac. Vexa authenticated Compose #650 passed its join/remote-browser tests and module builds, patched worker/runtime image builds and inspection, DockerBackend network checks, a real spawned workload reaching the disposable local STT health endpoint over the extra Docker network, and authenticated-storage contract validation. No Whisper model or live Meet admission/transcription was run. The previous Vexa Desktop ScreenCaptureKit build workflow was retired in favor of a read-only optional legacy importer contract; no separate recorder is built or required. Production signing and founder-Mac release gates remain necessary.
- **Phase 1 remains BLOCKED by issue #119.** Remaining release gates include production signing identity and authorized App Group entitlement, macOS 15+ outside-group SIP denial, real Keychain ACL/process-chain tests, Docker socket/port/mount/credential review, crash/restart/upgrade/rollback recovery, preservation and accessibility checks, and founder-Mac adversarial acceptance. Ad-hoc CI signatures are not production trust evidence. Live meeting admission, consent, capture, safe leave and report acceptance are also not inferred from unit tests.
- Do not merge or close #119 on the strength of Foundation alone. No deployment or pilot-readiness claim is made.

## 2026-12-21 — Current requirement audit disposition (authoritative)

- The complete PRD is **NOT 100% complete**. See [REQUIREMENT_COMPLETION_AUDIT_2026-12-21.md](requirements/REQUIREMENT_COMPLETION_AUDIT_2026-12-21.md) for the requirement/phase inventory and blockers.
- Phase 0 is **PARTIAL / audit closure not proven**: the traceability matrix maps FRs to source lines and named tests and now has stable NFR identifiers, but full assertion-by-assertion coverage, exact source/test line ranges for every clause and historical status reconciliation remain incomplete.
- Phase 1 remains **BLOCKED** by issue #119. The branch contains the native HTTP/XPC authorization boundary, single-bundle app build script/workflow with embedded XPC service packaging, Keychain broker methods and bundled helper/keyring adapter, plus copy-and-verify App Group migration code. These code paths are not release-accepted. **Remaining Phase 1 blockers:** prove the build with the founder's real authorized signing identity/App Group entitlement; demonstrate macOS 15+ SIP denial for an outside-group process; validate actual Keychain access/process chain; complete Docker host-boundary review; add/verify broker crash/restart/upgrade recovery; and pass exact founder-Mac adversarial acceptance. CI ad-hoc CDHash success is not production signing or Mac acceptance.
- Phase 2 has substantial implementation and tests, but live Mac/provider/LaunchAgent acceptance is outstanding. Phase 3 live meeting runtime is blocked. Phase 4 participant-facing reasoning/speech is blocked by the current provider authorization boundary. Phase 5 is partial. Phase 6 is not ready.
- **FR-73 / single application:** all founder-facing product workflows remain inside the existing Quantum-AI application and responsive dashboard. Do not create or require a separate recorder, meeting client, companion app or replacement UI. Internal native/XPC/container components may only be components of the same Quantum-AI product/package.
- Preserve all existing user data and the ₹0 / ChatGPT Go-only / consent / delegation / no-outbound-side-effect constraints. No later phase is marked complete by mocks, prototypes or CI alone.

## Canonical execution order — founder-approved (2026-12-18)

The complete product must be delivered through the seven mandatory phases in `docs/PROJECT_ROADMAP.md`: **Phase 0** Complete repository audit → **Phase 1** Architecture and security → **Phase 2** Core integrations → **Phase 3** Meeting runtime → **Phase 4** Intelligence and conversation → **Phase 5** Reports and governance → **Phase 6** Full acceptance.

This is the current authoritative execution order and supersedes older interim phase groupings. Scope is the complete documented Quantum-AI product; capture-only or post-meeting-only is not an accepted substitute. Resume from the first incomplete dependency. Every requirement needs exact implementation/test/CI evidence and live provider/hardware evidence where applicable. Preserve ₹0 incremental spend, existing user data, single-checkout workflow, transparent AI identity, exact-event founder delegation, consent, and all security/privacy constraints. No bypasses, fake completion, unauthorized inference/model substitution, automatic outbound email or Calendar mutation. Client pilot remains blocked until all release gates pass and the founder explicitly approves.

## 2026-12-19 — Current execution state (authoritative update)

- **WKWebView bridge prototype #124:** exact head `30793decaa86e83eb75c2eade7d3a9f815da38f2`, macOS workflow #4 PASS and Foundation #978 PASS. Synthetic bundled page main frame calls the pinned XPC broker successfully; subframe, unsupported operation and external navigation are denied. This is not the production dashboard and the existing Python HTTP API routes remain a same-user bypass; issue #119 remains open.

- **ADR-0029 prototype evidence:** PR #122's narrow macOS XPC peer-code-identity test passed on macOS workflow #13 and Foundation #967 at exact head `cd331268a83109998d916f28548d95b23badcfc1`. Trusted caller accepted; distinct rogue same-user binary rejected; trusted caller accepted again after the denial. This is only a proof of the XPC primitive using ad-hoc CI signing; it does not secure the current HTTP dashboard, prove production signing/update policy, secure browser UI bridging, Keychain/Docker integration or establish operation-level user intent. Issue #119 remains OPEN.

- **Repository baseline:** local `main` was synchronized to `origin/main` at `d58a1aa5b5b2dc1dc0d0d62688781bf8bd4738a5`.
- **Founder local verification on that exact main:** `python -m pytest -q` → **510 passed, 78 subtests passed in 8.78s**; `python scripts/check_requirement_traceability.py` → **PASS** (69 normative FR IDs, 70 source requirement identifiers including duplicates, 72 crosswalk rows, 222 cited test names resolved).
- **Phase 0:** COMPLETE per the reconciled Phase 0 audit/crosswalk record. The local traceability validation above is additional current-main verification.
- **Phase 1:** IN PROGRESS. PRs #115–#118 are merged and local automated validation passes. Founder selected **YES** for ADR-0029: malicious same-user local processes are in the threat model. The OS-backed caller-isolation implementation and adversarial macOS acceptance are NOT DONE. Production authenticated delegation verifier, founder approval UI/single-use receipts, full egress/telemetry/developer-tool review, Mac Keychain acceptance, provider revocation and live consented pilot remain open.
- **Code scanning:** CodeQL is disabled / Default Setup is not configured. Zero open alerts in the stored API snapshot is not evidence of a fresh scan or continuous scanning.
- **Phase 2:** substantial code and contract coverage already exists for Hostinger Inbox/Sent read-only monitoring, bounded backfill, metadata-only indexing, Google OAuth/Calendar read-only sync, dashboard integration configuration and LaunchAgent generation. Exact live Hostinger/Google/Calendar/LaunchAgent/sleep-wake acceptance on the founder Mac remains PENDING. Issue #108 remains open for exact acceptance evidence.
- **Deployment direction:** local-first Mac runtime, persistent Docker for suitable components, host-native broker for Keychain/device access; one responsive browser dashboard as the future phone interface. No separate phone app. Cloudflare/Tunnel remote access is future work and must not be enabled before ADR-0029 local isolation and remote identity checks pass.
- **Current release:** not production-ready; CAPTURE_ONLY and no automatic external side effects remain binding. Google automated-browser sign-in rejection still blocks the current Vexa browser-provisioning route; no evasion, guest fallback or fake live-meeting acceptance is permitted.

## 2026-12-18 — Dashboard-driven Hostinger and Google setup (IMPLEMENTED / EXACT-HEAD CI PENDING)

- Related issue: #108; ADR-0027.
- Added a loopback Integrations tab with Hostinger mailbox address/username/password fields and Google OAuth Desktop client ID/secret fields.
- Hostinger credential and mailbox selection are stored in macOS Keychain. The save action starts a real read-only IMAPS sync and reports connected, backfill-pending or failed.
- Google setup launches the existing PKCE/state OAuth browser flow from the dashboard, verifies the approved account/scopes, stores the completed OAuth record in Keychain, then runs Calendar read-only sync.
- Added disconnect actions that remove only this application's local Keychain record. Google remote consent is not revoked.
- Added status API exposing only non-secret mailbox/account metadata and connection/sync status. Secrets are not written to .env, response JSON, DOM status text or logs.
- Regression tests added for Keychain mailbox metadata/credential handling, dashboard integration UI/status redaction, Hostinger success/partial state and Google OAuth success/failure.
- Exact-head Foundation and Vexa CI, local Mac UI/API tests, Hostinger credential test/backfill and live Google OAuth/Calendar sync are PENDING. This change does not enable Gmail content sync, outbound mail, Calendar mutations, meeting joining or participant-facing speech.

## 2026-12-18 — Verified activity and meeting-operation dashboard (IMPLEMENTED / CI PENDING)

- Phase: Dashboard operations visibility; related requirements FR-16, FR-45 and FR-53.
- `AppendOnlyAuditLedger.read_recent(limit)` validates the entire hash chain before returning the bounded newest events. It exports only event type, timestamp and reason code to the dashboard; meeting/delegation IDs, actor references, hashes, transcript content, email content and secrets are not returned in activity rows.
- Dashboard refuses symlinked, non-regular, shared-permission or wrong-owner audit files. Corrupt ledgers show an integrity failure instead of fabricated/partial activity.
- Dashboard now separates scheduled events whose end time has passed from completed meetings recorded by `MeetingRegistry.status='completed'`. It exposes actual completed, failed, running and approval-pending meeting counts and an operational queue from meeting records / attendance-intent states.
- Added Overview panels for pending/completed/failed meeting operations and verified audit activity.
- This is operational visibility over implemented records, not a general-purpose background task executor. Pending attendance remains blocked until existing auth/access/disclosure/consent gates pass. CAPTURE_ONLY and no external side-effect restrictions remain unchanged.
- Regression coverage added for audit chain verification/privacy, tamper detection, bounded reads, actual completion status and pending/running queue visibility. Exact-head CI and local Mac acceptance are PENDING.

## 2026-12-18 — Hostinger bounded catch-up exact-head Foundation validation (PASS; Vexa validation IN PROGRESS)

- Implementation branch head: `df8033a2eb8438db68343a546ecd36437bc882a8` (PR #107).
- Foundation workflow run #874 / run ID `50281632532`: **PASS** on that exact head. JSON contract validation, dependency installation, macOS bootstrap validation, mandatory context-file checks and **454 deterministic tests** all passed.
- GitGuardian security check on the same head: **PASS**, no secrets detected.
- Dedicated Vexa workflow run #417 / run ID `50281632460`: script validation, transparent-browser policy checks, pinned Vexa module tests/builds and patched worker-image build have passed. Patched runtime-image build/inspection, spawned workload-to-local-STT network proof and authenticated-storage contract checks are still IN PROGRESS/PENDING.
- These CI results validate repository code and disposable CI infrastructure only. Founder Mac mailbox backfill, live Google Calendar, Google sign-in, Meet transcript, physical audio and client acceptance remain PENDING/BLOCKED as already recorded.

## 2026-12-18 — Hostinger bounded multi-pass backfill (IMPLEMENTED / REGRESSION TESTS ADDED; CI PENDING)

- Phase: 2; requirements: FR-49, FR-50, FR-51 and FR-53.
- The previous one-pass monitor stopped after its per-folder page cap (up to 1,000 messages per folder) and correctly left backlog=true. Dashboard Refresh and monitor once invoked only a single pass, so a large initial mailbox backfill required repeated independent refreshes.
- Added cursor-aware HostingerMailboxMonitor.scan_until_caught_up(max_scans=...) with a strict 1–25 pass bound. It resumes persisted folder/UIDVALIDITY/last-UID cursors, aggregates counts, detects actual cursor movement (not message count alone), and terminates on no progress.
- Dashboard refresh runs at most 3 passes and reports partial status plus an actionable CLI continuation command while backlog remains. monitor once runs at most 5 passes. The new mail catch-up CLI accepts --max-scans 1–25; it returns exit code 3 if its bound is reached with backlog remaining.
- Added regression coverage for multi-pass cursor resume, no-progress termination, scan-limit validation, dashboard partial state and read-only CLI behavior.
- Exact-head CI and founder-Mac live mailbox backfill are PENDING. This change has not accessed mailbox credentials/data or modified any founder Mac state.
- Read-only IMAP, metadata-only persistence, CAPTURE_ONLY and ₹0 incremental-spend constraints remain unchanged.

## 2026-12-18 — Phase 0 FR-11/19/20/36/51 remediation (CODE + FOUNDATION CI VERIFIED)

- FR-11: introduced a typed evidence taxonomy. Raw transcript segments are recorded as participant assertions with stable evidence references, speaker labels and confidence; the system does not infer facts, decisions or commitments.
- FR-19: added an immutable founder correction API. It requires a unique existing evidence reference and founder note, marks the row founder-confirmed, appends correction history and derives decisions/open questions from the corrected classification. A source-driven `quantum-ai report correct` CLI workflow is implemented; dashboard editing remains absent.
- FR-20: added CLI negative-surface tests rejecting mail send/reply/forward/invite and Calendar create/update/delete/invite command names. Mail remains read-only IMAP; Calendar remains read-only GET/list.
- FR-36: added capture/report side-effect coverage. Full explicit call-graph spies for no model, no speech, no external send/share remain incomplete.
- FR-51: added LaunchAgent installer tests covering RunAtLoad + 3600-second monitor, dashboard port 8765, owner-only plist permissions, PATH requirement and refusal to overwrite existing plists. Mac launchctl/login/sleep-wake validation remains founder-side.
- Added tests: `test_monitor_launch_agent.py` and `test_cli_side_effects.py`; extended evidence/report tests.
- Installer hardening: now refuses a non-absolute executable path before writing LaunchAgents.
- Exact-head Foundation run `50212355387` on `956798f11a4c5b8965aa5bd656d2115ed311a562` passed 435 deterministic tests, JSON contracts and mandatory context validation. Live Hostinger/Calendar, macOS launchctl and Meet acceptance remain PENDING/BLOCKED.
- Phase 0 remains IN PROGRESS for exact source-line crosswalk, remaining FR-36 side-effect spies, PRD identifier integrity and issue/live-acceptance reconciliation.


## Foundation validation — PASS on exact head `3b3a1171847f6bafc06b09bc4d397ffb9fef558d` (2026-12-18)

- Run #803 / workflow run `50211394558`: PASS.
- JSON contracts, dependency installation, deterministic unit/integration-contract suite and mandatory context-file validation all passed.
- Deterministic suite: 426 tests passed; includes report classification/correction, CLI prohibited-side-effect command tests, LaunchAgent installer tests and existing regressions.
- This validates code and mocked/contract behavior only. It does not prove Mac launchctl installation, live Hostinger/Google APIs, live Meet admission/transcript, acoustic routes, deletion/egress acceptance or client readiness.
- Vexa authenticated Compose validation run `50211394692` is still IN PROGRESS; no Vexa pass is claimed.



## Exact-head verification — Foundation PASS (2026-12-18)

- Branch head `956798f11a4c5b8965aa5bd656d2115ed311a562`.
- Foundation run `50212355387`: PASS.
- JSON contract validation, dependency installation, deterministic tests and mandatory context-file checks all passed.
- Deterministic suite: **435 tests passed**.
- Covered in this head: conservative report evidence classification; founder report correction CLI with source/output privacy and no-overwrite checks; CAPTURE_ONLY/no-inference/no-speech assertions; prohibited email/Calendar method-surface tests; LaunchAgent plist tests; metadata-only mailbox index; Calendar GET-only sync contract.
- This is CI evidence only. It does not validate actual macOS launchctl behavior, live Hostinger/Google account access, real Meet admission/transcript, participant consent, audio/echo/latency, operational egress/deletion/retention or client pilot approval.
- Vexa authenticated Compose workflow run `50212355923` remains IN PROGRESS; its later Vexa tests/builds/STT spawned-network checks have not completed yet.


## Current capability and release boundary — 2026-12-18 (authoritative)

| Phase | Code / CI status | Live acceptance |
|---|---|---|
| Phase 0 — governance and traceability | FR-11/19/20/36/51 implementation and targeted regression coverage added. Foundation exact-head run `50212355387` passed 435 tests, JSON contracts and mandatory context checks on `956798f11a4c5b8965aa5bd656d2115ed311a562`. | Phase 0 remains IN PROGRESS for exhaustive source-line crosswalk, duplicate FR-42–FR-48 section normalization and explicit FR-28–FR-30 reserved-ID decision; CI does not close the governance phase. |
| Phase 1 — authenticated Vexa Compose | Script/policy checks, Vexa join/browser tests and module build pass in the current run. | Run `50212355923` remains IN PROGRESS: actual worker/runtime image builds, spawned local-STT network proof and authenticated-storage contract pending. Live Google automated-browser provisioning/join is BLOCKED after explicit rejection. |
| Phase 2 — Hostinger + Calendar | Read-only Inbox/Sent scan, bounded cursor/UIDVALIDITY recovery, metadata-only index, Google Calendar GET-only sync and sync-token recovery are covered by code/tests. LaunchAgent plist is tested. | Live Hostinger IMAPS scan/backfill, live Google OAuth/Calendar sync, macOS launchctl bootstrap/login/sleep-wake pending. |
| Phase 3 — delegation + consent | Exact-event delegation, identity checks, CAPTURE_ONLY, disclosure/consent/refusal/withdrawal and stop/purge logic have tests. | Real consenting internal Meet, manual host admission, exact authenticated access and remote leave are not accepted; dependent on supported authenticated Vexa path. |
| Phase 4 — transcript + report | Post-meeting Meet artifact importer, evidence report, conservative assertion classification, founder correction CLI, private DOCX/PDF/JSON export have code/CI tests. | Actual organizer-owned transcript artifact retrieval and live capture-to-report acceptance pending. Invitee-only conference discovery remains limited by Google API contract. |
| Phase 5 — audio + handover | PCM/VAD/AEC/audio-host primitives and unit/contract tests exist. | Physical device, loopback, Meet audibility, echo/latency/barge-in and founder handover acceptance pending. |
| Phase 6 — security + operations | Keychain/secret boundaries, redaction, private reports, hash-chained audit and adversarial/negative tests are partially implemented. | Full egress, cross-client isolation, retention/deletion across cache/backup, crash/restart, CPU/RAM/disk and operational zero-cost evidence pending. |

**Release:** CAPTURE_ONLY only. No participant-facing inference or speech, outbound mail, Calendar mutations, external report sharing, client deployment or pilot approval is enabled.


# Current release update — 2026-12-18 (review-fix follow-up)

## Phase 0 requirement remediation — CODE COMMITTED / FOUNDATION CI VERIFIED (2026-12-18)

- FR-11: added typed evidence kinds and conservative participant-assertion classification for transcript text. Source refs, speaker and confidence are retained; facts, decisions and commitments are not inferred.
- FR-19: added unique-source founder correction with a required note, immutable result, verified flag and append-only correction history. The source-driven `quantum-ai report correct` CLI workflow is implemented; dashboard editing remains absent.
- FR-20: added CLI negative-surface tests for prohibited mail/calendar commands. These do not substitute for network egress or full call-graph verification.
- FR-36: capture remains CAPTURE_ONLY. Some negative coverage exists, but complete no-model/no-speech/no-send/no-share spies remain open.
- FR-51: added installer tests for RunAtLoad, 3600-second interval, loopback dashboard, 0600 plists, absolute executable and no-overwrite behavior. Mac launchctl/login/sleep-wake acceptance remains pending.
- New tests: `tests/test_monitor_launch_agent.py`, `tests/test_cli_side_effects.py`; updated evidence/report tests.
- Exact-head Foundation validation passed on `956798f11a4c5b8965aa5bd656d2115ed311a562`: 435 deterministic tests, JSON contracts and mandatory context checks. Vexa validation remains in progress.

## Google CLI credential-vault correction — CODE + REGRESSION TESTS FOUNDATION-CI VERIFIED

- `google calendar-sync` and `google resolve` previously rebuilt `GoogleTokenProvider` from `QUANTUM_GOOGLE_CLIENT_ID` / `QUANTUM_GOOGLE_CLIENT_SECRET` environment variables, despite `auth-login` storing the approved client configuration and refresh token in macOS Keychain.
- Both commands now use `GoogleTokenProvider.from_vault()`, verify the approved identity where applicable, and no longer require the OAuth client secret to be re-exported in every Terminal session.
- Added CLI regression tests for Calendar sync and Meet conference resolution with empty shell credential variables.
- Code commit: `432206b4a14669c211e529a59fe47390ec4fec6f`; test commit: `e5442a54c5f76f401c69202a8a36c09409f76732`.
- Exact-head Foundation run `50212355387` passed on `956798f11a4c5b8965aa5bd656d2115ed311a562`; live Google OAuth and Calendar synchronization remain founder-Mac acceptance items.




## PR #103/#104 correctness review findings — CODE + REGRESSION TESTS ADDED; EXACT-HEAD CI PENDING

- Transcript chunk splitting now preserves boundary whitespace through an explicit evidence-ingestion option; evidence reports use stable ordering for equal timestamps so source chunk order is retained.
- Dashboard lifecycle classification now handles Google Calendar all-day events with date-only start/end values, applying the event timezone and Google Calendar's exclusive end-date convention.
- Regression coverage added: long transcript whitespace preservation, equal-timestamp chunk ordering, and all-day upcoming/past event classification.
- Implementation commits: `7cdf43d5aea7b99cd83c9f2da5884b60bfb9e3a4`, `cc5c12e897e0d566f72a31520bc5985ac50427ca`, `eb2091b0a620236d60a2b239e815b8bde04c9a27`, `95671eb0a15d4a9d689c8c1238578ba7d3752425`.
- Regression-test commits: `14b676c06abe0b5fa0bfc8ac48ef64352ac0b548`, `9d21a83285278f1fd5223d1ffb1b47aad5cdc961`, `3f3d89cfa4a5170a763ef535fe47f0c79eab0128`.
- Latest exact branch head: `3f3d89cfa4a5170a763ef535fe47f0c79eab0128`; Foundation run #778 and Vexa run #322 are IN PROGRESS. No pass is claimed yet.
- Founder Mac local run previously reported 409 tests passing on the earlier pre-review-fix head. The new regressions have not yet been executed on the original `~/Downloads/Quantum-AI` checkout.
- Live Google OAuth, calendar refresh, complete Hostinger backfill, live transcript artifact availability, Vexa meeting admission, participant-facing inference/speech and client acceptance remain unverified or blocked under ADR-0026 / CAPTURE_ONLY.

---

# Current release update — 2026-12-18 (authoritative)

## PR #106 dashboard validation correction — IN PROGRESS

- Exact PR #106 head `e6f5f59c347600c519a69656aca3b7a90dad7354` failed Foundation run #768 at test import: `tests/test_dashboard.py:434` contained a malformed line continuation. Dependency install and contract JSON validation passed; 388 tests ran but dashboard tests were not imported. The source file is corrected in a follow-up commit. Exact-head CI rerun is required; no passing claim is made.

# Current release update — 2026-12-17 (authoritative)

## Google Meet post-meeting transcript importer — IMPLEMENTED / EXACT-HEAD CI-PASSED

- PR #103 head: `2090d1d7a7a7cfc10e46f5893cc496e723471246`.
- Foundation validation #747 / run `50067220410`: PASS; 397 deterministic tests, JSON contracts and mandatory context-file validation all passed.
- Vexa authenticated Compose and transparent-browser validation #311 / run `50067220650`: PASS; script validation, prohibited-behavior checks, pinned Vexa tests/builds, actual worker/runtime image build and inspection, and spawned-workload-to-local-STT network proof all passed.
- These exact-head CI results supersede earlier #743/#306 and #396-test / CI-pending entries below. CI does not prove live Google API access or Mac acceptance.
- Current importer includes exact live read-only Calendar event revalidation, minimal field projection, organizer-scoped conference discovery, bounded Meet transcript pagination, retention and resource validation, private non-overwriting JSON output, and founder-review PDF/DOCX generation through the evidence pipeline.
- Organizer-only conference discovery is an explicit platform limitation. Invitee-only client meetings are not guaranteed to be discoverable; no scope escalation or workaround is approved.
- Live Google API acceptance on an organizer-owned founder-delegated event with an available transcript remains PENDING. Vexa automated browser provisioning/live bot joining remains BLOCKED. CAPTURE_ONLY remains mandatory; no participant inference, model calls, speech, email or Calendar mutation.

## Transcript adapter edge-case hardening — IMPLEMENTED / FOUNDATION CI-PASSED (2026-12-17)

- Participant resources now require the exact `conferenceRecords/{record}/participants/{participant}` shape; malformed or cross-conference participant paths fail closed.
- Added coverage for expired Google authorization (401), a generated transcript with zero entries (distinct from no transcript artifact), malformed participant resource names, and repeated entry-page tokens.
- The first run exposed one stale test expectation after tightening participant validation; the assertion was updated to the new safe error. Foundation validation #743 passed with 396 tests on the executable-code head; Vexa Compose validation remains in progress.

## Google Meet REST organizer-access limitation — verified (2026-12-17)

- Google's current `conferenceRecords.list` documentation states that only meetings where the authenticated user is the meeting organizer are returned.
- Consequently, the transcript importer is currently limited to organizer-accessible conference records. A founder who is only an invitee to a client/partner-organized meeting may receive no matching record even when a transcript exists.
- Treat this as an API access limitation, not a missing artifact; do not add scopes or use browser/session workarounds. Live Google API acceptance must verify an organizer-owned meeting; invitee-only import remains unsupported.

## Importer hardening follow-on — FOUNDATION CI-PASSED / VEXA CI PENDING (2026-12-17)

- Closed the stale-delegation gap: before Meet artifact discovery, the founder-invoked importer now fetches the exact Calendar event directly from the read-only Google Calendar API and fails closed if it is cancelled, missing, inaccessible, or its meeting URL / occurrence times changed.
- Added `src/quantum_ai/google_calendar_event.py` and `tests/test_google_calendar_event.py` for exact-event GET, cancellation, mismatch, deleted-event and missing-token cases.
- The importer writes its JSON artifact using exclusive create with mode 0600; the caller's parent directory is not chmodded. The earlier P1 review finding is therefore addressed in the current implementation.
- The earlier P2 stale local Calendar-cache finding is addressed by live event revalidation. Foundation validation #743 passed on exact executable-code head `cb712fb07a5b003b0182dc8dbb2686e7f73fd0ff` (396 tests); Vexa authenticated Compose validation #306 is still running. No live Google account acceptance is claimed.

# Project Status & Capability Ledger

## Google Meet post-meeting transcript artifact importer — IMPLEMENTED / CI PENDING (2026-12-17)

- Added `src/quantum_ai/google_meet_transcript_artifacts.py`: read-only Meet REST v2 conference/transcript/entry retrieval, bounded pagination and payload sizes, 30-day window enforcement, exact space and delegated occurrence matching, timezone-aware timestamps, duplicate-entry idempotency, participant-resource confinement, and distinct unavailable/empty/permission/expired-auth errors.
- Added `scripts/import-google-meet-transcript-artifact.py`: founder-invoked import requires an exact existing primary Calendar event, retained explicit attendance delegation, unchanged Calendar occurrence/link, and `--consent-confirmed`; output is a private local JSON artifact (directory 0700/file 0600). No meeting join, Calendar mutation, email or external sharing.
- Added `tests/test_google_meet_transcript_artifacts.py` covering pagination, transcript absence, permission denial, duplicate entries, malformed timestamps, 30-day expiry and resource mismatch.
- Added `src/quantum_ai/google_meet_artifact_report.py` to pass imported entries through the existing consent-gated evidence pipeline and founder-review report builder. It preserves all transcript text by splitting entries to the pipeline's 8,000-character segment limit; speakers remain unverified and no decisions/actions are inferred.
- The CLI now writes a private, non-overwriting JSON artifact and generates PDF/DOCX using the existing private report exporter (`--report-format` controls the output). The optional `reports` dependencies are required for DOCX/PDF.
- The initial importer CI passed in Foundation run #722 (383 tests), including all 9 importer tests. The report-bridge module and its new tests were committed after that run; current-head CI is pending. Live Google API acceptance is pending.
- Live Vexa browser profile provisioning remains BLOCKED by Google's automated-browser rejection. Do not rerun it or use evasion. Existing Vexa/Whisper Docker assets remain untouched.


## Release blocker update — 2026-12-17

- PR #102 / ADR-0026 records the founder's actual Google rejection of the Playwright-controlled Chromium sign-in flow. Automated Vexa browser-profile provisioning is BLOCKED; do not rerun the provisioner or alter browser identity/security signals.
- Google Meet Media API is deprecated, closed to new signups and scheduled for endpoint shutdown on 2027-01-15. Do not build against it.
- The generally available Meet REST API supports conference/participant metadata and post-meeting artifacts. Post-meeting transcript import is the next supported engineering path; it is not live bot attendance or live media capture.
- Existing Vexa Lite/Whisper containers, volumes, networks, profiles, caches and local data remain protected and unchanged.
- Live Google Meet joining, real-time transcription, speech, participant-triggered inference and client readiness remain BLOCKED / NOT VERIFIED. CAPTURE_ONLY remains the only permitted mode.



## Authenticated Vexa runtime implementation milestone — 2026-12-13

- Merged implementation: PR #62 is merged into `main` as commit `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`. The feature branch is historical; `main` is the source of truth.
- Upstream compatibility: Vexa v0.12.28 authenticated bots are supported on Compose, not Lite. Compose storage-init provisions and tests a dedicated prefix-scoped userdata account. Existing Lite containers/volumes must be preserved; no migration is performed automatically.
- Issue #58: Compose authenticated storage and human login provisioning.
- Issue #59: remove stealth plugin, fingerprint spoofing, automation masking, fake media/permission bypass and humanized input; use ordinary Playwright only and fail if platform rejects it.
- Issue #60: same-browser Google OIDC identity binding, verified email/sub, profile-generation proof and per-join revalidation.
- Issue #61: connect the validated authenticated runtime to Quantum-AI's exact-delegation CAPTURE_ONLY flow.
- Blueprint: docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md.
- PR #62 contains the code-level Compose storage gate, human profile provisioner, same-context Google OIDC PKCE flow, Keychain-HMAC receipt, 90-day receipt freshness check, pinned profile-generation binding, transparent-browser patch and authenticated-only capture integration.
- The capture runner used by the founder-approved meeting scheduler checks Compose health, signed S3 receipt/current OAuth identity, profile generation, local Whisper route and Vexa API authentication before consent and POST /bots. Guest fallback remains prohibited.
- PR #62 was merged into `main` as `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`.
- Post-merge push validation on that exact merged head passed: Foundation run #49105705625 (run #530) and Vexa authenticated Compose/transparent-browser run #49105705680 (run #160). Foundation passed JSON contracts, dependency installation, deterministic core tests and mandatory context-file validation. Vexa passed script validation, prohibited-behavior checks, pinned upstream tests, TypeScript builds, actual patched worker-image build/inspection and Compose storage-contract validation.
- Host preflight verifies the HMAC using macOS Keychain. The bot container checks restored receipt fields, expected generation and visible Google account; it does not independently verify the host HMAC.
- No Mac Docker containers, volumes, browser profiles, Google credentials, mailbox, calendar or meetings have been modified. No live Google identity or Meet acceptance is claimed.

Last updated: 2026-12-13 (PR #62 merged; Foundation + Vexa post-merge CI PASS on 8b47f76; local Mac acceptance remains pending)

Overall status: mailbox/calendar/dashboard/attendance-intent code is implemented; authenticated Vexa joining has a conditional code path behind strict Compose, identity, profile-generation, local STT, consent and delegation gates. Live Mac provisioning and Meet acceptance remain BLOCKED; NOT client-ready.


## Current release baseline — verified 2026-12-15

- Current `main` at this reconciliation: `a3f0f601bf2f4a7bdd52cca0129805965c8b50f2`.
- PR #67 participant greeting/policy helper merged as `b4ecce772eda4cdcd50f90bbc37892641c47c866`; exact PR-head Foundation run #589 and post-merge run #590 passed.
- PR #68 Google Meet participant roster merged as `639bb5b76f478809b4d80daa89560813372e9633`; exact PR-head Foundation run #592 (333 tests) and post-merge run #593 passed.
- PR #69 Phase 0 requirement-ID inventory/qualification merged as `a3f0f601bf2f4a7bdd52cca0129805965c8b50f2`; exact PR-head Foundation run #596 passed and post-merge run #597 passed.
- These are repository and CI facts only. No new Mac/Google/Meet/hardware/mailbox live acceptance is recorded.

## Evidence ledger reconciliation — 2026-12-15

- Previous status text that says PR #67 is open, PR #68 is pending, or references the old 2026-12-14 main head is superseded by this section.
- PR #67 and PR #68 are merged; PR #69 is merged. Do not reopen them for live acceptance. Founder live acceptance remains issue #27 and the relevant open issues #58–#61.
- PR #69 repaired identifier context/inventory but did not finish exhaustive per-requirement implementation/test/source-line mapping. Phase 0 remains IN PROGRESS.
- The initial 2026-12-14 status sections remain as historical evidence; this top-level release baseline is authoritative for current status.

## Capability ledger

| Capability | Status | Evidence / remaining gate |
|---|---|---|
| Product requirements, architecture, threat boundaries | DOCUMENTED | PRD, architecture, AGENTS and security docs |
| Founder-delegated role and meeting playbook | DOCUMENTED | Operating playbook |
| SIWC OAuth callback, issuer, ID-token and vault storage | IMPLEMENTED / LOCAL ACCOUNT VERIFIED | Local login completed; plan-use scope granted |
| Go inference entitlement and actual Responses request | BLOCKED / UNVERIFIED | OAuth scope is not entitlement; exact client-triggered workflow requires written OpenAI authorization and eligibility confirmation |
| Meeting lifecycle, disclosure, consent, withdrawal, handover, commitment gate | IMPLEMENTED / UNIT-TESTED | Deterministic state machine; no live meeting control |
| Lobby admission policy | IMPLEMENTED / UNIT-TESTED | Requires explicit approval from a host with verified platform identity; invitee list/display name/attendee vouch alone cannot admit. Live host identity signal and supported Admit UI are unverified. |
| Google Meet join/leave | CODE-IMPLEMENTED / LIVE ACCEPTANCE BLOCKED | Adapter can issue authenticated POST /bots only after Compose health, host-verified signed receipt/current OAuth identity, pinned profile generation, local Whisper, API auth, exact delegation, disclosure and consent gates pass; live Mac/Meet remains unverified |
| Vexa Google Meet guest-entry overlay | HISTORICAL / NOT APPROVED | Anonymous guest path is prohibited by ADR-0025. Do not build or activate; passing legacy overlay CI is not authenticated-join evidence |
| Google OAuth identity and incremental Calendar sync | IMPLEMENTED / CI-TESTED; LIVE API UNVERIFIED | Exact verified Google identity `mailtoprabhat72@gmail.com`; read-only Calendar sync stores iCalUID, recurrence, attendee response, timezone, Meet URL and sync cursor; live token reauthorization and API access remain manual |
| Google Meet participant API and founder identity monitor | IMPLEMENTED / MOCK-TESTED | Exact signed-in Google user resource matching; live account and identity semantics unverified |
| Transcript evidence pipeline | IMPLEMENTED / CI-TESTED | Consent-gated, bounded, in-memory, deduplicated final segments; withdrawal purges buffer |
| Vexa transcript bridge | IMPLEMENTED / CI-TESTED | Validates meeting identity and completed segments; prefers timezone-aware Vexa absolute timestamps, accepts current `start`/`end` and legacy `start_time`/`end_time`; live Vexa response still unverified |
| Local macOS duplex audio host | IMPLEMENTED / UNIT-TESTED; HARDWARE UNVERIFIED | Fault and stop are terminal; late callbacks after stop emit silence and skip DSP. Python callback/queue is not hard-real-time; physical device, permission, clock alignment and acoustic behavior need Mac testing |
| Offline macOS TTS | IMPLEMENTED / UNIT-TESTED; MAC UNVERIFIED | Built-in say and afconvert; no paid API/model |
| Local full-duplex/barge-in path | IMPLEMENTED / UNIT-TESTED; HARDWARE UNVERIFIED | AEC -> VAD -> queued TTS cancellation; real acoustic quality and latency unverified |
| Google Meet speech injection | PARTIAL / MANUAL ROUTE REQUIRED | Existing duplex host can output TTS; the merged integration adds a virtual loopback candidate check. Actual Meet injection remains a Mac + Meet manual acceptance test |
| Speaker attribution | PARTIAL / LIVE DIARIZATION UNVERIFIED | Vexa speaker IDs remain unverified clusters; the merged integration adds an explicit founder/platform-confirmed identity registry. No identity is inferred from display names |
| Natural conversational reasoning and participant-facing speech | BLOCKED / FAIL-CLOSED | SIWC terms prohibit another user's activity from triggering requests to the founder's account; participant-triggered inference cannot be enabled under this plan-use route. Keep speech disabled |
| Evidence-backed founder report draft | IMPLEMENTED / UNIT-TESTED | Transcript preserved with evidence refs; no unsupported semantic extraction |
| DOCX/PDF report export | IMPLEMENTED / UNIT-TESTED | Founder-only, private atomic export; automatic sending disabled |
| Hostinger Inbox/Sent monitor and mail intelligence | IMPLEMENTED / CI-TESTED; LIVE CONFIG REQUIRED | Read-only IMAPS Inbox + server-identified Sent, bounded first backfill and hourly UID/UIDVALIDITY cursor, retry-safe fetch, metadata-only index, paginated search, on-demand read-only message/PDF/DOCX/ICS extraction; live mailbox credentials, folder discovery and full backfill remain unverified |
| Local hourly monitor and operations dashboard | IMPLEMENTED / CI-TESTED (RUN  #392); MAC INSTALL PENDING | Loopback dashboard, Inbox/Sent pagination/search, on-demand BODY.PEEK message/attachment viewer bound to indexed UIDVALIDITY, Calendar agenda, exact email/Calendar reconciliation, explicit Calendar/mail attendance-intent queue, failure/backlog health; LaunchAgent installer exists but has not been installed on the Mac |
| Append-only audit persistence | IMPLEMENTED / CI-TESTED | Local hash-chained JSONL ledger; handles partial writes, lock-protected verification and strict record validation. It is not tamper-proof against an attacker rewriting the entire local ledger; not remote immutable storage |
| Client deployment | BLOCKED | Live service, platform, audio, policy and end-to-end acceptance gates remain |

## Recent verified code changes (2026-12-11)

- PR #38 merged: strict delegation validity, meeting-platform matching and report timestamp validation.
- PR #39 merged: fixed capture-runner runtime initialization before readiness snapshot; regression test covers mocked capture/poll/stop/report path.
- PR #40 merged: audit ledger completes partial writes, verifies under shared lock and rejects malformed records; CI passed.
- PR #41 merged: audio host callback faults are terminal and fail silent; CI passed.
- PR #42 merged: Hostinger-only IMAPS endpoint and bounded connection timeout; CI passed.
- PR #43 merged: unconfirmed remote Meet leave purges transcript evidence, blocks report generation, and preserves a retry path for remote leave; CI passed (183 deterministic tests).
- PR #44 merged: MIME part-count bound and HTML script/style filtering; CI passed.
- PR #45 merged: callbacks arriving after audio host stop remain silent and skip DSP/microphone queue writes; CI passed.

These are code/CI results only. They do not establish live Vexa service health, Google Meet admission, participant consent, diarization, physical AEC/barge-in, virtual audio routing, or authorized ChatGPT Go inference.

## Founder constraints

- ₹0 incremental spend; no API billing, paid services, VPS, paid meeting minutes, additional models, local models, Ollama, OMLX or model routers.
- ChatGPT Go is the sole intended reasoning brain, only where official plan eligibility and exact use are authorized.
- No meeting creation/scheduling/invites or automatic follow-up emails.
- Do not change the existing Paragonel $1B Goal automation.
- Preserve local data, caches, model assets and databases.
- AI identity must be disclosed; no impersonation; consent before capture; withdrawal stops capture and purges in-memory evidence.
- Founder approval required for pricing, scope, dates, SLAs, legal/financial commitments, hiring decisions and spend.
- Client deployment only after end-to-end verification and explicit founder approval.

## Remaining external/manual acceptance gates

1. Configure Google OAuth Desktop client and validate live OAuth/API access.
2. Deploy and pin a compatible local Vexa + zero-cost STT stack after checking available Mac resources; no automatic installation.
3. Configure and test Meet admission manually; no supported documented REST endpoint exposes waiting-room moderation.
4. Test Mac microphone/speaker permissions, selected devices, loopback routing, acoustic echo, latency and barge-in with consenting participants.
5. Obtain written OpenAI clarification and confirm Go eligibility before any participant-triggered inference. Until then, conversational response and speech remain disabled.
6. Verify speaker attribution with a supported, validated diarization source; never treat a display label as identity.
7. Run complete founder-controlled end-to-end acceptance tests and approve client pilot explicitly.


## Founder-local Vexa/STT verification evidence (2026-12-12)

The founder supplied terminal output from the configured Mac showing:
- Effective Vexa `TRANSCRIPTION_SERVICE_URL=http://vexa-lite-whisper:8000`.
- `vexa-lite` and `vexa-lite-whisper` both attached to `vexa-lite-net`.
- Docker DNS from the Vexa container resolved `vexa-lite-whisper` to its container IP.
- A request from inside the Vexa container to the Whisper `/health` endpoint returned HTTP 200.
- The upstream `make stt-smoke` test passed twice and returned a synthetic transcript.

This verifies the configured local STT endpoint and synthetic Whisper transcription only. It does **not** verify Vexa bot audio delivery, live Google Meet transcript retrieval, diarization quality or the Quantum-AI report pipeline. The read-only `quantum-ai vexa verify-local-stt` preflight was merged in PR #52 (commit `7978f24`); post-merge GitHub Actions run #265 passed all 216 deterministic tests. PR #53 (commit `abc39a0`) then merged authenticated Vexa API checks, current/legacy transcript timestamp compatibility, absolute timestamp preference, a first-final-transcript startup gate and request-vs-transcript audit events. Post-merge GitHub Actions run #267 passed all 225 deterministic tests and mandatory context-file validation. The live founder-controlled Google Meet capture and report pipeline are still unverified.

## Live-capture readiness hardening (historical implementation notes)

- Added an authenticated local Vexa API check before the capture command displays its consent/disclosure prompt.
- Added `quantum-ai vexa doctor` to verify the authenticated local Vexa endpoint and the local STT Docker route together.
- Updated transcript timestamp parsing for current Vexa `start`/`end` fields while retaining legacy `start_time`/`end_time` compatibility; conflicting dual fields fail closed.
- The capture command now waits a bounded startup interval (default 120 seconds) for its first finalized transcript segment. If none arrives, it stops the remote bot and creates no empty report.
- The transcript bridge prefers Vexa `absolute_start_time` / `absolute_end_time` when present, validates their timezone offsets, and uses relative offsets only as a documented fallback.
- Audit records distinguish an accepted bot join request from the first finalized transcript received. A successful `POST /bots` is not treated as proof of admission.
- The implementation was subsequently merged through PR #53. CI coverage is documented below; live Meet verification remains pending.

## Merged live-capture readiness hardening (PR #53)

- `quantum-ai vexa doctor` checks authenticated local Vexa API access and the local self-hosted STT Docker route without joining a meeting or exposing credentials.
- `quantum-ai meeting capture` runs those checks before displaying the AI disclosure/consent prompt.
- Transcript ingestion supports current Vexa `start`/`end` and legacy `start_time`/`end_time` offsets, preferring timezone-aware absolute segment timestamps when available.
- Capture now requires one finalized transcript segment within a default 120-second startup window. A missing transcript causes safe stop and no report export.
- Audit events distinguish Vexa join-request acceptance from the first finalized transcript; bot request acknowledgement alone is not treated as proof of admission.
- PR #53 post-merge run #267: 225 deterministic tests passed, JSON contracts passed and mandatory context files passed.

This is CI evidence only. The founder must still run `quantum-ai vexa doctor` on the configured Mac and complete a private, consented Google Meet test to validate bot admission, live transcript delivery, speaker labels and DOCX/PDF export.

## Vexa self-hosted Docker work (PR branch)

- Added a guarded bootstrap script that clones upstream Vexa outside this repository and starts its prebuilt Docker Compose stack; it does not overwrite existing Vexa data or configure hosted credentials.
- Added a deployment runbook documenting the Apache-2.0 licence boundary, local API-key vault setup, and the requirement to point `TRANSCRIPTION_SERVICE_URL` at an operator-owned STT service before enabling transcription.
- Docker startup, local STT performance, and live Google Meet capture have not been run or verified on the founder's Mac. The Mac has limited memory/disk headroom; use prebuilt images and do not use the contributor build target.

## Latest merged implementation status (main)

- Hostinger IMAPS adapter and CLI are merged; deterministic CI covers the adapter, but live mailbox login and real account separation have not been verified.
- Speaker identity registry requires explicit founder live confirmation or an authenticated platform participant resource; Vexa diarization clusters alone remain unverified.
- Audio route-check validates device availability and duplex channel presence only. It does not prove Meet receives speech; the stopped-callback guard is unit-tested only.
- Conversational inference stays disabled. Current SIWC terms state that another user's activity must not trigger requests to the authenticated user's account. Do not treat a plan-usage scope or Go subscription as permission for participant-triggered responses.


## Email-driven dynamic meeting scheduler (implementation status)

- Added bounded calendar MIME extraction for `text/calendar` and `.ics` invitations.
- Added per-calendar-UID meeting records in a local SQLite registry, with UTC-normalized event times, idempotent duplicate handling, sequence-aware rescheduling, cancellation revocation, and explicit founder approval.
- Added a local read-only email watcher that starts the capture-only runner using the exact Meet URL stored on the approved event; no fixed URL is configured.
- Added tests for distinct client links, deduplication, timezone handling, reschedule/cancellation, approval gates and per-event URL dispatch.
- Operational boundaries: the watcher is foreground/interactive, requires the Mac and local Vexa/Whisper to stay running, and currently handles one meeting at a time. Participant consent and manual host admission remain required. No autonomous speaking or paid cloud fallback is introduced.
- CI and merge status must be checked on the PR before this work is considered complete.

## Vexa Google Meet guest-entry compatibility (2026-12-13)

- Live browser screenshots showed the Vexa v0.12.28 bot on the signed-out
  Google Meet landing page with a separate **Continue as guest** control.
- The v0.12.28 anonymous join source waited for a name input before clicking
  that control. The name input therefore never appeared and the bot never
  reached the meeting's waiting room.
- Feature branch
  `fix/vexa-google-meet-guest-entry-v0128` adds a version-pinned patcher and
  an explicit guest-entry transition. It first checks for the existing
  direct-name layout; otherwise it clicks only **Continue as guest** through
  Vexa's humanized interaction path, then waits for the name field. It never
  substitutes **Sign in with Google**.
- CI runs #49063179570 (PR) and #49063175125 (push) both passed on
  the final source revision: patcher idempotence, complete `@vexa/join`
  test suite, TypeScript build, thin overlay Dockerfile and script validation.
  Quantum-AI deterministic CI run #49063179641 also passed. PR #56 was
  squash-merged into main as commit d23de58c21f14f593ba44fc9db535d8ed26cf4dd.
  These are CI results, not a live Meet acceptance test.
- The build helper is designed to create a thin overlay on the exact running
  Vexa Lite image and copy only the compiled join module. It skips the
  optional non-Google-Meet Hugging Face cache warm step; it does not replace
  the running container automatically or delete any volumes.
- **Not yet live-verified:** the overlay has not yet been built or activated
  on the founder's Mac. A fresh, consented internal meeting must verify
  guest selection, name entry, manual host admission, finalized transcript
  delivery, safe stop and private report export.
- CAPTURE_ONLY remains mandatory. No inference, participant-facing speech,
  autonomous decisions or external actions are enabled by this patch.


## 2026-12-13 architecture decision — implementation not yet verified

ADR-0023 is accepted for implementation. The selected Google identity is
`mailtoprabhat72@gmail.com`; Google Calendar is the canonical schedule.
Hostinger `contact@prabhat.online` is the primary client-context mailbox;
Google Gmail is optional read-only enrichment. Monitoring is permitted, but
attendance remains explicitly delegated per event occurrence. The Vexa
authenticated browser identity must match the verified OAuth identity. The
first runtime remains Mac-only and zero incremental spend; phone/cloud are
deferred. Unknown lobby entrants require a human host decision. Outbound
email and Calendar mutations remain disabled pending a separate explicit
authorization decision.

**Status:** ADR-0023 and operating documentation are recorded. Read-only Google Calendar sync and exact Google OAuth identity-binding code have been added on PR #57; Foundation validation CI run #286 passed, including the new deterministic tests. Gmail sync, authenticated Vexa browser provisioning, continuous local service, local control surface and per-event delegation UI remain NOT IMPLEMENTED. Live Google API/account identity and live Meet behavior remain UNVERIFIED.


## 2026-12-13 — hourly Inbox/Sent monitor and local dashboard foundation

- Hostinger folder discovery and incremental Inbox/Sent reader: IMPLEMENTED / CI-VERIFIED (Foundation run #361 passed). Actual source folder and message UID are retained through meeting extraction and the local event registry.
- UID/UIDVALIDITY cursor handling and bounded backfill: IMPLEMENTED / UNIT-TESTED; live Hostinger folder metadata and a large mailbox backfill remain unverified.
- Metadata-only local mailbox index and meeting candidate extraction: IMPLEMENTED / UNIT-TESTED; live client-mail extraction quality remains unverified.
- Loopback-only dashboard: IMPLEMENTED / CI-PENDING; local browser/live data acceptance remains unverified.
- Keychain storage for Hostinger password and Google OAuth client configuration: IMPLEMENTED / CI-TESTED; founder-side Keychain configuration has not been run.
- Hourly macOS LaunchAgent installer: IMPLEMENTED / CI-PENDING; it has not been installed on the founder's Mac.
- Google Calendar incremental sync, verified Google identity and iCalUID persistence/migration: IMPLEMENTED / CI-TESTED in Foundation run #361; live OAuth/API sync remains unverified.
- Per-event attendance mode controls, authenticated Vexa browser profile, automatic join execution, lobby controls and end-to-end Mac acceptance: NOT IMPLEMENTED / NOT VERIFIED.
- Participant-facing speech: BLOCKED / DISABLED; current mode is CAPTURE_ONLY.
- Outbound email, replies, forwarding and calendar invitations: DISABLED by decision; founder sends manually.

The dashboard distinguishes Calendar-confirmed meetings from email-derived proposals. Inbox/Sent content never authorizes attendance. The founder must explicitly select an exact event occurrence and attendance mode before any future automatic join may proceed.


## Authenticated Vexa join gate — ADR-0025

Exact Vexa v0.12.28 source review confirms that authenticated mode restores a saved
browser profile from S3 userdata and writes profile changes back on teardown.
The current Vexa Lite self-hosted storage sidecar issue remains unresolved from
founder-provided terminal evidence. The Vexa browser module also contains stealth
plugin and fingerprint-spoofing behavior. These must be removed and retested
before use as a transparent company representative. Google OAuth identity is
verified, but it is not yet cryptographically tied to the Vexa browser profile.
Authenticated joining therefore remains **BLOCKED / NOT ENABLED**. No guest
fallback will be used.


## Earlier branch verification (superseded) — 2026-12-13

- PR #57 Foundation validation run #335: **PASSED** — project installation, deterministic core suite (**258 tests**, all passed), mandatory context-file validation.
- The previous run #334 failure was isolated to a search-test fixture using the wrong word form (`proposed` vs subject `proposal`); corrected fixture is covered by the passing run #335.
- The separate Vexa Google Meet guest-entry workflow run #72 is not evidence of authenticated Vexa joining and must not be treated as such.
- This remains a draft, unmerged, undeployed PR. Hostinger mailbox access, Google OAuth reauthorization, live Calendar sync, browser profile provisioning/identity correlation, and an end-to-end Meet remain unverified.


## 2026-12-13 — PR #57 mailbox, Calendar, dashboard and reconciliation continuation

- Branch: `feat/google-calendar-mail-monitoring-authenticated-join`; PR #57 remains OPEN / DRAFT / UNMERGED.
- Hostinger Inbox + actual Sent folder reader: IMPLEMENTED / CI-TESTED. Uses read-only IMAP, bounded first backfill and per-folder UIDVALIDITY cursors. A failed scan is visible as failed without persisting server error details.
- Mail index + viewer: IMPLEMENTED / CI-TESTED. Sender, recipients, subject, date, attachment metadata and source UID/folder persist; body and extracted attachment text are fetched on demand in memory, not stored in the index.
- Google Calendar: IMPLEMENTED / CI-TESTED. Stores Calendar iCalUID; old SQLite databases receive a non-destructive column migration.
- E-mail to Calendar reconciliation: IMPLEMENTED / CI-TESTED. Match only on iCalUID and exact start/end occurrence instants; otherwise mark mail-only, ambiguous or time mismatch. Do not merge by subject/client name.
- Dashboard: IMPLEMENTED / CI-TESTED in Foundation run #404. Loopback-only, Overview, searchable/paginated Inbox and Sent, on-demand read-only message/attachment viewer, Meeting Pipeline, future Calendar schedule, Calendar/mail attendance queue, reports placeholder and system health.
- Attendance Queue: IMPLEMENTED / CI-TESTED AS LOCAL INTENT STORAGE ONLY. Supports WITH_FOUNDER / ON_BEHALF for Calendar events and complete mail-only invitations; extracts ICS attendee emails; blocks missing Google identity access; rejects missing Meet link/time, overlapping events, and flags changed/cancelled/rescheduled events. It does NOT launch Vexa.
- macOS LaunchAgent installer: IMPLEMENTED / CI-TESTED AT SOURCE LEVEL; NOT INSTALLED / NOT LIVE-VERIFIED on the founder's Mac.
- Earlier Foundation validation: run #394 **PASSED** — installation, 275 deterministic tests, JSON-contract checks and mandatory context-file validation. Later access-proof hardening and final documentation were revalidated in runs #407 and #408.
- Authenticated Vexa session and automatic join: BLOCKED / NOT ENABLED. Existing local VersityGW sidecar issue is unresolved, Vexa browser stealth/fingerprint spoofing must be removed, and browser identity is not yet proven equal to the OAuth identity.
- Live Hostinger scan, Google OAuth/Calendar access, full mailbox backfill, dashboard runtime, launchd service, local Vexa and consented Meet acceptance: NOT VERIFIED.
- No Mac commands, local Docker operations, e-mail sends, calendar mutations, meeting invitations, Vexa bot starts, merges or deployment were performed in this continuation.

Do not enable attendance until ADR-0025 gates pass on the actual Mac. Keep the PR draft and unmerged.


## 2026-12-13 — mail-only attendance queue and on-demand mailbox viewer

- Attendance Queue now allows the founder to explicitly select a complete mail-only Inbox/Sent meeting invitation as well as a Calendar event. This is per-invitation founder confirmation; it does not alter Calendar or start a Vexa bot.
- ICS parsing extracts attendee e-mail addresses for context only. **Regardless of what an ICS attendee/organizer field says, a mail-only attendance intent remains `queued_blocked_access`** until access is independently verified from Google Calendar or authorized meeting-space membership. E-mail never proves Meet admission. No invitation is sent automatically.
- Mail-only intent requires a canonical Meet URL and explicit timezone-aware start/end. It has the same overlap, expiry, revoke and source revalidation rules as a Calendar intent.
- Dashboard mail-only attendance buttons are wired to the local `delegate-email` endpoint. Mail viewer is wired to one on-demand read-only `BODY.PEEK` request using exact indexed folder/UID and live UIDVALIDITY verification; message body and attachment text remain transient.
- Foundation run #376 passed 271 tests before the on-demand viewer/wiring additions; it is superseded by the later full passing runs #407 and #408.
- Authenticated Vexa join remains BLOCKED / NOT ENABLED under ADR-0025. The Attendance Queue stores intent only and never starts a bot.


## Current PR #57 verification — 2026-12-13

- Latest branch HEAD at this update: `c15acf22b296eca9b3dfffa129e6e5251a9bdab2`.
- Foundation workflow run #394: **PASSED** — package/dependency install, JSON contracts, **275 deterministic tests**, mandatory context-file checks.
- The tested dashboard controls include explicit mail-only selection and revocation routes; the on-demand viewer reuses the indexed folder/UID and the monitor validates stored UIDVALIDITY before reading with BODY.PEEK.
- PR #57 remains OPEN / DRAFT / UNMERGED. No local Mac credential entry, Hostinger scan, Calendar reauthorization, LaunchAgent install, Vexa rebuild, bot start, meeting creation, invitation send or deployment occurred.
- Authenticated Vexa joining remains BLOCKED under ADR-0025; no guest fallback or participant-facing speech is enabled.


## PR #57 latest access-control hardening — 2026-12-13

- Latest branch HEAD: `bd36d8944c32b43080024635c9dd5afe7be2d218`.
- Foundation validation run #404: **PASSED** — package/dependency install, JSON contracts, **278 deterministic tests**, mandatory context-file checks.
- Google Calendar access check now treats organizer ownership as sufficient; an attendee is sufficient only when Google Calendar `responseStatus=accepted`. `needsAction`, `tentative`, `declined`, missing response status and bare attendee e-mail strings do not pass.
- E-mail/ICS is untrusted meeting context and never proves Meet access. Selecting a mail-only invitation records an intent as `queued_blocked_access`; it cannot enable a join on its own.
- A mail invitation with an iCalUID already present in Calendar must use the Calendar queue when the exact start/end match. A same-UID/different-time or ambiguous Calendar occurrence is blocked from mail-only selection.
- Attendance Queue remains local intent storage only. It does not launch Vexa. Authenticated Vexa join, profile/storage repair, stable browser/OAuth identity binding, lobby host controls and actual Mac live acceptance remain BLOCKED / NOT VERIFIED.
- Separate Vexa guest-entry overlay workflow is CI-passed but is not authenticated-join proof.
- PR #57 remains OPEN / DRAFT / UNMERGED. No Mac credentials, local Docker containers, mailbox, calendar, invitations, meetings or deployments were changed.


## PR #57 final CI verification — 2026-12-13

- Latest PR head before this status update: `fdcdcd17c296754f5d725581034add1acf4e7d49`.
- Foundation validation run #407: **PASSED** — dependency installation, JSON-contract validation, **279 deterministic tests**, and mandatory context-file validation.
- Access-preflight rules: Google Calendar organizer is accepted; a Calendar attendee must have `responseStatus=accepted`. `needsAction`, `tentative`, `declined`, missing status and bare e-mail strings do not pass.
- E-mail/ICS attendee or organizer fields do not prove that Google Meet will admit an account. Mail-only attendance choices remain `queued_blocked_access`; an exact iCalUID/start/end match must be selected through Calendar, while a same-UID/time mismatch or ambiguous event is blocked.
- Attendance Queue writes/revokes local intent only and never starts Vexa. Authenticated Vexa join remains BLOCKED by ADR-0025.
- PR #57 remains OPEN / DRAFT / UNMERGED. Live Mac Hostinger/Google tests, LaunchAgent installation, authenticated browser profile, sidecar repair, identity correlation and consented Meet acceptance remain unverified.


## PR #57 Calendar source consistency guard — 2026-12-13

- Foundation run #407: **PASSED**, 279 tests. Mail-only selections are always recorded as `queued_blocked_access`; ICS attendee or organizer fields are not Meet admission proof.
- Mail-only selection is blocked if its iCalUID is already represented by a cancelled Calendar record, or if the UID is ambiguous or time-mismatched. Exact active iCalUID/start/end matches must be selected from the Calendar queue, where organizer ownership or `responseStatus=accepted` is the access proof.
- Old Calendar DB schema without the `calendar_uid` migration fails closed with an explicit instruction to sync/migrate Calendar before checking mail-only UID collisions.
- Authenticated Vexa bot join remains disabled; no bot is started by Attendance Queue. PR #57 remains draft/unmerged.


## PR #57 latest verification — 2026-12-13

- Latest documentation and code HEAD before this status entry: `7d59ce1110ef52d266a811e770628e5da6865457`.
- Foundation validation run #411: **PASSED** — package/dependency installation, JSON-contract validation, **279 deterministic tests**, and mandatory context-file validation.
- Vexa overlay workflow #148: **PASSED** — pinned v0.12.28 overlay patch is repeatable; join-module tests, TypeScript build and thin-overlay Dockerfile validation pass. This does not verify authenticated profile restoration or a live Google Meet.
- Access boundary: Calendar organizer or attendee with `responseStatus=accepted` only. E-mail/ICS fields never prove Meet access; mail-only intents stay `queued_blocked_access`. Exact UID/time matches use Calendar; same-UID time conflicts and ambiguity are blocked.
- PR #57 remains OPEN / DRAFT / UNMERGED. No local Mac credentials, containers, Hostinger scan, Google reauthorization, LaunchAgent installation, Vexa profile, bot, meeting or invitation were changed.


## PR #57 final current-head verification — 2026-12-13

- Current head at verification: `7d59ce1110ef52d266a811e770628e5da6865457`.
- Foundation workflow run #411: **PASSED** — dependency installation, JSON contract validation, **279 deterministic tests**, mandatory context-file validation.
- Vexa overlay workflow run #148: **PASSED** — guarded patch validation, exact Vexa v0.12.28 checkout, idempotent overlay application, join-module tests, TypeScript build and thin Dockerfile validation. This validates the overlay build only; it does not establish authenticated Google profile persistence or a live Meet join.
- PR #57 remains OPEN / DRAFT / UNMERGED. The branch includes the Inbox/Sent monitor, Google Calendar incremental sync, dashboard, on-demand read-only message viewer, event reconciliation, explicit local attendance intents, and documented blockers.
- No founder Mac credentials were entered; no Hostinger/Google live sync, LaunchAgent installation, Vexa Docker rebuild, authenticated browser provisioning, bot start, meeting creation, invitations, merge or deployment occurred.
- Authenticated Vexa join is still blocked by the local S3/VersityGW compatibility issue, the Vexa stealth/fingerprint-spoofing code that must be removed, missing supported proof tying browser identity to the selected Google account, and unverified live host/lobby/consent operation.


## PR #57 authenticated-join fail-closed correction — 2026-12-13

- The previous `VexaClient.join_google_meet` implementation could POST `/bots` after ordinary delegation/readiness checks, without proving that the Vexa browser profile had been restored or that its Google identity matched `mailtoprabhat72@gmail.com`. That was inconsistent with ADR-0025.
- The adapter now refuses bot creation with an explicit authenticated-identity blocker and does not send `POST /bots`. A regression test asserts that the request is never issued. This is a safety correction, not an authenticated-join implementation.
- The Vexa guest-entry overlay is anonymous-only and does not meet the project requirement. Its documentation now explicitly says **DO NOT BUILD OR ACTIVATE**; its passing workflow is only a source/build compatibility check and is not approved for runtime use.
- Latest Foundation validation run #414 and Vexa overlay workflow #151 were started for the code correction. The subsequent documentation commit will trigger fresh checks; record their final results before changing PR review state.
- PR #57 remains OPEN / DRAFT / UNMERGED. Authenticated profile provisioning, local storage sidecar repair, stable Google browser identity verification, compliant non-evasive Vexa join behavior and consented live Mac acceptance remain release blockers.


## PR #57 upstream Vexa compatibility finding — 2026-12-13

- Upstream Vexa v0.12.28 authenticated-bots documentation explicitly says authenticated mode is **not available on Lite**. The current Quantum-AI runtime uses Vexa Lite; a healthy VersityGW recording sidecar does not enable browser userdata provisioning.
- The upstream authenticated flow is documented for Compose: human `make login` provisioning, dedicated `BOT_USERDATA_S3_PATH`, `BOT_AUTHENTICATED=true`, and separate prefix-scoped `BOT_S3_*` credentials. The Lite Makefile only creates the recording bucket and does not run the Compose scoped-userdata initialization path.
- This is an upstream deployment-surface incompatibility, not merely a bad local password or a single missing environment variable. A custom Lite fork would require its own implementation and live acceptance; do not claim it is supported.
- The no-guest policy and non-evasive browser requirement remain absolute. PR #57 stays draft; no Vexa image or container was built, activated, restarted or deleted.


## Mandatory roadmap governance (2026-12-14)

- **Required entry point for every task:** [`docs/PROJECT_ROADMAP.md`](PROJECT_ROADMAP.md). Every implementation, bug fix, integration, documentation, test, release or operations task must first read the roadmap and the applicable normative requirements/blueprint/ADR.
- Every task must identify its phase and requirement IDs, implement against the source contract, run relevant tests, and update the roadmap plus all affected existing documents in the same change set.
- Record exact commands/results, commit, PR and CI evidence. Code or CI does not establish live Mac/Google Meet/hardware acceptance.
- Resume from the first incomplete dependency. Never mark a phase complete from partial evidence; preserve all existing data, credentials, Docker volumes and the Paragonel $1B Goal automation.
- Current roadmap baseline: Phase 0 IN PROGRESS; Phases 1–6 have implementation in place to varying degrees but required live/operational acceptance remains pending; Phase 7 BLOCKED. See the roadmap for per-phase scope and exit evidence.
- This governance update creates no new runtime acceptance claim and does not change the CAPTURE_ONLY boundary.

## Phase 0 CI follow-up — 2026-12-14
- PR #64 CI run #49301283990 exposed one wall-clock-sensitive dashboard test fixture (319/320 passed). The fixture used a fixed 2026-12-14 10:00 Asia/Kolkata meeting time, which was no longer upcoming at CI execution time.
- The test fixture is now generated relative to the test clock in Asia/Kolkata. Production code is unchanged. Updated test commit: `3d16f17399cab548d1b2e075ba4bfa3a9cd5c8f0`.
- Superseding result: Foundation validation run #49306196711 (run 553) passed on final PR head `97d753708ffd956825d1505f05ecb2da1a4201c5`, including all 320 deterministic tests and mandatory context-file validation. PR #64 merged to `main` as `47407cbe1a950f0cf2c7352863fa9d75c2470ca3`. No runtime/live acceptance is implied.

## Phase 0 requirement traceability audit — 2026-12-14
- Added `docs/requirements/TRACEABILITY_MATRIX.md` as the first grouped mapping of functional requirements FR-01–FR-27 and FR-31–FR-68 plus unnumbered NFRs to implementation evidence, CI and live acceptance.
- The audit identified duplicated FR-42–FR-48 identifiers with conflicting meanings, missing FR-28–FR-30, unnumbered NFRs and insufficient test-function-level traceability. These are real PRD governance defects; no identifiers were silently changed.
- PR #65 CI run #49306574432 (run 555) passed all validation steps. Merge pending.
- Phase 0 remains IN PROGRESS; live Mac/Google/Meet and hardware gates remain pending.

## Phase 0 source-path and issue reconciliation — 2026-12-14
- Requirement matrix expanded with verified current-main source paths and one exact test function; full test-function-level coverage remains outstanding.
- Issues #58–#61 now explicitly supersede stale Draft/not-merged notes: PR #62 merged at `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`; post-merge Foundation #49105705625 and Vexa #49105705680 passed. Founder-side live acceptance remains pending.
- PRD ID integrity defect recorded: duplicate FR-42–FR-48, absent FR-28–FR-30, and unnumbered NFRs. No renumbering performed.
- PR #65 run #49306574432 passed on earlier head; fresh run #49307501815 was in progress before latest matrix updates. Verify final head.

## Phase 0 test-function mapping — 2026-12-14
- Traceability matrix now enumerates exact test function names from current-main Calendar, mail, transcript, capture, consent, identity, audio, report, policy, audit and dashboard suites.
- Full exhaustive requirement-to-test/line mapping remains outstanding. Live acceptance remains separate and pending.
- Issues #58–#61 status history reconciled by explicit addenda: PR #62 merge SHA and post-merge Foundation/Vexa workflow passes recorded.
- Next Phase 0 action: controlled FR identifier normalization and cross-reference updates; do not advance Phase 1 as if Phase 0 has exited.

## Authenticated Vexa spawned-bot STT runtime — 2026-12-14
- PR #63 merged to `main` as `5b741511ff98054ade8bbf460add884cb9c660f9`; branch reconciled with current main before merge.
- Foundation run #49333002349 and Vexa authenticated Compose run #49333002222 passed on exact PR head `29b4a7876a137390d3be6e71dc1859f8b7490141`. CI compiled scripts, ran upstream join/browser tests, built patched bot/runtime images and passed real Docker spawned-workload connectivity across isolated primary and STT networks.
- Whisper helper now targets a dedicated `quantum-ai-stt` network and preserves its original `vexa-lite-net` attachment. No founder Mac containers, networks or volumes were changed by this work.
- Code/CI complete for this slice. Live Mac provisioning, authenticated profile restore/write-back, actual local Whisper route, Google Meet admission/consent, finalized transcript and private report remain unaccepted.
- Phase 0 remains IN PROGRESS; this Phase 1 code merge does not waive the Phase 0 governance exit criteria.


## Participant identity and time-aware interaction implementation — in progress

- Added FR-69–FR-72 to the PRD for verified participant identity, consistent name propagation in Quantum-AI outputs, meeting-timezone greetings and natural turn-taking.
- Reuses the existing `SpeakerAttributionRegistry`; identity must be grounded in an authenticated participant resource or explicit founder confirmation. Display names/voice alone are not identity proof.
- Added deterministic `meeting_interaction.build_participant_greeting` and focused unit tests. It formats first-contact greetings in the meeting IANA timezone and re-evaluates the existing deterministic join policy against the exact meeting delegation and runtime readiness snapshot, including consent, disclosure, zero-cost and official Go inference authorization. It performs no model inference or TTS.
- CAPTURE_ONLY remains silent. Natural participant-triggered reasoning/speech remains blocked until official provider authorization and eligibility are established.
- Foundation CI run #49446823821 (run #588) passed on exact head `9bc061cbde331317d85021e1391b6374c7d5ffdc`: JSON contract validation, dependency installation, all 331 deterministic unit tests and mandatory context-file validation passed. The preceding run #587 exposed two test-fixture expiry errors; the fixture was corrected to bind delegation validity to each test clock, then the full suite passed.
- PR #67 remains open pending final exact-head checks/merge. These are CI results only; no live Meet, diarization, Mac audio or participant-facing speech acceptance is claimed.


### PR #67 — verified participant identity and meeting-local greetings — merged 2026-12-15

- PR #67 merged to `main` as `b4ecce772eda4cdcd50f90bbc37892641c47c866`.
- Foundation PR validation run #589 passed on exact PR head `ed09fbd51fe2d69feae09dc12566920c8e662b4d`: 331 deterministic tests, JSON contracts, dependency installation and mandatory context-file validation. GitGuardian passed on the same head.
- Post-merge Foundation validation run #590 (`49446984909`) passed on exact merge commit `b4ecce772eda4cdcd50f90bbc37892641c47c866`.
- The first CI attempt (#587) exposed two test-fixture errors because test clocks advanced beyond the fixture delegation expiry. The fixture now creates a delegation window around each test clock; the full 331-test suite passed on the subsequent exact PR head.
- FR-69: identity mapping continues to require authenticated platform participant resource or explicit founder confirmation; diarization IDs alone remain unverified.
- FR-70: verified labels already flow into consent-gated transcript evidence and founder report. End-to-end participant context/dashboard propagation is not yet wired or live-validated; this remains an implementation/acceptance follow-up rather than a claimed pass.
- FR-71: deterministic greeting helper uses the explicit meeting IANA timezone and timezone-aware clock; unit tests cover local conversion, dayparts, neutral late-night greeting and invalid inputs.
- FR-72: helper re-evaluates the existing exact-meeting delegation/readiness policy. CAPTURE_ONLY and NOTES_ONLY cannot greet or speak. No LLM or TTS was added. Participant-triggered conversational reasoning remains blocked pending official provider authorization and eligibility.
- No Mac containers, Google profile, local databases, credentials or live Meet sessions were modified or tested by this remote change.


## Google Meet participant roster — code added, CI pending

- Extended the read-only Google Meet participants adapter to return a bounded, sanitized participant roster alongside the existing founder-presence observation.
- Each roster entry carries the Meet participant resource name, display label, identity kind and exact signed-in Google user resource ID when available. Anonymous/phone/display-name-only entries are not identity-verified.
- No automatic diarization-cluster-to-person mapping was added; that still requires the existing authenticated resource mapping or explicit founder confirmation.
- Added roster tests for signed-in user identity, anonymous display labels, malformed cross-conference resource names and pagination.
- Change is on `feat/meet-participant-roster`; CI/PR pending. No live Google API/Meet session has been run.


### PR #68 — Google Meet participant roster — merged 2026-12-15

- PR #68 merged to `main` as `639bb5b76f478809b4d80daa89560813372e9633`.
- Foundation PR validation run #592 passed on exact PR head `cd0d9560d730fed39e8d7362002c8a28dc8ac655`: 333 deterministic tests, JSON contract validation, dependency installation and mandatory context-file validation. GitGuardian passed on the same head.
- Post-merge Foundation validation run #593 (`49447414554`) passed on exact merge commit `639bb5b76f478809b4d80daa89560813372e9633`.
- The read-only Google Meet participant API now returns a bounded roster with participant resource name, sanitized platform display label, participant kind and stable Google user resource ID where the API provides one.
- Anonymous, phone and display-name-only entries remain identity-unverified. Malformed/cross-conference resource names are omitted. Diarization clusters are not automatically mapped to roster participants.
- This is code/CI evidence only. Live Meet API access, roster refresh cadence, actual participant identity semantics and explicit roster-to-speaker mapping remain pending founder-side acceptance.


## Phase 0 identifier inventory repair — 2026-12-15
- Created an auditable FR inventory in `docs/requirements/TRACEABILITY_MATRIX.md` covering FR-01–FR-72.
- Kept reused FR-42–FR-48 identifiers intact but qualified each duplicate with its original ADR section; no silent renumbering or semantic rewriting.
- Kept FR-28–FR-30 as reserved gaps pending a source/product-owner decision; no invented requirement text.
- Participant-intelligence FR-69–FR-72 and merged roster PR #68 are now represented in the Phase 4 mapping.
- Requirement-level implementation/test crosswalk is still being completed; Phase 0 remains IN PROGRESS.


## FR-69/FR-70 identity provenance enforcement — 2026-12-15
- Evidence ingestion rejects arbitrary free-form speaker labels. A confirmed `SpeakerIdentity` with supported attribution basis, stable participant resource and confirmation source is required.
- Verified mappings are represented with participant resource reference and attribution basis in evidence pipeline context and founder-report participant context. Unmapped speakers remain `Unverified speaker`.
- Dashboard snapshot has an explicit `participant_context` array and verified-participant count. It remains empty until a trusted live mapping source is wired; platform display names alone are not promoted.
- CI pending. No live Google Meet identity mapping or client acceptance is claimed.


## FR-70 report-export provenance correction — 2026-12-15
- DOCX/PDF export now renders the `MeetingReport.participant_context` collection through the shared section builder, matching Markdown output. Each row retains display label, participant resource reference and attribution basis.
- The JSON export importer deliberately does not accept a caller-supplied `participant_context` field: imported JSON cannot self-assert verified identity provenance. Verified context must originate from the consent-gated evidence pipeline and trusted speaker registry.
- Added a regression test for the shared DOCX/PDF section data. CI pending; no live transcript or client acceptance is implied.


## Local report library — implementation submitted 2026-12-15
- Added loopback-only `GET /api/reports` metadata endpoint and Reports tab for local private DOCX/PDF artifacts.
- Existing report files are not modified, moved or deleted. No content-serving or download route is exposed.
- Default path: `~/.local/share/quantum-ai/reports`; override: `QUANTUM_REPORTS_DIR`.
- CI and founder Mac dashboard acceptance pending.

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


## Report library and participant roster delivery — 2026-12-15
- PR #71 merged `e9c8819313542ac940039f6c72b2c1bb3cf4fab8`; Foundation #603 and post-merge #604 passed. Free-form speaker labels can no longer establish identity.
- PR #73 merged `6cb2ab25ecb8f65cf2d2c15e03042dc10a485785`; Foundation #606 and post-merge #607 passed. DOCX/PDF retain registry-backed participant provenance.
- PR #74 merged `27185599b24fdc3a83892862c399a064cd45d6d2`; Foundation #608 and post-merge #609 passed. The loopback dashboard indexes private DOCX/PDF metadata only.
- PR #75 merged `39725cb66971bb5768526df44738f671680a788c`; Foundation #610/#611 and authenticated Compose #197/#198 passed. Capture and JSON export now default to the private dashboard report directory.
- PR #76 merged `0d2af1d6165b267bd63d3fa63bafc9687212a49d`; Foundation #614 and post-merge #615 passed. Read-only Meet roster is connected to consented capture and private report output.
- These are code and CI results. Live Google OAuth, Meet roster, authenticated Vexa profile restore/write-back, host admission, consent, actual transcript delivery and founder Mac acceptance remain separate and unverified.
- Current permitted mode remains CAPTURE_ONLY. The product does not speak to participants or run participant-triggered model inference.

## Test-suite deduplication correction — 2026-12-15
- Removed a duplicated `test_platform_roster_is_rendered_as_metadata_not_speaker_attribution` method definition in `tests/test_report_export.py`. Python's class definition had silently replaced the first method with the second; one test was being counted, not two.
- Added explicit Markdown report coverage for platform roster separation from verified speaker attribution.
- CI pending.

## Phase 0 positive/negative test crosswalk — first pass
- Added exact test-function references for positive and negative/fail-closed behavior across FR-01–FR-72.
- Explicit gaps remain for fact/decision classification, report correction UX, outbound side-effect negative tests, cross-client isolation and LaunchAgent scheduling. No requirement was marked accepted from adjacent tests.
- Exact source line ranges and full live acceptance evidence remain outstanding.


## Live roster dashboard surface — implementation submitted 2026-12-15
- Added a local-only ephemeral roster bridge from the consented capture process to the dashboard. Only display label, participant kind and presence of a signed-in Google user resource are published; Google resource IDs and capture session IDs are excluded.
- Dashboard has a separate Live Google Meet participants panel refreshed every five seconds via a dedicated loopback endpoint. It labels roster entries as platform display metadata, not speaker attribution.
- Capture clears its session state on stop; snapshots expire after 45 seconds without refresh. State directory/file permissions are owner-only.
- CI and founder Mac acceptance pending.


## Live roster dashboard delivery — 2026-12-15
- PR #80 merged `ec2ef734f836aaf2c6646805f5ad3f072c795f1b`.
- Foundation run #624 passed on PR head `bc204789`; post-merge run #625 passed on main `ec2ef734`.
- The local dashboard displays a separate live participant roster panel. Capture publishes only sanitized display metadata to an owner-private ephemeral state file; it clears on stop and expires after 45 seconds without refresh.
- No participant name is assigned to a diarization cluster automatically. CAPTURE_ONLY remains silent. Live Mac/Google OAuth/Meet acceptance remains pending.


## Release baseline and remaining traceability gates — 2026-12-15
- Current documentation baseline is PR #81 merge commit `b54e4c86bfa7506f9ee01a3b48137708a728f9b9`; its Foundation run #626 passed and post-merge run #627 passed.
- Phase 0 remains IN PROGRESS. The FR-01–FR-72 positive/negative crosswalk is a first pass; exact source line ranges for all referenced tests, explicit gap resolution and issue/acceptance reconciliation are not complete.
- The verified participant-context dashboard field and the live platform roster panel are separate. Platform display labels are not speaker identity evidence.


## Private report retrieval — implementation submitted 2026-12-15
- Dashboard report metadata is now paired with direct DOCX/PDF downloads.
- Download resolution is basename-only and confined to the configured reports directory. Symlinks, path traversal, non-report formats, non-regular files and group/world-readable files are rejected. Opened descriptors are rechecked and files are streamed with attachment disposition.
- Exact-head CI pending. No live Mac report generation is claimed.


## Founder-confirmed speaker mapping hardening — implementation submitted 2026-12-15
- Closed a trust-boundary gap: the evidence pipeline previously accepted any directly constructed `SpeakerIdentity` dataclass. It now requires the registry-issued in-process proof token.
- Added an explicit founder terminal confirmation path when a new diarization cluster appears and a current roster is available. The operator must type `YES <number>` for a specific roster entry; otherwise the speaker remains unverified.
- Mapping updates previously ingested evidence records, keeping transcript labels and report participant context consistent.
- No participant-facing speech or model inference is enabled. CI and real meeting validation pending.


## Report download same-origin hardening — implementation submitted 2026-12-15
- The private DOCX/PDF download route validates Fetch Metadata and any supplied Origin/Referer against the local dashboard Host to prevent cross-site pages from triggering local report downloads.
- CI pending; live browser compatibility remains a founder-side test.


## Founder confirmation and report download hardening — 2026-12-15
- PR #86 merged `7b8b89017052ed37eeaf2435f545a91a5046056b`; Foundation run #638 and post-merge run #641 passed. The evidence pipeline now requires registry-issued identity proof. Founder confirmation is explicit and retroactive for already-retained transcript segments.
- PR #88 merged `dbdde169b7952c3cb8d56f2996c5b4a0196ecbd6`; Foundation run #642 and post-merge runs #643/#644 passed. Local private report downloads now reject cross-site request contexts and preserve safe file/path checks.
- Live Meet confirmation, local browser compatibility and client acceptance remain pending. CAPTURE_ONLY remains silent.


## Client demo runbook — 2026-12-15
- Added a step-by-step safe demo runbook with verified CLI syntax and the current local workflow.
- It explicitly prohibits claiming spoken greetings, autonomous participant interaction or automatic voice identification while CAPTURE_ONLY remains the only permitted runtime.


## macOS audio device diagnostics — implementation submitted 2026-12-15
- Added input/output capability flags and Core Audio host API metadata to device inspection, with JSON output and structured candidate-loopback diagnostics.
- The route check remains enumeration-only and does not claim Meet audibility. No driver, system permission or audio routing change is made by these commands.
- Exact-head CI pending; physical Mac audio acceptance remains open.


## Release acceptance correction — 2026-12-15

- **Baseline correction:** founder-reported Mac fast-forward reached `386a25f` with local startup-script modification and generated reports retained. The subsequent GitHub engineering branch is based on the current GitHub `main`; do not infer live acceptance from this pull.
- **Automatic voice recognition:** NOT IMPLEMENTED. Vexa speaker IDs remain diarization clusters. Current code permits only explicit founder confirmation for the same signed-in Google account subject; it does not automatically identify client voices. Client speaker identity remains unverified unless an independently authenticated participant-to-speaker correlation source exists.
- **Participant-facing conversation:** BLOCKED by the existing provider/policy decision. CAPTURE_ONLY remains silent. Do not add participant-triggered model calls, substitute models, API billing, proxying, or other workarounds under the current ₹0/SIWC constraints.
- **Authenticated Google profile:** CODE/CI IMPLEMENTED; founder Mac acceptance NOT VERIFIED. Requires storage-init/prefix isolation, same-context OIDC, Keychain receipt, pinned profile generation, restore/write-back and per-join identity revalidation on the founder Mac.
- **Real Meet capture/transcript:** CODE/CI IMPLEMENTED; LIVE ACCEPTANCE NOT VERIFIED. Must pass an internal consented meeting with actual host admission, finalized transcript segments, confirmed remote leave and private non-empty report.
- **Mac audio:** CODE/UNIT TESTED; HARDWARE ACCEPTANCE NOT VERIFIED. Local device enumeration/route diagnostics and offline TTS are not remote Meet audibility. Requires physical permission, chosen devices, virtual loopback, second-participant audibility, echo/latency/interruption measurements.
- **No client pilot is approved** until each critical live gate is supported by redacted founder-side evidence.


## Docker runtime image and spawned local Whisper path — verification update 2026-12-15

- **Docker runtime image:** PASS in CI. The Vexa workflow built/inspected the patched Vexa bot worker and runtime images; the runtime image executed the fail-closed extra-network DockerBackend tests.
- **Spawned workload networking:** PASS in CI. A DockerBackend-spawned workload retained the primary Vexa network, joined the dedicated STT network before container start and reached a disposable local HTTP health probe through `vexa-lite-whisper:8000`.
- **Founder-side acceptance:** added `bash scripts/test-vexa-docker-backend-live-network.sh` to test the actual existing Whisper container from a spawned workload using the locally provisioned runtime image. This is still PENDING until run on the founder Mac. It never restarts/recreates existing services or alters persistent networks/volumes; it creates and removes only its own UUID-named test workload.
- A passing local health-route test establishes container DNS/network/HTTP reachability only. It does not establish transcription accuracy, Vexa meeting audio delivery, Google Meet transcript capture or report acceptance.

 
## PR #96 review corrections — 2026-12-15
- Preserved founder-confirmed speaker attribution across subsequent live roster refreshes, keyed only by the stable authenticated participant resource; client/anonymous roster entries remain unverified.
- Hardened the local audio loopback diagnostic to detect the emitted 440 Hz tone rather than accepting arbitrary nonzero input. Added positive-tone and unrelated-audio regression tests.
- Foundation validation run #49537020445 (run 685) passed on commit `47ddbcefb062334e1af8f238b73cec7b7101b19f`; deterministic core suite: 367 tests passed.
- The dedicated authenticated Compose/Vexa workflow on that same exact head is still running. Do not merge or claim PR #96 fully green until it completes.
- No live Mac audio, Meet audibility, authenticated profile, real Whisper bot connection, or client acceptance is implied.

 
## PR #96 final CI reconciliation — 2026-12-15
- Supersedes the earlier note that the dedicated Vexa workflow was pending.
- Exact PR head `52dcfbfb86950886586b2657fd03560644c9e525`: Foundation validation run #49537199059 (run 686) **PASSED**; dedicated authenticated Compose/transparent-browser validation run #49537199031 (run 239) **PASSED**; GitGuardian **PASSED**.
- Foundation ran 367 deterministic tests. The Vexa workflow passed upstream join/remote-browser tests and module builds, built and inspected the actual patched bot worker and runtime images, and used the actual patched DockerBackend to spawn a workload that retained the primary network, joined the dedicated STT network before start, and reached the local Whisper HTTP health endpoint.
- This is CI using a disposable HTTP health endpoint, not the founder's actual Whisper model/container or a real Meet session. Mac provisioning, profile restore/write-back, live Meet admission, transcript delivery, remote leave, report export and physical audio remain unverified.


## Scheduled report privacy hardening — submitted 2026-12-15
- Fixed the scheduled `MeetingEmailScheduler` path to use `default_report_output_path`, the same owner-private directory helper as direct capture.
- Explicit scheduler report directories are supported; owner-only directory permissions and symlink/shared-directory rejection are enforced before invoking the capture callback.
- Added regression tests for 0700 directory creation and failure without capture when an existing directory is shared. Foundation and Vexa CI pending on rebased branch.

## Consolidated founder acceptance preflight — implementation submitted 2026-12-15
- Added a read-only `quantum-ai acceptance preflight` command to report authenticated Compose/Google identity, Whisper network configuration and audio-device enumeration together with the remaining live acceptance gates.
- The report explicitly preserves `CAPTURE_ONLY`, labels spawned-bot connectivity and live Meet/report/audio acceptance as unproven, and labels automatic voice-to-person identification as not permitted and autonomous conversation as blocked under current authorization.
- No credentials are printed and no Docker network/container/audio mutation is performed. CI pending; no live Mac acceptance is claimed.

## Founder Mac acceptance evidence — 2026-12-15
- Local repository before fetch: HEAD and origin/main both `386a25f29dee4ff40f545e4fc3089ba06cc0567f`. After fetch, origin/main was `0eafabed4921fd28d6504027b3b9acee784c6f85` (50 commits ahead). Preserve the tracked change to `scripts/start-vexa-self-hosted.sh`, untracked `meeting-report.docx` and `meeting-report.pdf`, and generated Python cache/egg-info; no reset, stash, checkout or pull was performed.
- Vexa v0.12.28 Compose checkout and all listed services exist/run, but the inspected Compose `.env` had blank `BOT_AUTHENTICATED`, `BOT_USERDATA_S3_PATH`, `BOT_S3_ENDPOINT`, and missing `BOT_S3_ACCESS_KEY` / `BOT_S3_SECRET_KEY`. Storage-init prefix isolation and Google profile receipt therefore remain NOT PROVEN; profile provisioning and bot creation remain blocked.
- Existing `vexa-lite-whisper` is attached to `vexa-lite-net` and `vexa-v012_vexa`; dedicated `quantum-ai-stt` is absent. Existing network memberships and Lite/Compose containers must be preserved until the dedicated topology is configured and validated.
- Founder reported 7.7 GiB free disk; inspect Docker image/cache usage before local image builds. No local Docker image build, credential change, network change or profile provisioning is claimed.
- Live acceptance remains pending: prefix isolation; same-browser Google identity receipt and profile restore/write-back; spawned bot to actual Whisper health; consented internal Meet admission/transcript/remote leave/private report; physical audio; security and operations sign-off.


## Current PR reconciliation — 2026-12-15
- PR #99 merged as `3c7f70236fc38cd94a3cedd06d4769fea621cf12`; scheduled reports now use the owner-private output helper. Exact-head Foundation run #698 passed; post-merge run #701 passed.
- Founder acceptance preflight has been reapplied to a branch based on post-PR #99 main. Fresh exact-head Foundation and Vexa workflows are required before merge.
- Legacy PR #92 is superseded by merged PR #99. PR #95 is superseded by the reconciled acceptance PR.

- Corrected `quantum-ai acceptance preflight`: local preflight success now means only that the four local CAPTURE_ONLY prerequisites pass. It retains manual Meet admission, consent, transcript/report, remote leave and physical audio as PENDING; `release_ready` remains false and `release_status=PENDING_LIVE_ACCEPTANCE`. It no longer has an unreachable success state caused by intentionally prohibited or manual checks.


## PR #104 dashboard OAuth/mail refresh correction — 2026-12-18
- Calendar dashboard refresh now loads the approved Google OAuth client configuration and refresh token through `GoogleTokenProvider.from_vault()`; it no longer requires client ID/secret environment variables to be re-exported in the dashboard shell after successful `quantum-ai google auth-login`.
- Mail dashboard refresh now exposes only the mail adapter's deliberately sanitized `MailIntelligenceError` message and error class. Arbitrary exception messages are not returned to the dashboard.
- Added regression tests: `test_dashboard_calendar_refresh_uses_keyring_vault_without_shell_secrets`, `test_dashboard_mail_refresh_surfaces_sanitized_adapter_error`, and `test_dashboard_mail_refresh_does_not_expose_untrusted_exception_text`.
- Commits: `84056ba8946293dd692374b2d9c45f3f400c75ac` (implementation), `874f73ef9985a256e79a9843d538943ccd91376f` (tests).
- Verification: CI and local Mac live refresh are PENDING; no live mailbox/Calendar success is claimed. CAPTURE_ONLY remains unchanged.


## Dashboard mailbox failure visibility — 2026-12-18
- PR #104 now preserves mailbox snapshot failures in the dashboard payload instead of silently rendering an empty mailbox as if it were healthy.
- Adapter-defined `MailIntelligenceError` messages are surfaced because they are explicitly sanitized; arbitrary exception text is replaced with a generic redacted-log instruction. Error class is bounded and exposed separately.
- Regression tests added: `test_snapshot_preserves_mail_store_failure_as_redacted_health_error`, `test_snapshot_exposes_only_sanitized_mail_adapter_error`.
- Commits: dashboard `197361fb6771c8efe77a5e2491c1ccb5a202a5d5`; tests `86a81e1c66d04279a61c88039e6a574738ac61f`.
- Local execution and exact-head CI remain PENDING; no live mailbox acceptance is claimed.


## 2026-12-18 — Dashboard sync diagnostics on testing branch
- Branch: `testing/quantum-ai-employee` (based on PR #104 head; no separate worktree).
- Calendar source errors now expose sanitized adapter guidance + bounded error code; arbitrary exception text is redacted.
- Aggregate sync status is partial if any selected source fails, and the dashboard refresh message includes the code and safe diagnostic.
- Tests: `test_calendar_refresh_exposes_sanitized_oauth_setup_guidance_and_partial_status`; `test_calendar_refresh_redacts_untrusted_exception_text`.
- Commits: `049f12b2dfa4b94b3e18b41fe09bcdb32a355196`, `af4c92852e21414713b18647362e8c11aa35a8e0`.
- Test execution, CI and live Google/Hostinger acceptance: PENDING.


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


## Phase 0 closure / Phase 1 execution — 2026-12-18

- **Phase 0: COMPLETE.** PR #111 merged to main at `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f`. Foundation #891 (468 tests + traceability validator) and CodeQL #10 passed on the exact PR head; post-merge Foundation #892 and CodeQL #11 passed on the merge commit.
- **Phase 1: IN PROGRESS.** Started branch `phase1/commitment-authorization-hardening` from the verified main merge commit.
- Targeted policy hardening under ADR-0028: unknown commitment/action and non-binding conversation types now block in the commitment gate; a boolean caller claim no longer authorizes restricted commitments; approvals require recent meeting/action-scoped evidence and a trusted verifier; runtime also requires active consent and AI control.
- **Restricted commitments remain blocked in production** because the application does not yet provide a trusted founder approval verifier or authenticated approval UI. Test-only injected verifiers are not production authorization.
- Remaining Phase 1 work: local dashboard same-user process trust boundary, full ADR/threat/data-flow reconciliation, secret lifecycle review, active CodeQL alert inventory (#110). #110 stays open until alert-level evidence is retrieved.
- No Mac/live provider acceptance, Vexa profile provisioning, Meet admission, external messages, Calendar mutations, paid services or deployment was performed.


## 2026-12-18 — Phase 1 architecture reconciliation

- ADR-0026 is now ACCEPTED for the founder-approved product-path correction: stop forcing Google's rejected automated browser sign-in; preserve no-evasion behavior and existing local Vexa state; prioritize supported post-meeting Meet transcript artifacts.
- ADR-0025's security constraints remain binding; its current automated browser profile-provisioning path is superseded where it depends on the rejected flow.
- Meet REST artifacts are post-meeting only. They do not prove live join, live audio, live handover or participant-facing conversation. Live Vexa remains BLOCKED pending supported non-evasive Mac admission evidence.
- The local dashboard's loopback/Host/Origin controls defend against remote-network and cross-origin browser requests; they are not authentication against a same-user local process. This is an explicit Phase 1 residual risk requiring a documented founder/security-owner decision.


## Phase 1 SIWC path hardening — 2026-12-18

- Implemented on phase1/commitment-authorization-hardening: SIWC config directory and metadata files reject symlinks/non-owner paths, validate owner-only permissions and bounded regular-file contents, and use no-follow reads plus exclusive atomic pointer writes.
- Added tests for app/config-directory symlinks, host-ID symlink, shared metadata permissions, hostile temporary-file symlink and _save_credentials integration.
- OAuth tokens remain in Keychain; this patch only hardens local metadata references. Real macOS Keychain ACL/revocation acceptance remains pending.


## Phase 1 SIWC save rollback

- Added best-effort rollback of the newly written Keychain item when the hardened client-ID metadata pointer cannot be committed.
- App directory permissions are now applied via a no-follow directory descriptor.
- SIWC regression suite includes prior-item restore and fail-closed vault-inspection tests. PR #112 head `806dd7e61c6292cea212b104134efcd8db05036e` passed Foundation #922 (488 tests; traceability validator 213 named tests) and CodeQL #41 (Python, JavaScript/TypeScript and Actions).


## Phase 1 latest exact-head validation — 2026-12-18

- Current PR #112 branch head: `e3dc0bf1cdc868e2422afbe27f922ac726108e39`.
- Foundation #915 PASS: 486 tests; traceability validator passed (69 normative FR IDs, 72 rows, 213 test references).
- CodeQL #34 PASS: Python, JavaScript/TypeScript and Actions.
- Three prior Codex findings fixed; threads resolved. Fresh adversarial review requested and in progress.
- Phase 1 is still IN PROGRESS: production founder approval verifier/UI, proposed ADR-0029 threat decision, CodeQL alert-level triage #110, full data-flow/ADR review and real Mac Keychain ACL checks remain open.


## 2026-12-19 — Phase 1 reauthorization data-preservation fix

- Fixed independent-review finding: SIWC reauthorization rollback now preserves/restores a pre-existing Keychain item. It deletes only an item proven new; failure to inspect the old value blocks the write.
- Login uses the hardened no-follow metadata reader for the saved client-ID.
- Fresh Foundation/CodeQL is required on the newest code head. Previously green #916/#35 ran on the preceding docs-inclusive head and do not cover this correction.


## 2026-12-19 — Latest SIWC reauthorization preservation patch
- Keychain reauthorization now snapshots the existing opaque item before overwrite; pointer-write failure restores the old item, or deletes only if no old item existed. Failure to inspect the old item aborts without overwriting.
- Login validates the saved client-ID reference before opening the localhost callback listener.
- Exact-head validation on d67032ea441cd4a49abee88ff7aa2aa5b5c08af6 is pending; earlier Foundation #916 / CodeQL #35 ran on 9b8fe56 and do not validate this code change.


## 2026-12-19 — SIWC parent-directory hardening
- Implemented home/.config ownership and group/world-write checks using directory descriptors; opened child directories relative to validated parents with O_NOFOLLOW; app directory set to 0700.
- Added tests for group/world-writable home, group/world-writable .config, and successful private app directory creation.
- Latest completed CI before this patch: Foundation #922 (488 tests) and CodeQL #41 passed on head 806dd7e. These results do not cover the new parent-directory hardening; current exact-head checks are pending.


## 2026-12-19 — SIWC parent-directory regression correction
- Foundation #925 / #926 exposed two symlink error-message assertions (the operation correctly refused the symlink; errno-specific diagnosis was wrong). The code now inspects the entry with follow_symlinks=False and maps only actual symlinks to the explicit error. Added symlinked-home regression coverage.
- This new source/test update is not yet validated by Foundation or CodeQL. Previous green #922/#41 is prior-head evidence only.


## 2026-12-19 — Final Phase 1 verification record
- Exact current PR #112 head: `0a6ee8c32445f3912e273d62b6d89e2585e4c805`.
- Foundation #929 PASS: 492 tests. Traceability validator PASS: 69 normative FR IDs, 72 crosswalk rows, 217 named test functions resolved.
- CodeQL Advanced #48 PASS: Python, JavaScript/TypeScript, Actions.
- Earlier Foundation #925/#926 failures were two strict symlink diagnostic assertions; the OS-specific errno assumption was corrected via no-follow stat, with tests retained. #929 passed the full suite.
- Automated current-head Codex review was unavailable due review usage limit; this was not treated as a pass.
- Phase 1 remains IN PROGRESS and product release remains NOT READY. Merge is blocked by Issue #110's untriaged historical high-severity CodeQL alert. Other gates: proposed ADR-0029 founder decision, mode binding to validated per-event delegation, production founder approval verifier/UI, full data-flow review, and live macOS Keychain/lifecycle validation.



## Superseding Phase 1 current-head record — 2026-12-19

The earlier `0a6ee8c` / Foundation #929 / CodeQL #48 entries above are historical, not the current PR head.

- Keychain post-replace pointer/fsync rollback remediation and regression tests are present through code commit `2929e39dddb4cbd1924a1d3f30369008c6cc7cf5`.
- The Phase 1 review reconciliation commit is `58cd6f7541138d6db31ef8628dbbae96f4758263`.
- Foundation #932 passed on `58cd6f7541138d6db31ef8628dbbae96f4758263`: 494 deterministic tests; traceability validation passed (69 normative FR IDs, 72 crosswalk rows, 217 cited test names resolved).
- CodeQL Advanced #51 was still running when this status note was prepared. Do not treat it as passed until all configured language jobs complete successfully.
- This status/roadmap documentation update itself changes the PR head; fresh exact-head Foundation and CodeQL checks are required after this commit.
- Issue #110 remains open pending alert-level rule ID, file/range and source-to-sink evidence. A successful CodeQL workflow does not establish an empty alert inventory.



## Current-main execution record — 2026-12-19

- Current `main`: `3fa2e7b318b1c9406d488fbd998b28e1f84855cb`.
- PR #111 (Phase 0 audit) and PR #112 (scoped Phase 1 security hardening) are merged. There are no open pull requests at this snapshot.
- Phase 0 exit: COMPLETE. PR #111 exact-head Foundation #891 / CodeQL #10 passed; post-merge Foundation #892 / CodeQL #11 passed.
- Phase 1: IN PROGRESS. PR #112 added fail-closed, meeting-scoped commitment approval policy and SIWC Keychain rollback/pointer durability fixes. Foundation #934 passed 494 deterministic tests and traceability validation on exact main; CodeQL #53 passed Python, JavaScript/TypeScript and Actions on the same main SHA.
- Issue #110 remains OPEN: alert-level rule/file/range/source-to-sink evidence has not been retrieved. Workflow success is not alert triage. A founder-directed merge exception for PR #112 is recorded in its merge commit and issue comment; it does not close or suppress #110.
- ADR-0029 remains PROPOSED pending the founder/security-owner decision on same-user local-process threats.
- Other Phase 1 gates: production delegation-bound MeetingMode, real founder approval verifier/UI, full trust/data-flow review, credential lifecycle/revocation and real Mac Keychain acceptance.
- Product/release status remains NOT READY. Live Mac, provider, Vexa/Meet, consent, audio, report retention/deletion and founder pilot acceptance remain outstanding.



## Current Phase 1 implementation update — 2026-12-19

- PR #114 implements exact-event delegation binding for MeetingRuntime and MeetingCaptureSupervisor.
- Exact-head Foundation #939 PASS: 498 tests; traceability passed (69 normative FR IDs, 72 crosswalk rows, 221 cited tests).
- Exact-head CodeQL Advanced #58 PASS: Python, JavaScript/TypeScript and Actions.
- This resolves the independent runtime-mode constructor seam. It does not complete production delegation authentication, founder approval UI/verifier, #110 alert triage, ADR-0029 founder decision, full trust/data-flow review or Mac Keychain acceptance.
- Phase 1 remains IN PROGRESS; product release remains NOT READY.



PR #115 branch follow-up: runtime delegation and meeting identity are now read-only properties backed by the frozen Delegation object. A regression proves callers cannot reassign either field. Fresh exact-head CI is required.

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

## Authoritative Phase 1 status — 2026-12-19

Verified against main `a0b0d55b864ab32581c7a7780085e4ed533be4fe`.

- Phase 0 is COMPLETE. PR #111 is already merged as `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f`.
- Phase 1 remains IN PROGRESS and is BLOCKED by issue #119. The founder's ADR-0029 YES decision includes same-UID malicious processes in the threat model.
- PR #122 (XPC peer-identity proof), PR #123 (App Group/SIP candidate evaluation), and PR #124 (synthetic WKWebView-to-XPC bridge proof) are merged. They are prototypes/feasibility evidence, not production dashboard caller isolation. The direct Python loopback HTTP routes remain a bypass for same-UID processes.
- Issue #110 is CLOSED after alert-level triage. Alert #3 was narrowly dismissed as a false positive; #1/#2 remain historically dismissed as mitigated and their regex source was structurally hardened in PR #117. CodeQL is disabled at founder direction; no current scan or ongoing CodeQL coverage is claimed.
- Latest exact-main Foundation (#50472220947), Vexa authenticated Compose (#50472220839) and macOS WKWebView/XPC bridge (#50472220770) workflows passed on `a0b0d55b864ab32581c7a7780085e4ed533be4fe`. These do not prove founder-Mac acceptance, production signing, Keychain ACL behavior or API route mediation.
- Production delegation verification and authenticated founder approval UI/receipts remain unimplemented; consequential commitments stay fail-closed. Full egress/telemetry/developer-tool and Docker/host boundary review, provider revocation and live Keychain acceptance remain open.
- Phone-browser access is a required product capability tracked by #120, but remains blocked from deployment until local isolation and remote identity gates pass.

**Current phase disposition:** Phase 0 COMPLETE; Phase 1 IN PROGRESS / BLOCKED; Phases 2–6 NOT STARTED as phases. Product/release NOT READY. Do not infer Phase 1 completion from prototype or CI green status.


## Post-PR #125 current-main verification — 2026-12-19

- Main: `4bea5c067b5d0e58488b0ef0bda1081ad35e7344` (PR #125 merged).
- Post-merge Foundation validation run `50473427787` passed on the exact merge commit.
- Phase 0 COMPLETE. Phase 1 IN PROGRESS / BLOCKED by issue #119. Phases 2–6 remain in the founder-prescribed sequence; Phase 2 is not started.
- ADR-0029 threat-model decision: ACCEPTED YES. Same-UID malicious processes remain in scope. The current branch implements HTTP/XPC proof mediation, the one-bundle native host, broker-owned Keychain operation path and App Group copy-and-verify migration code. Production signing/entitlement, macOS SIP hostile-app denial, real Keychain ACL, Docker boundary and founder-Mac acceptance remain incomplete; issue #119 is still open.
- CodeQL #110 CLOSED after alert-level triage; CodeQL disabled at founder direction (no fresh or continuous scan claim).
- PR #115 immutable delegation binding and PR #116/#117 OAuth/parser fixes are merged. Production delegation verifier and founder approval UI/receipts remain missing, keeping consequential commitments fail-closed.
- PR #122/#123/#124 remain historical prototype/candidate evidence only. The later Phase 1 work branch now mediates protected Python dashboard routes through the XPC-issued one-use proof and integrated WKWebView bridge; production signed-release and founder-Mac acceptance remain outstanding.
- Hostinger password default path is macOS Keychain; documented process-env override is diagnostic-only. Founder-Mac Keychain ACL/restart/deletion acceptance and provider-side revocation remain pending.
- No LAN/Cloudflare phone access is exposed. The remote browser capability is required but blocked until the local caller and remote identity gates pass.
