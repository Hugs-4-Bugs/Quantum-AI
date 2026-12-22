# 2026-12-22 addendum — Docker boundary and broker lifecycle code gates
- Dashboard accessibility now has deterministic code checks for labelled controls, tab/panel relationships, keyboard navigation, skip link, main landmark, focus visibility and unique IDs; actual VoiceOver/screen-reader/contrast acceptance remains founder-Mac work.
- Broker session IDs are now bound to ephemeral per-session signing keys. The host holds a persistent code-signing-pinned XPC connection and fails closed on interruption or stale session; the launchd harness explicitly restarts the broker and checks stale-session and old-proof rejection. This is operator relaunch recovery, not transparent in-process rekeying.

PR #134 adds a rendered-configuration security gate to the authenticated Vexa Compose preflight and extends the actual DockerBackend create-payload test. It also adds broker crash/restart and ad-hoc signed upgrade/rollback contract coverage, dashboard accessibility contracts, and localized visible Google Meet admission selectors.

- The rendered Compose gate rejects privileged containers, host/shared network/PID/IPC/user/cgroup/UTS namespaces, added Linux capabilities, host devices, unconfined security profiles, cross-container volume inheritance, published ports without explicit loopback binding, protected App Group/Keychain host mounts, arbitrary absolute host bind mounts, custom volume-driver host binds, host/external Compose networks and configured Anthropic/OpenAI/OpenRouter/Gemini credential paths. It permits only the exact read-only `/dev/null` sentinel mount used when the optional host Claude credential file is unset.
- The Docker socket is allowed only for the pinned Vexa `runtime` orchestrator because it creates/starts worker containers. It is rejected for every other Compose service. The only additional absolute bind mount allowed is the pinned read-only `deploy/storage` source mounted at `/vexa-storage-tools` for storage-init.
- The DockerBackend integration contract now inspects the actual worker create request and rejects privileged mode, host namespaces, added capabilities, host devices, Docker socket/protected host mounts and selected host/provider credential environment keys.
- The native host also terminates the dashboard/backend fail-closed after an XPC broker call failure; the macOS harness now kills/restarts the launchd broker, verifies session-key rotation and rejects a pre-crash proof. The launchd harness also exercises an ad-hoc signed broker upgrade and rollback under the stable service identifier, checking version markers and stale-session/proof rejection. This is not production Developer ID-signed release acceptance. Recovery is operator relaunch, not transparent in-process rekeying; founder-Mac lifecycle acceptance remains required.
- These checks are code-level regression gates. They do not prove live Docker daemon state, inspect every dynamically constructed worker request on a founder-owned daemon, prove host file permissions, or replace a founder-Mac adversarial review. The runtime's Docker socket remains a high-privilege exception.
- CI on PR #134 must pass on the exact head before this code is accepted. NFR-SEC-06 remains PARTIAL until the live daemon, worker lifecycle and host boundary are independently accepted. Phase 1 remains blocked by issue #119.

No container, network, volume, host credential, browser profile or live meeting was touched by this change.

---

# 2026-12-22 implementation addendum — PR #131

This addendum supersedes stale implementation descriptions below where they conflict with the current work-branch source; it does not declare product completion.

- The sensitive loopback dashboard route bypass is now addressed in source by per-request Ed25519 proofs, the existing WKWebView main-frame bridge and fail-closed route verification. Exact unauthenticated GET/POST denial and proof replay/tamper tests are in Foundation.
- Keychain access is no longer exposed by the approval/request XPC broker. The single `Quantum-AI.app` build now embeds two different XPC services: the native-host-only approval/request broker, and a helper-only Keychain broker. The signed helper independently validates the backend → host process chain. Static regression tests protect this separation.
- Founder approval receipt signing now follows a native confirmation dialog in the existing app. The XPC broker signs an exact meeting/type/action-bound short-lived receipt; the Python verifier checks the current broker session key, macOS UID, signature, action digest, freshness and nonce. Receipt consumption is atomically recorded by a hash-chain-verified append-once event, including replay denial after verifier reconstruction.
- This receipt flow is not an external-action executor. The current capture runner remains CAPTURE_ONLY; the supervisor returns only a policy decision and does not send mail, mutate Calendar, make payments, commit legal terms or execute hiring/resource actions. No consequential action adapter or participant-facing reasoning/speech is enabled.
- The existing Reports tab includes private structured JSON sources, evidence-linked founder correction as a new immutable 0600 artifact, reviewed-only local DOCX/PDF export, and metadata-only audit events.
- Foundation #1217 passed **594 deterministic tests** and traceability passed for **70 normative FR IDs, 73 crosswalk rows and 233 resolved test references** on exact head `e5e180b53f2937e608e0d085b60ce8b2629ff59f`; GitGuardian passed. macOS bundle #129, caller-isolation #176, WKWebView bridge #230 and optional legacy importer contract #114 all passed. The bundle test launched the single app through LaunchServices and exercised a read-only helper-to-Keychain XPC probe; caller isolation verified Swift-to-Python request/approval signatures, durable one-use replay denial, and rogue same-UID rejection. WKWebView bridge acceptance remains a synthetic page test. Vexa #645 was still building the actual patched worker image when checked; no live Google Meet/Whisper transcription was run.
- **Phase 1 remains BLOCKED by issue #119.** The two-XPC bundle's exact macOS build/launch and CryptoKit-to-Python approval interoperability have not yet been reported green on the current head. Production signing/App Group entitlement, founder-Mac SIP denial, real Keychain ACL/process chain, Docker boundary, crash/restart/upgrade recovery, data preservation and accessibility/adversarial acceptance remain outstanding. No client/pilot readiness is claimed.

---

# Quantum-AI requirement completion audit — 2026-12-21

## Executive disposition

**Product requirements are not 100% complete.** The repository contains substantial implementation and deterministic tests, but several mandatory release requirements remain blocked, partially implemented, or unverified against the founder's real Mac and live providers. This audit records that truth; it does not lower the requirements or call a prototype complete.

**Single-application rule (FR-73):** Quantum-AI remains one product and one founder-facing application. The existing Quantum-AI dashboard is the primary control surface. No separate recorder, meeting client, companion app, or replacement UI may be required to satisfy any product requirement. Internal native host/XPC and container components are implementation details of the same Quantum-AI package/runtime, not separate user-facing products. Vexa Desktop is optional experiment code only and is not the Quantum-AI meeting runtime.

The former Vexa Desktop/ScreenCaptureKit build workflow has been retired. The replacement optional legacy importer workflow #114 passed its bounded read-only contract tests and explicitly does not build, install, launch or require a separate recorder application; it provides no Phase 3/live-meeting acceptance credit. Existing user assets are preserved. This is an FR-73 single-application correction, not a reduction in the live Quantum-AI meeting-runtime requirement.

## Canonical phase disposition

| Phase | Required outcome | Audit result | Exit blocker |
|---|---|---|---|
| 0 — Repository audit | Complete source/ADR/test/CI/live-evidence mapping; contradictions and requirement gaps reconciled | **PARTIAL — NOT COMPLETE** | The current traceability matrix maps FRs to source locations and test names and now contains stable NFR identifiers, but it is not a complete assertion-by-assertion audit and does not yet record exact implementation/test line ranges for every clause. FR-42–FR-48 intentionally have duplicate meanings across two PRD contexts; FR-28–FR-30 are reserved without source requirements; historical status entries still conflict and need a controlled reconciliation. |
| 1 — Architecture/security | Protect every sensitive operation from hostile same-UID processes; secrets, identity, delegation, consent, egress and data boundaries proven | **IN PROGRESS — BLOCKED** | HTTP direct-call bypass is closed at the enumerated sensitive route boundary in this branch: Ed25519 proof verification, XPC proof issuance, session-key rotation, WKWebView bridge and host-managed backend lifecycle have code and deterministic/CI test evidence. The branch also contains a one-bundle app packaging script/workflow, embedded XPC service packaging, XPC Keychain get/set/delete methods plus a bundled helper/keyring adapter, and App Group copy-and-verify migration code. These are implementation artifacts, not release acceptance. Still blocked by proving the package with the founder's real signing identity and authorized App Group entitlement, actual macOS 15+ SIP denial behavior, full Keychain process/access-group behavior, exhaustive Docker boundary review, crash/restart/upgrade recovery, and founder-Mac adversarial acceptance. Issue #119 remains open. |
| 2 — Core integrations | Live Calendar, OAuth identity, Hostinger, optional Gmail, mailbox monitor, dashboard and event-specific context | **CODE EXISTS — LIVE ACCEPTANCE PENDING** | Real Mac Keychain, OAuth, Calendar recurrence/timezone, Hostinger backfill, LaunchAgent login/sleep-wake, cross-client isolation and live egress acceptance. Issue #108 and founder acceptance issue #27 remain relevant. |
| 3 — Meeting runtime | Supported authenticated platform join/lobby/participants/reconnect/leave, disclosure/consent, audio and streaming transcript | **BLOCKED / NOT END-TO-END-VERIFIED** | Current authenticated browser provisioning was rejected by Google; no compliant, supported live media/join route has been demonstrated. Meet REST post-meeting artifacts are not live meeting transport. No host admission, live speech or participant conversation claim. |
| 4 — Intelligence/conversation | Authorized reasoning, adaptive discovery, turn-taking, barge-in, identity-aware handover and bounded authority | **BLOCKED / PARTIAL PRIMITIVES ONLY** | Official ChatGPT Go plan-usage entitlement for this app/use is not established; current SIWC Terms prohibit participant activity from triggering requests to the authenticated user's account. FR-08/09/33/72 remain blocked; no alternate model/API is allowed. |
| 5 — Reports/governance | Evidence normalization, founder review/correction, private exports, audit, retention, redaction and provenance | **PARTIAL — CODE/TESTS EXIST** | Live transcript/report validation, dashboard correction UX, cross-client redaction/isolation, operational audit backup/tamper acceptance, retention/deletion and founder-Mac acceptance remain. |
| 6 — Full acceptance | Exact deployment configuration passes all security, integration, live meeting, audio, reasoning, report and recovery gates | **NOT READY / BLOCKED** | Phase 1–5 exit evidence incomplete; no founder-approved pilot. |

## Requirement inventory

- The PRD contains 70 unique normative FR identifiers after excluding reserved FR-28–FR-30; FR-42–FR-48 are intentionally duplicated across two source contexts, so their context labels are mandatory. FR-73 now records the founder's single-application boundary.
- FR-28–FR-30 are reserved identifiers with no source requirement. They are not missing implementation tasks and must not be invented to make a count look complete. A product-owner source decision is needed only if the founder intends to define them.
- The traceability matrix now assigns stable identifiers to the PRD's non-functional requirements (NFR-REL-01, NFR-PRIV-01, NFR-SEC-01 through NFR-SEC-12, NFR-OBS-01, NFR-MAINT-01, NFR-COST-01 and NFR-ACC-01). This is an inventory improvement, not exhaustive assertion-level coverage; the PRD prose still needs clause-level normalization and test mapping.
- The current traceability checker validates source-line pointers, requirement row presence, and that cited Python test names exist. It does not prove that the tests assert every clause or that the feature works on the target Mac/live provider.
- Existing positive/negative tests are useful implementation evidence, not live acceptance. See the requirement-by-requirement matrix for each FR's current evidence and residual gap.

## High-priority unmet requirements

1. **FR-05 / FR-58–FR-63:** supported authenticated live Meet join, identity binding, lobby/host control and actual meeting lifecycle. Current browser profile path is blocked; no substitute recorder satisfies this.
2. **FR-06 / FR-25 / FR-27 / FR-37–FR-39:** real Mac capture/playback, verified Meet media route, AEC, barge-in and speaker source/identity acceptance. Hardware tests remain outstanding.
3. **FR-08 / FR-09 / FR-33 / FR-72:** officially authorized participant-facing reasoning and speech. Current Go/SIWC path is not authorized for this third-party-triggered use. Do not implement a proxy or substitute.
4. **FR-12 / FR-26 / FR-69 / FR-70:** authenticated founder presence and live platform participant-to-speaker mapping. Unit primitives exist; real Meet signals and handover are not accepted.
5. **FR-13:** production authenticated founder approval verifier/UI and single-use receipts are missing; restricted commitments remain fail-closed.
6. **FR-18 / FR-19 / FR-23:** cross-client isolation, source-driven founder review and client-safe redaction require full dashboard/live evidence. CLI correction exists; dedicated dashboard review is incomplete.
7. **FR-16 / FR-40:** operational audit integrity, backup/recovery and adversarial same-user acceptance remain.
8. **FR-51:** macOS LaunchAgent install/login/sleep-wake behavior has deterministic tests but no founder-Mac acceptance.
9. **FR-73:** keep every founder-facing feature in the existing Quantum-AI app/dashboard; internal broker/worker only. The branch includes the existing dashboard hosted in WKWebView, native XPC authorization bridge, backend supervisor, `scripts/build-quantum-ai-app.sh`, the macOS app-bundle workflow and embedded XPC service packaging. The remaining gate is a correctly signed release bundle with the founder's actual authorized App Group configuration, verified Keychain/XPC peer behavior and live Mac acceptance.

## Required execution discipline

- Continue strictly from the first incomplete dependency in the canonical Phase 0–6 order. Phase 1 issue #119 blocks Phase 1 exit and therefore blocks production rollout of later protected surfaces.
- Work in the existing Quantum-AI repository and existing product. Do not create a second user-facing application or require a separate recorder.
- Preserve the founder's single checkout, all local databases, reports, models, Keychain items, Docker volumes and existing services. No destructive cleanup or new clone/worktree.
- Preserve ₹0 incremental spend, ChatGPT Go-only policy, transparent AI identity, exact event delegation, participant consent, no outbound email, no Calendar mutation, and no external report sharing.
- For every requirement: implement the behavior in the existing app, add positive and adversarial negative tests, update source-line and test traceability, update ADR/status/roadmap, pass exact-head CI, and obtain live Mac/provider evidence where required.
- Never label DESIGNED, IMPLEMENTED, UNIT-TESTED or CI-PASSED as END-TO-END-VERIFIED. Never close a blocker from a prototype or synthetic fixture.

## Immediate first dependency

Issue #119 remains the first active engineering blocker. The branch now requires a broker-signed one-use proof before every enumerated sensitive GET/POST route; direct loopback HTTP requests are rejected before protected data access or side effects. The XPC signer, session-key rotation, WebKit authorization bridge, and host-managed backend startup are integrated in source and CI-tested. Remaining release blockers are founder-identity release signing and App Group entitlement acceptance, macOS SIP outside-group denial proof, end-to-end validation of broker-owned Keychain access through the actual bundled process chain, Docker boundary review, broker/service crash-restart-upgrade recovery evidence and founder-Mac adversarial acceptance. The same Quantum-AI dashboard remains the only user-facing app; no second app is introduced.

## Evidence pointers

- [Product requirements](../PRODUCT_REQUIREMENTS.md)
- [Requirement traceability matrix](TRACEABILITY_MATRIX.md)
- [Canonical roadmap](../PROJECT_ROADMAP.md)
- [Project status](../PROJECT_STATUS.md)
- [Local caller isolation blueprint](../blueprints/LOCAL_CALLER_ISOLATION_AND_REMOTE_CONTROL.md)
- [ADR-0029](../adr/ADR-0029-local-dashboard-trust-boundary.md)
- [ADR-0031](../adr/ADR-0031-no-vexa-desktop-as-meeting-runtime.md)
- [Blocking Phase 1 issue #119](https://github.com/Hugs-4-Bugs/Quantum-AI/issues/119)
- [Founder live acceptance issue #27](https://github.com/Hugs-4-Bugs/Quantum-AI/issues/27)
