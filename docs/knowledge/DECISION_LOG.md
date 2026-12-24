| 2026-12-24 | PR #141 / release bundle post-sign verifier | Run mode-aware metadata validation read-only after signing — MERGED / EXACT-HEAD + POST-MERGE CI PASSED | Founder-Mac release staging reached [7/7], generated correct App-Group XPC IDs, and passed codesign; then a duplicate legacy inline assertion expected unpinned validation-only identifiers and stopped the release builder. | PR #141 merged as `c6116ee8cb7ea413b49dc081a68839a7d201986a`. Mode-aware `--verify-only` now checks the sealed plists without rewriting them. Exact-head Foundation/WKWebView/bundle/GitGuardian and all three post-merge workflows passed. PR #139 remains the broker/App Group architecture fix. Founder Mac must rebuild and verify before app installation. |
 
| 2026-12-24 | PR #139 / ADR-0032 App Group XPC acceptance | Enforce broker peer identity on each incoming NSXPCConnection; retain App Group-prefixed release service identifiers — MERGED / PR + POST-MERGE CI PASSED | Founder crash reports show SIGSEGV in `NSXPCListener.setConnectionCodeSigningRequirement` via `xpc_connection_set_peer_code_signing_requirement`. The accepted architecture requires App Group-prefixed release XPC/Mach names; PR #138's host-bundle-prefix change was an incorrect diagnosis. A staging release build also exposed a false-negative metadata assertion that compared Team-ID-pinned requirements with validation-only strings. | PR #139 merged as `f4c7a9fabc5f6a7c3aceb81133adbad34cd4dfd1`. Foundation, WKWebView/XPC, single-app bundle, caller-isolation and GitGuardian checks passed on the PR head; all four post-merge workflows passed. Founder-Mac corrected release build and runtime acceptance remain pending; no data or old app bundles were touched. |
 
| 2026-12-24 | PR #138 / release XPC service identity | Keep embedded XPC identifiers under the host app bundle ID, independent of App Group ID — FIX ON PR / CI PENDING | Founder-Mac log shows XPC service request for `4VLYZ6PAG2.com.paragonel.quantumai.broker` although the host app bundle ID is `com.paragonel.quantumai`; connection fails with NSCocoaErrorDomain:4097 after the broker is spawned. Builder derived release service IDs from the App Group ID, a separate namespace; validation CI did not exercise the release branch. | PR #138 uses `com.paragonel.quantumai.broker` and `com.paragonel.quantumai.keychain-broker` for both validation and release, verifies generated plists, and adds a regression test. Founder-Mac confirmation is pending; do not claim launch fixed until rebuilt app succeeds. |
 
| 2026-12-24 | PR #137 / Phase 1 dashboard XPC lifecycle | Retain the session-establishing XPC connection for the life of the native dashboard bridge — CODE FIX ON PR / EXACT-HEAD CI PENDING | Production startup previously invalidated the connection that created the broker's memory-only session key, then opened a new connection for bridge calls. If launchd retired the broker between those steps, the new process rejected the old session ID and the host quit on `session_not_found`. | PR #137 shares one connection-retention path between production and WKWebView acceptance and adds regression checks. The founder's v4 blank-window/exit is consistent with this defect, but only a rebuilt founder-Mac retest can confirm the runtime correction. Phase 1 and issue #119 remain open. |
 
| 2026-12-22 | PR #134 Phase 1 hardening | Rendered Compose/worker host-boundary checks, broker lifecycle/accessibility contracts, and scoped mailbox-index deletion — CODE IMPLEMENTED / FOUNDATION PASSED; VEXA + MAC CI PENDING | Added host/shared namespace, privilege, capability, device, port, bind-mount, network, volume-driver, Docker socket and provider-inference credential checks to the pinned Vexa Compose preflight; added adversarial mutation checks against the actual DockerBackend worker-create payload; added actual rendered upstream Compose validation in CI; added XPC broker crash/restart/session-key rotation and ad-hoc signed upgrade/rollback contracts; added dashboard accessibility source contracts and exact visible Hungarian/Japanese Meet admission selectors; added per-mailbox local index deletion with SQLite secure-delete and compaction. | Exact head `6ed044a803ab362fdda16bc5715aa053e4bbdeb1`: Foundation passed 623 deterministic tests; traceability passed 70 normative FR IDs, 73 crosswalk rows and 261 cited test names. Vexa authenticated Compose/browser and macOS caller-isolation, WKWebView and single-app workflows remain pending. Full cross-resource retention/backup expiry, production signing/App Group/SIP, real Keychain ACL, live Docker daemon, VoiceOver and founder-Mac acceptance remain open. PR #134 stays open; no live Mac resource or meeting was touched. |

| 2026-12-22 | ADR-0028 / ADR-0032 Phase 1 implementation | Separate XPC trust domains and native founder-approval receipt — IMPLEMENTED IN SOURCE / FOUNDATION-TESTED; MAC ACCEPTANCE PENDING | The one `Quantum-AI.app` now embeds a host-only approval/request broker and a helper-only Keychain broker. The signed helper validates the backend → host process chain. The native host displays an exact meeting/type/action confirmation before receipt signing; Python validates the broker-session Ed25519 signature, UID, freshness, action digest and durable append-once consumption. The supervisor returns policy only; no external commitment executor is connected and the actual capture runner remains CAPTURE_ONLY. | Foundation #1222 passed 594 tests and traceability passed 70 normative FR IDs / 73 crosswalk rows / 233 resolved test references on exact head `66cab70bd7bc295470f907dd240e16fb1d137c77`; GitGuardian passed. macOS dual-XPC bundle #134, caller-isolation #181, WKWebView bridge #235 and optional legacy importer #119 passed. Bundle validation opened the app via LaunchServices and exercised a read-only helper→Keychain XPC read; caller isolation verified CryptoKit→Python request/approval proofs, durable one-use replay denial and rogue same-UID rejection. WKWebView acceptance remains a synthetic-page test. Vexa Compose #650 passed patched worker/runtime image builds and inspection, DockerBackend network tests and spawned workload connectivity to the disposable local STT health endpoint; no Whisper model or live Meet session is claimed. The separate Vexa Desktop build workflow was retired; no second recorder is a product dependency. Production signing/App Group SIP, real founder-Mac Keychain ACL, Docker boundary, recovery and founder-Mac adversarial acceptance remain open; issue #119 stays OPEN. |

| 2026-12-17 | ADR-0026 adapter hardening | Exact participant resource validation and transcript failure-state tests — IMPLEMENTED / FOUNDATION CI-PASSED (run #743) | Enforce the complete conference-bound participant resource path and test expired authorization, generated-but-empty transcript, malformed participant IDs and repeated pagination tokens. | Reject malformed source data; preserve distinct missing-artifact vs empty-artifact errors. |
| 2026-12-17 | ADR-0026 API contract check | Conference-record discovery is organizer-limited — VERIFIED LIMITATION | Google Meet REST `conferenceRecords.list` documentation says results include only meetings where the authenticated user is the meeting organizer. | Current importer is not guaranteed to import client/partner-organized meetings where Prabhat is only an invitee; do not misclassify as missing transcript or bypass API access controls. |
| 2026-12-17 | ADR-0026 importer hardening | Exact delegated Calendar event is revalidated live before import — IMPLEMENTED / FOUNDATION CI-PASSED (run #743) | A local Calendar SQLite row can be stale after cancellation or rescheduling; the CLI now GETs the exact primary event from Google Calendar immediately before Meet artifact retrieval and compares status, meeting URL and occurrence times with the retained delegation. | Fail closed on stale/cancelled/deleted/changed events; no Calendar mutation. |
| 2026-12-18 | ADR-0004 / Phase 0 requirement audit | Evidence classification and founder correction workflow — CODE COMMITTED / CI PENDING | Raw transcript evidence must not be promoted to verified facts or decisions automatically. Added typed evidence kinds, conservative participant-assertion ingestion, unique-source founder correction and append-only review history. Added explicit negative CLI tests for mail/Calendar side effects and LaunchAgent plist tests. | FR-11/19/20/36/51 coverage improved. Dashboard correction editor, exhaustive FR-36 no-side-effect spies, exact-head CI and live Mac acceptance remain outstanding. |

| 2026-12-18 | Phase 0 regression validation | Foundation CI run #803 — PASS (426 deterministic tests) | Fixed three test failures found on prior exact heads, then reran the current exact branch head `3b3a1171847f6bafc06b09bc4d397ffb9fef558d`. JSON contracts, dependency installation, all tests and mandatory context validation passed. | Code/contract status supported; live Mac/provider/Meet/client acceptance remains pending or blocked. Vexa CI #347 is still running. |

# Decision Log

| 2026-12-18 | Phase 0/2/4 hardening follow-up | Evidence correction CLI, read-only source contracts and current Foundation verification — IMPLEMENTED / CI-PASSED | Added a source-driven private `quantum-ai report correct` command with immutable source, unique evidence reference, founder note, 0600 output and symlink/overwrite/owner checks. Added CAPTURE_ONLY no-inference/no-speech assertions, no-write connector surface tests, LaunchAgent plist tests, metadata-only mailbox-index schema assertion and Calendar GET-only request assertions. | Foundation run `50212355387` passed 435 deterministic tests on exact head `956798f11a4c5b8965aa5bd656d2115ed311a562`. Live Mac/Hostinger/Google/Meet/audio/egress acceptance pending or blocked. Vexa run `50212355923` still building actual worker/runtime images and local-STT spawned-network validation. |

| 2026-12-18 | Phase 2 Google CLI credential reuse | Calendar sync and Meet resolution use the saved OAuth vault record — CODE COMMITTED / CI PENDING | The CLI incorrectly required the Desktop OAuth client ID/secret to be re-exported after successful `auth-login`. Updated both commands to use `GoogleTokenProvider.from_vault()` and added regression tests for empty shell credential variables. | Removes a repeated setup failure without exposing secrets; exact-head CI and live Google API acceptance remain pending. |




| Date | ADR | Decision / status | Rationale and evidence | Impact |
| 2026-12-17 | ADR-0026 implementation follow-on | Meet REST transcript artifact importer + evidence/report bridge — IMPLEMENTED / FOUNDATION CI-PASSED (run #743, 396 tests) / VEXA CI PENDING | Added bounded read-only Meet REST adapter, explicit-consent founder CLI, private non-overwriting JSON and PDF/DOCX export, evidence-pipeline bridge with unverified speakers, and fresh live Calendar event revalidation before retrieval. | Post-meeting artifact import only; live Vexa/browser login remains blocked; Google API and founder Mac acceptance remain unverified. |

|---|---|---|---|---|
| 2026-12-10 | ADR-0001 | Modular monolith + ports/adapters — ACCEPTED | Empty repo; single-founder prototype; integration uncertainty | Low operational footprint, replaceable adapters |
| 2026-12-10 | ADR-0002 | ChatGPT Go only, official entitlement only — ACCEPTED / BLOCKED EXTERNALLY | No API billing/other models; identity sign-in is not inference entitlement | Reasoning loop blocked until approval and test |
| 2026-12-10 | ADR-0003 | Explicit one-meeting delegation + consent — ACCEPTED | Founder selects one existing meeting; transparency required | No calendar-wide auto-attendance or covert capture |
| 2026-12-10 | ADR-0004 | Versioned source-backed context — ACCEPTED | Chat context is transient; source of truth must be in repo | Every material change updates docs/ADR/status |
| 2026-12-10 | ADR-0005 | ₹0 spend and local-test-only — ACCEPTED | No budget for paid infrastructure | No paid service or auto-charge; uptime limited |
| 2026-12-10 | ADR-0006 | SIWC OSS flow selected, Go plan entitlement unverified — ACCEPTED / BLOCKED | Official OpenAI OSS guide supports local OAuth plan usage, but Go eligibility must be proven | Text-only inference adapter; no audio/video input |
| 2026-12-10 | ADR-0007 | Vexa v0.12.28 capture-only candidate — ACCEPTED | Stable release candidate; local deployment and transcription egress not tested | No speech claims; install gated on resource review |
| 2026-12-10 | ADR-0008 | Client speech triggering inference under founder's SIWC plan — BLOCKED | Third-party-triggered requests require written OpenAI clarification | No client-facing inference until written permission |
| 2026-12-10 | ADR-0009 | Consent-gated in-memory transcript evidence ingestion — ACCEPTED / CI-PASSED (PR #12, run #126) | Vendor-neutral normalized transcript port; no Vexa schema verified | Deduped evidence references, no persistence/model call; withdrawal purges memory |

| 2026-12-10 | ADR-0010 | Vexa REST snapshot bridge — ACCEPTED / CI-PASSED (PR #15, run #132) | Official transcript contract returns completed/draft segments and speaker labels; adapter validates meeting identity, only ingests completed segments, deduplicates snapshots and marks speaker labels unverified | Enables consent-gated transcript-to-evidence bridge; no live Vexa instance validated |
| 2026-12-10 | ADR-0011 | Dependency-free PCM16LE VAD + NLMS AEC primitives — PROPOSED / TEST PENDING | No new dependency or spend; implement testable DSP primitives while requiring actual mic/reference integration before production claims | Acoustic foundation only; no live capture, playback, production AEC or barge-in |

| 2026-12-10 | ADR-0012 | Explicit Vexa meeting supervisor — PROPOSED / CI PENDING | One-shot caller-driven polling, consent recheck per poll, fail-closed cleanup and founder-review report draft | No background scheduler, no hidden reconnect, no live service claim; remote leave failure is surfaced |

| 2026-12-10 | ADR-0013 | Founder presence identity monitor — PROPOSED / CI PENDING | Google Meet participant resources expose signed-in Google user resource IDs; anonymous users only expose display names. Exact ID match plus active latestEndTime=null and consecutive-sample debounce avoids name/voiceprint spoofing | Monitor logic only; Google OAuth, conference lookup, pagination and live polling still required |

| 2026-12-10 | ADR-0014 | Frame-level duplex barge-in controller — IMPLEMENTED / CI PENDING | Compose NLMS AEC, energy VAD and host playback-stop callback in a deterministic PCM16LE frame pipeline | No device capture/output, TTS generation, Google Meet media injection or real-room acoustic validation; host adapter must supply synchronized far-end reference |

| 2026-12-10 | ADR-0015 | Founder-invoked supervisor report export — IMPLEMENTED / CI PENDING | After explicit stop, build evidence-preserving report draft and pass it to existing atomic private DOCX/PDF exporter | No automatic sending/sharing; requires live transcript capture and founder review |

| 2026-12-10 | ADR-0017 | Separate capture-only from conversational inference — ACCEPTED / CI PENDING | Consent-gated transcript capture/reporting does not itself require a reasoning model; client-triggered Go inference remains blocked pending written provider authorization | CAPTURE_ONLY may join and capture only; FULL_DELEGATION/LATE_ARRIVAL_COVER retain the Go authorization gate; no speech or model call in capture-only mode |

| 2026-12-10 | ADR-0018 | Foreground capture-only CLI — ACCEPTED / CI PENDING | Operator attests disclosure, consent and local zero-cost STT; synchronous Vexa polling and founder report export | No inference/speech/automation; manual lobby admission and live STT/Meet validation remain |

| 2026-12-10 | ADR-0020 | Local append-only audit ledger — ACCEPTED | Hash-chained JSONL, file locking, owner-only permissions, fsync and integrity checks | Local tamper detection only; not remote immutable or signed audit storage |
| 2026-12-12 | ADR-0021 (preflight gate) | Verify the local Vexa-to-STT route before capture — IMPLEMENTED / CI-PASSED (run #263; 216 tests) | Founder terminal evidence confirms local Docker network, DNS, health and synthetic STT smoke; automated preflight tests pass for the effective URL, common network, exact DNS target, HTTP health and fail-closed cases | Prevents operator attestation from masking an absent or remote STT route; does not establish live Meet transcription |
| 2026-12-12 | ADR-0022 | Vexa transcript contract and capture confirmation — IMPLEMENTED / CI-PASSED (PR #53; post-merge run #267; 225 tests) | Current Vexa API documents `start`/`end` offsets and optional absolute timestamps; earlier 0.x used `start_time`/`end_time`; bot creation only acknowledges a request | Support current and legacy offsets, prefer aware absolute timestamps, fail closed on conflicting/partial values, require first finalized transcript before reporting, verify local API auth and separate request/transcript audit events |
| 2026-12-13 | ADR-0007 follow-on (superseded by ADR-0025) | Vexa v0.12.28 anonymous guest-entry overlay — HISTORICAL / NOT APPROVED FOR RUNTIME | The overlay only proves the guest-name screen transition and never proved the founder's authenticated Google identity. ADR-0025 prohibits anonymous/guest fallback and prohibits stealth or evasion behavior. | Do not build or activate the overlay. Legacy workflow is manual-only. Authenticated joining requires the separate Compose + same-browser OIDC + transparent browser work in issues #58–#61. |

| 2026-12-13 | ADR-0023 | Dual-mailbox monitoring, canonical Google Calendar and authenticated representative identity — ACCEPTED FOR IMPLEMENTATION; outbound sending DISABLED / UNRESOLVED | Founder selected `mailtoprabhat72@gmail.com` as Google Calendar/Meet identity and `contact@prabhat.online` as primary client mailbox. Calendar is schedule authority; mail is context only; every join remains per-event founder-delegated. | Mac-only, ₹0, read-only sync, verified OAuth/browser identity, no guest fallback, human-controlled lobby decisions; phone/cloud deferred. See ADR-0023 and integration runbook. |

| 2026-12-13 | ADR-0024 | Hourly Hostinger Inbox/Sent discovery and local meeting operations dashboard — ACCEPTED FOR IMPLEMENTATION | Founder confirmed manual outbound email, automatic read-only discovery every hour, and explicit per-event attendance mode selection. Hostinger Inbox + Sent are both in scope; actual IMAP folder + UID provenance is retained. Calendar remains schedule authority; ICS-to-Calendar match requires exact iCalUID and start/end occurrence. | Bounded UID/UIDVALIDITY backfill, metadata-only mail index, localhost dashboard, WITH_FOUNDER/ON_BEHALF modes; capture-only until speech gates pass. |

| 2026-12-13 | ADR-0025 | Authenticated Vexa browser profile and transparent join compliance gate — ACCEPTED AS RELEASE BLOCKER; JOIN DISABLED | Exact Vexa v0.12.28 source confirms authenticated=true + persistent profile restore/write-back through S3 userdata; current browser contains anti-detection/fingerprint spoofing. Personal Google OAuth and browser profile identity are not yet correlated by a stable supported signal. | Do not enable authenticated Vexa join until local profile provisioning, exact account binding, removal of evasion, human host control, disclosure and consent pass. |


| 2026-12-13 | PR #57 continuation | Hostinger Inbox/Sent provenance + Calendar reconciliation — IMPLEMENTED / CI PENDING | Extend each mail-derived meeting with its actual IMAP source folder; persist it in MeetingRegistry with a compatible SQLite migration. Google Calendar iCalUID + exact start/end is the only automatic mail-to-Calendar match. | Do not merge on subject or client name. Dashboard source display distinguishes Inbox vs Sent and exposes UID. Foundation validation #394 passed 275 deterministic tests, including actual folder provenance, attendees and mail-only attendance intent tests. |


| 2026-12-13 | PR #57 mail-only selection + on-demand viewer | IMPLEMENTED / FOUNDATION CI PASSED (#394 at that stage) | Founder can explicitly select a complete mail-only Inbox/Sent invitation; ICS attendee emails are parsed for context. The mailbox viewer fetches the exact indexed folder/UID using stored UIDVALIDITY and BODY.PEEK only. | Later access-proof hardening supersedes the initial assumption: ICS attendee/organizer fields do not prove Meet access; mail-only intents stay `queued_blocked_access`. No Vexa bot starts. |


| 2026-12-13 | PR #57 access-proof hardening | IMPLEMENTED / FOUNDATION CI-PASSED (#404, 278 tests) | Google Calendar organizer or accepted-attendee response is required for the platform-access preflight. E-mail/ICS attendee and organizer fields are untrusted context and cannot prove Google Meet admission. Same-iCalUID exact matches route to Calendar; same-iCalUID/different-time and ambiguous candidates are blocked. | Mail-only selection stores only a local intent and stays `queued_blocked_access`; no auto-invite, host bypass, Vexa start or participant-facing speech. Authenticated join remains blocked by ADR-0025. |


| 2026-12-13 | PR #57 access-preflight policy | IMPLEMENTED / FOUNDATION CI-PASSED (#407, 279 tests) | Calendar organizer or attendee with `responseStatus=accepted` is required. E-mail/ICS attendee and organizer metadata cannot prove Meet access. Exact iCalUID + occurrence-time matches use the Calendar queue; same-UID/time mismatches and ambiguity are blocked. | Mail-only selections remain `queued_blocked_access`; no auto-invite, host bypass, Vexa start or speech. Authenticated join remains disabled under ADR-0025. |


| 2026-12-13 | PR #57 Calendar source consistency guard | IMPLEMENTED / FOUNDATION CI-PASSED (#407, 279 tests) | Mail-only event cannot be delegated as join-ready from ICS/header attendee data. Same iCalUID exact occurrence must use Calendar queue; same-UID time mismatch, ambiguity, cancellation, or legacy Calendar schema blocks. | Mail-only intent stays `queued_blocked_access`; actual access requires verified Calendar organizer/accepted-attendee evidence or separately verified supported membership. No Vexa bot is started. |

| 2026-12-13 | PR #57 final docs + access preflight | FOUNDATION CI PASSED (#408, 279 tests) | Revalidated the documented Calendar organizer/accepted-attendee access rule, untrusted e-mail/ICS boundary, UID/time conflict rejection and final Project Status/Decision Log updates. | Guest-entry overlay CI is separate from authenticated joining. PR remains draft/unmerged; Mac-side live acceptance and authenticated Vexa work remain blocked. |

| 2026-12-13 | PR #57 final CI evidence | FOUNDATION #411 PASSED (279 tests); VEXA OVERLAY #148 PASSED | Final code/documentation head passes dependency installation, JSON contracts, deterministic tests and required context checks. Vexa overlay patch, join-module tests, TS build and Dockerfile validation also pass. | Neither run proves Mac-local authenticated profile restore or a live Meet. Keep PR draft/unmerged; authenticated joining is still blocked by ADR-0025. |


| 2026-12-13 | PR #57 final current-head verification | FOUNDATION CI-PASSED (#411, 279 tests); VEXA OVERLAY CI-PASSED (#148) | Current PR head `7d59ce1110ef52d266a811e770628e5da6865457`: Foundation contracts/install/deterministic suite/context checks all pass; Vexa v0.12.28 overlay patch is idempotent, join-module tests/TypeScript and thin Dockerfile validation pass. | Overlay CI is not authenticated browser-session or real Meet E2E proof. PR remains draft/unmerged; live Mac, Vexa profile, storage compatibility, browser/OAuth identity binding and consented meeting remain blocked. |


| 2026-12-13 | ADR-0025 implementation amendment | Compose-only authenticated provisioning + transparent browser policy — IN PROGRESS / JOIN FAIL-CLOSED | Upstream Vexa v0.12.28 authenticated-bots guide supports Compose, not Lite; Compose storage-init proves a dedicated userdata prefix policy. Upstream source also contains stealth/fingerprint spoofing, fake-media and humanized-input behavior that conflicts with Quantum-AI transparency. | Separate pinned Compose checkout; human provisioning; same-browser OIDC identity proof; standard Playwright only; no guest fallback. Issues #58–#61 and blueprint docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md track implementation. Existing Lite deployment and volumes remain untouched. |

| 2026-12-13 | PR #62 authenticated Vexa implementation update | CODE IMPLEMENTED / FOUNDATION + VEXA CI PASSED; LIVE JOIN BLOCKED | Same-context Google OIDC PKCE/state, verified email/sub, Keychain-HMAC profile receipt, 90-day freshness, pinned profile-generation env, Compose storage gate, transparent Playwright patch and authenticated-only CAPTURE_ONLY capture path are implemented on feat/authenticated-vexa-compose-runtime. Both Foundation run #49094101603 and dedicated Vexa run #49094101590 passed on head bd89db5911aadc6f5c6079ba0b38850de87e9616. PR #62 is Ready for Review. | PR #62 stays Draft. Host preflight verifies HMAC with macOS Keychain before POST /bots; the bot checks restored receipt fields, generation and visible account but does not independently verify the host HMAC. No live Mac Compose/profile/Meet acceptance. No guest fallback, stealth, speech or participant-triggered Go inference. |

| 2026-12-15 | ADR-0025 founder-Mac acceptance evidence reconciliation | AUTHENTICATED JOIN REMAINS BLOCKED — LOCAL CONFIGURATION INCOMPLETE | Founder-provided terminal output shows Vexa Compose running but authenticated storage fields blank/missing, Whisper attached to existing Lite and Compose networks, no dedicated `quantum-ai-stt`, and local main 50 commits behind fetched origin. | Do not run identity provisioning or create a bot until scoped userdata credentials, storage-init prefix isolation, current Google identity receipt, dedicated STT-only network and spawned-bot connectivity are proven. Preserve existing containers, volumes, local reports and uncommitted local edits. CI is not live Mac/Meet acceptance. |


| 2026-12-17 | ADR-0026 | Retire browser-evasion-dependent Meet capture; prioritize supported post-meeting Meet REST artifacts — PROPOSED | Founder Mac run reached Google's explicit automated-browser rejection. Google Workspace release notes dated 2026-10-28 say Meet Media API is discontinued, closed to new signups and shuts down 2027-01-15; GA Meet REST API supports metadata/events/post-meeting artifacts, not a general live audio bot. | Stop retrying browser provisioning; retain transparent no-evasion policy; implement post-meeting transcript artifact import. Live Vexa remains disabled until an ordinary supported sign-in/admission path is proven. No changes to local containers, volumes or profiles. |


## 2026-12-18 — Dashboard source health reporting
- Decision: source sync status is reported as partial whenever one or more requested sources fail; a mixed success/failure run must not be labelled complete.
- OAuth and Calendar adapters' sanitized errors may be shown with a bounded exception code. Arbitrary exception text remains redacted.
- Implementation branch: `testing/quantum-ai-employee`; tests and local/live evidence remain pending.


## 2026-12-18 — PR #106 validation correction
- Status: IN PROGRESS.
- Evidence: Foundation validation run #768 failed before dashboard tests imported because of a malformed Python continuation at tests/test_dashboard.py:434. Dependency installation and JSON contract validation passed; 388 other tests ran.
- Follow-up: corrected the syntax on `testing/quantum-ai-employee`; pending exact-head CI rerun.
- Impact: no runtime capability or client-readiness status is upgraded.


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


| 2026-12-18 | PR #103/#104 review follow-up | All-day event classification + transcript chunk integrity fixes — IMPLEMENTED / CI PENDING | Unresolved review findings identified that date-only Calendar events were omitted from dashboard lifecycle views and long transcript chunks could be reordered or lose boundary whitespace. Added date-based lifecycle classification using event timezone; added exact whitespace preservation and stable equal-time evidence order; added focused regression tests. | Keep stacked PRs unmerged until exact updated-head Foundation/Vexa CI passes and founder verifies canonical Mac checkout. This does not authorize live speech or change CAPTURE_ONLY. |


## 2026-12-18 — Bounded Hostinger backfill must be operable to completion

- Decision: retain bounded work per IMAP pass for predictable resource use, while providing a multi-pass cursor-resumable command so a first-run mailbox can be indexed without repeatedly editing or restarting the application.
- Implementation: HostingerMailboxMonitor.scan_until_caught_up; dashboard maximum 3 passes; monitor once maximum 5 passes; mail catch-up --max-scans maximum 25 passes. Cursor tuple (folder, UIDVALIDITY, last UID) determines progress; message count alone is insufficient because oversized messages can be skipped while the UID cursor advances.
- Safety: read-only IMAP and metadata-only persistence remain unchanged. Repeated/no-progress cursor state terminates the loop and keeps backlog visible instead of hanging.
- Verification: focused regression tests added; exact-head CI and founder-Mac live Hostinger backfill are PENDING.


## 2026-12-18 — Exact-head verification for Hostinger bounded catch-up

- Commit: `df8033a2eb8438db68343a546ecd36437bc882a8`; PR #107.
- Foundation #874 passed: 454 deterministic tests, JSON contracts, dependency setup, bootstrap validation and mandatory context checks.
- GitGuardian check passed with no secrets detected.
- Vexa #417 passed script/policy checks, upstream Vexa tests/builds and the patched worker image. Runtime image, spawned STT network and storage contract remained pending at the time of this entry.
- Founder-Mac live integration evidence remains separate and has not been inferred from CI.



## 2026-12-18 — Dashboard activity must be grounded in audited operations

- Decision: show activity only from the existing hash-chained audit ledger and show meeting task states only from actual meeting registry / attendance-intent records.
- Privacy: the dashboard read API verifies the complete chain and exposes event type, timestamp and reason code only. Opaque meeting/delegation IDs, actor references, transcript text, mailbox content, secrets and hashes are excluded from activity rows.
- Integrity: a missing ledger is shown as not started; a malformed/tampered ledger is shown as failed; non-private or symlinked files are not read.
- Status semantics: elapsed Calendar events remain "past schedule"; only meeting registry status "completed" contributes to completed-meeting/task counts. Pending attendance intents retain their explicit blocked/event-changed states.
- Verification: regression tests added; exact-head CI and live dashboard/ledger acceptance are PENDING.



| 2026-12-18 | ADR-0027 | Dashboard-driven integration setup with OS credential storage — IMPLEMENTED / EXACT-HEAD CI PENDING | Added loopback Integrations UI, Hostinger Keychain connection setup with read-only sync test, Google PKCE browser OAuth setup with identity/scope verification and Calendar sync, non-secret status and local disconnect endpoints. | Secrets remain in macOS Keychain, not plaintext .env; actual Mac credential and live provider acceptance pending. |
| 2026-12-18 | Founder-approved execution governance | Seven-phase canonical delivery order — ACCEPTED | Phase 0 repository audit; Phase 1 architecture/security; Phase 2 core integrations; Phase 3 meeting runtime; Phase 4 intelligence/conversation; Phase 5 reports/governance; Phase 6 full acceptance. | This sequence is authoritative; execute from the first incomplete dependency, preserve all product requirements and existing zero-cost/security/privacy constraints, and require exact evidence before completion. |


## 2026-12-18 — ADR-0028: restricted commitment authorization must be evidence-backed

- Decision: a caller-supplied boolean is not founder approval. Unknown action types and non-binding conversation labels fail closed in the commitment gate; future conversational turns require a separate Phase 4 policy.
- A restricted commitment requires a recent approval receipt bound to one meeting and one exact commitment type, plus an injected trusted verifier that authenticates the founder approval record.
- The current application has no production verifier/approval UI. Therefore restricted commitments remain blocked; the policy tests use an injected test verifier only to test the boundary and do not claim live authorization.
- Runtime commitment requests also require FULL_DELEGATION or LATE_ARRIVAL_COVER mode, active participant consent and active AI control; CAPTURE_ONLY/NOTES_ONLY, pre-consent, stopped and founder-handover states block before approval verification.
- Implementation/tests are on `phase1/commitment-authorization-hardening`; exact-head CI and review are pending.
- Related findings: local dashboard has no separate local-process authentication boundary; same-user processes can invoke loopback endpoints. CodeQL alert inventory #110 remains open because alert-level annotations were not retrievable through the connected GitHub path. Do not equate green CodeQL workflow with zero open alerts.


## 2026-12-18 — ADR-0026 accepted: stop retrying rejected browser sign-in

- Founder-approved direction: preserve the transparent browser changes and existing Vexa/Docker state; stop trying to force automated Chromium sign-in after Google's explicit rejection; prioritize the supported Meet REST post-meeting transcript-artifact adapter.
- ADR-0025's no-evasion, no-guest-fallback, identity, exact delegation, consent and fail-closed controls remain binding. Only its browser provisioning execution assumption is superseded.
- The Meet REST artifact capability is post-meeting only and cannot be called live meeting attendance or real-time conversation. Implementation, organizer/access constraints, artifact availability and founder-Mac acceptance remain separately pending.


## 2026-12-18 — Phase 1 SIWC local metadata path hardening

- Decision: local SIWC host/client identifier files are pointers/metadata only; all OAuth credentials remain in the OS Keychain.
- Reject symlinked/non-directory config paths, non-owner paths, shared metadata file modes, non-regular files and oversized metadata. Read through O_NOFOLLOW and verify opened inode/device against the lstat result.
- Save client-ID pointer atomically using unique exclusive no-follow temporary files, owner-only mode, fsync and atomic replace. Never use a predictable truncating temp path.
- This does not solve the same-user malware threat or prove the actual founder Mac Keychain backend. Live ACL/revocation checks remain pending.


## 2026-12-18 — SIWC credential save must roll back on pointer failure

- Tokens remain in Keychain. If the local client-ID metadata pointer cannot be atomically saved after Keychain set, attempt to delete the just-created vault record.
- Return a sanitized error; do not leak OS Keychain or filesystem exception details.
- Apply the private app-directory mode through an O_DIRECTORY|O_NOFOLLOW descriptor with fchmod.
- Rollback is best-effort only; actual Keychain ACL and filesystem behavior still requires founder-Mac acceptance.


## 2026-12-18 — Phase 1 trust boundary must be explicit

- Proposed ADR-0029 records that loopback Host/Origin defenses protect against ordinary cross-origin browser/network threats, not a malicious process running as the same macOS user.
- Proposed current single-founder boundary treats the macOS user account as the host security principal; this is not founder-accepted until explicit decision. If same-user processes are in scope, require OS-backed caller isolation and keep the dashboard from acting as an authorization boundary until implemented.
- Phase 1 remains open pending this decision, the real approval verifier/UI and CodeQL alert-level triage.


## 2026-12-19 — SIWC reauthorization must preserve existing Keychain state

- Before replacing a Keychain item during reauthorization, snapshot the prior stored value. If local metadata-pointer persistence fails, restore the previous value; delete only if no previous entry existed.
- If the current item cannot be read, abort before writing. Do not risk destructive rollback of the existing connection.
- Login reads its saved client-ID through the no-follow, owner/mode/size-checked helper.
- Restoration remains best-effort if the Keychain backend itself fails.


## 2026-12-19 — Preserve existing SIWC credentials during reauthorization
- Snapshot the existing Keychain value before overwriting it. If pointer persistence fails, restore the prior record; delete only if the account had no previous value. If inspection fails, refuse the overwrite.
- Validate the saved client-ID metadata before opening the loopback OAuth callback listener.
- Best-effort restoration remains dependent on the OS Keychain accepting the restore call.


## 2026-12-19 — SIWC parent directories must not be writable by other principals
- Validate home and .config directory ownership and reject group/world write permissions.
- Use directory file descriptors and O_NOFOLLOW to create/open .config and the app directory; apply 0700 to the app directory by descriptor.
- Same-user processes remain a separate trust assumption; no claim of local malware protection.


## 2026-12-19 — Portable symlink rejection diagnostics

- Do not rely on one errno for O_NOFOLLOW directory-open failures; Linux/macOS may report different errors.
- Inspect the path component with no-follow stat and report the symlink-specific error only when the entry is actually a symlink. Preserve generic sanitized errors for other failures.
- Keep the tests strict; do not weaken assertions to accommodate a generic error message.


## 2026-12-19 — Final Phase 1 validation and merge boundary
- Current PR #112 head `0a6ee8c32445f3912e273d62b6d89e2585e4c805` passed Foundation #929 (492 tests; 217 traceability test refs) and CodeQL #48 (Python, JavaScript/TypeScript, Actions).
- Strict symlink tests were kept. Two intermediate runs failed only diagnostic-message assertions due to OS-specific errno behavior; no-follow stat classification fixed this and the complete suite passed.
- Do not merge PR #112 while Issue #110's historical high-severity CodeQL alert is untriaged at alert/rule/file/dataflow level, in accordance with AGENTS.md.
- No merge, deployment, local Mac acceptance or product release is claimed.


## ADR-0029 — same-user local processes included (2026-12-19)

**Decision: YES.** The founder explicitly selected a threat model that includes malicious processes running under the same macOS user account. The previous proposed trust boundary that treated the entire macOS UID as trusted is rejected.

**Consequence:** implement and adversarially validate an OS-backed caller-isolation boundary before the local dashboard is treated as an authorization boundary. Host/Origin headers, loopback binding, a bearer token in an ordinary file and Docker packaging alone are insufficient. The specific macOS mechanism remains subject to feasibility proof.

**Deployment direction:** local-first Mac runtime with Docker where compatible; preserve Keychain and host-device access behind a trusted host component. The browser dashboard is the primary control surface and must work in a phone browser in the future; no separate mobile app is required. Remote Cloudflare access/deployment is future work and must not be exposed before local and remote authentication gates pass.

**Status:** founder decision accepted; implementation, security testing and macOS acceptance OPEN.


| 2026-12-21 | ADR-0032 / Phase 1 same-user isolation | Single Quantum-AI app + XPC request signer + macOS 15+ App Group SIP selected as implementation direction — IMPLEMENTATION INCOMPLETE | Compared signed XPC, dedicated macOS service identity and hybrid container alternatives against the founder's same-UID threat model and single-app requirement. Added a Python one-use Ed25519 request verifier primitive and negative tests for tampering, stale/future requests, replay, malformed envelope and bounded replay cache. | The production XPC signer, dashboard route mediation, signed package, App Group data boundary, Keychain mediation, Docker review and founder-Mac acceptance are still missing. Issue #119 remains open; do not claim Phase 1 complete. ₹0 signing/entitlement feasibility must be proven before migration. |
