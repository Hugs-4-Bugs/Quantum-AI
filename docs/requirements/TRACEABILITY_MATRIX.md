# PRD Requirement Traceability Matrix

Baseline: `main` at PR #64 merge commit `47407cbe1a950f0cf2c7352863fa9d75c2470ca3`.
PRD source: `docs/PRODUCT_REQUIREMENTS.md` (blob `0b9cebd1b49dcd264640e1814ce520475308640c`).
Audit date: 2026-12-14.
Scope: repository documentation and recorded implementation/CI evidence. This matrix does not claim live acceptance.

## Status interpretation

- **CODE/CI EVIDENCE RECORDED**: implementation and deterministic/contract CI evidence are described in the current project ledger; not equivalent to live acceptance.
- **PARTIAL / LIVE PENDING**: only primitives or mocked/synthetic coverage are recorded, or target hardware/provider behavior remains unverified.
- **BLOCKED / DEFERRED**: a required provider permission, release boundary, or explicit founder decision prevents the capability.
- **TRACEABILITY GAP**: PRD identifiers or implementation/test evidence are insufficiently unique or explicit to make an auditable claim.

The current permitted release is CAPTURE_ONLY. Participant-facing model inference/speech and autonomous external actions remain disabled.

## Requirement mapping

| PRD requirement(s) | Capability / source-faithful scope | Implementation evidence recorded in repository | Automated verification evidence recorded | Live acceptance / status |
|---|---|---|---|---|
| FR-01, FR-02, FR-41, FR-44 | Calendar is canonical; exact occurrence/timezone/attendees/link resolution; explicit founder delegation only; changes invalidate authority | Google Calendar adapter, event registry, attendance queue; `docs/implementation/REMAINING_INTEGRATIONS.md`; ADR-0023 | Calendar/OAuth/meeting adapter contract and deterministic tests are reported; inspect exact named tests before acceptance | **PARTIAL / LIVE PENDING** — live OAuth, recurrence/sync-token recovery, exact event resolution and delegated join not evidenced |
| FR-03, FR-17, FR-18, FR-19, FR-47 | Least-privilege, provenance-aware founder-approved context; client/founder compartmentalization; founder review/correction; local bounded attachment extraction | Mail/context adapters and local attachment extraction; ADR-0023/0024; `docs/FOUNDER_SETUP_RUNBOOK.md` | MIME/attachment and context tests reported in project ledger; test-name-level mapping still required | **PARTIAL / LIVE PENDING** — live Hostinger access, actual client separation and PDF/DOCX extraction acceptance not evidenced |
| FR-04, FR-14, FR-21, FR-22, FR-62 | Disclosure, explicit active consent, bounded transcript evidence; refusal/withdrawal/failure stops capture and purges buffer | Consent lifecycle, capture gate, transcript bridge; `docs/architecture/MEETING_RUNTIME.md`; ADR-0025 | Consent/state-machine and transcript tests reported; PR #53 CI passed | **CODE/CI EVIDENCE RECORDED; LIVE PENDING** — real participant disclosure, consent, withdrawal and remote stop not evidenced |
| FR-05 | Platform adapter lifecycle: join/lobby/participants/leave/reconnect | Google/Vexa adapters and authenticated Vexa Compose gate; ADR-0025; authenticated runtime blueprint | Mock/contract gates reported; PR #62 post-merge Foundation and dedicated Vexa workflows passed | **PARTIAL / LIVE PENDING** — actual Meet admission, lobby, reconnect and leave not evidenced; host admission remains manual |
| FR-06, FR-25, FR-27, FR-37, FR-38 | Live audio I/O, PCM framing, VAD/AEC ordering, cancellation, explicit device selection, offline TTS | macOS audio/DSP and offline TTS primitives; `docs/architecture/MEETING_RUNTIME.md` | Unit-level DSP/audio tests reported | **PARTIAL / HARDWARE PENDING** — target-device route, real-room AEC, loopback and Meet audibility not evidenced |
| FR-07, FR-21, FR-23, FR-24, FR-39 | Finalized transcript with timestamps; evidence-linked report; diarization labels remain unverified absent validated source-separated evidence | Vexa transcript bridge, in-memory evidence buffer, report builder/export; PR #53; meeting runtime docs | PR #53 post-merge run #267 passed; timestamp alias/finalized-segment gates documented | **CODE/CI EVIDENCE RECORDED; LIVE E2E PENDING** — no live finalized transcript-to-private-report acceptance recorded; no mixed-channel diarization claim |
| FR-08, FR-09, FR-33 | Officially authorized ChatGPT Go only; conversational turn-taking/discovery; full delegation/late arrival require entitlement | Runtime policy documents inference restriction; `docs/architecture/MEETING_RUNTIME.md` | Policy/contract tests may prove blocking only | **BLOCKED / DEFERRED** — current SIWC/Go authorization boundary prevents participant-triggered inference; no substitute model permitted |
| FR-10, FR-26 | Barge-in cancellation; authenticated founder presence from stable platform identity, never display-name/voiceprint inference | Audio cancellation primitives and founder-presence state/adapter are described in implementation docs | Unit/state tests reported | **PARTIAL / LIVE PENDING** — physical interruption and authenticated participant signal on real Meet not evidenced |
| FR-11, FR-13 | Distinguish facts/hypotheses/requests/commitments; deterministic guardrails for consequential commitments | Founder-review report and authority/commitment policy primitives | Unit/policy tests reported in project status | **CODE EVIDENCE / LIVE REVIEW PENDING** — no real meeting review evidence; current CAPTURE_ONLY does not speak or commit |
| FR-12 | Founder joins and takes over; AI defers | Handover state machine documented in meeting runtime | Unit/state tests reported | **PARTIAL / HARDWARE + LIVE PENDING** — real authenticated founder arrival and handover not evidenced; AI speech stays disabled |
| FR-15 | Safe leave and private report | Capture lifecycle and local DOCX/PDF report export | Report/unit tests reported; PR #53 first-finalized-transcript gate | **CODE/CI EVIDENCE; LIVE E2E PENDING** — actual Meet leave and non-empty evidence-backed private report not evidenced |
| FR-16, FR-40 | Privacy-minimized append-only hash-chained audit; tamper detection/fail closed | Local audit ledger documented in remaining integrations | Ledger tests/security checks reported | **CODE EVIDENCE / OPERATIONAL PENDING** — target Mac tamper, retention and deletion evidence outstanding |
| FR-20, FR-48 | No automated outbound mail or Calendar mutations absent separate authorization | Read-only adapter boundaries and disabled outbound actions; ADR-0023/0024 | Read-only adapter tests reported | **POLICY/CODE BOUNDARY RECORDED** — retain disabled; no outbound authority approved |
| FR-31, FR-32, FR-34, FR-35, FR-36 | Explicit foreground CAPTURE_ONLY command; no inference/speech/actions; stop on interrupt/failure; private founder report | CLI capture path, operator attestation and CAPTURE_ONLY policy; PR #53 and project docs | Deterministic capture/consent/transcript tests reported | **CODE/CI EVIDENCE; LIVE PENDING** — real operator-attested consented meeting not accepted |
| FR-42 (first occurrence in ADR-0023 section), FR-49–FR-53 | Hostinger Inbox + server-identified Sent; UID/UIDVALIDITY backfill/cursors; hourly local monitor; ICS/Calendar correlation; loopback dashboard | Mail monitor, folder discovery, cursor/index, LaunchAgent/dashboard; ADR-0024 | Mail parser/monitor/dashboard deterministic tests reported; PR #64 CI final run #49306196711 passed full deterministic suite | **CODE/CI EVIDENCE; LIVE CONFIG PENDING** — real mailbox credentials, first-run backfill, hourly wake catch-up and dashboard operation not evidenced |
| FR-54–FR-57 | WITH_FOUNDER/ON_BEHALF attendance intent; CAPTURE_ONLY; human lobby control; Calendar vs mail-source provenance | Attendance queue/dashboard; ADR-0024 | Queue/dashboard tests reported; dashboard fixture fixed and validated in PR #64 run #553 | **CODE/CI EVIDENCE; LIVE PENDING** — real event source, host decision and meeting acceptance not evidenced |
| FR-58–FR-63 | Persistent founder-provisioned Vexa profile; stable Google identity binding; transparent non-evasive browser; local protected store; disclosure/consent; host admission | PR #62 merged implementation; `docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md`; ADR-0025; issues #58–#61 | PR #62 post-merge Foundation + dedicated Vexa workflow recorded as passed; exact commit in project ledger | **CODE/CI EVIDENCE; LIVE ACCEPTANCE PENDING** — storage prefix proof, human profile provision/restore/write-back, live identity and Meet admission not evidenced |
| FR-64–FR-68 | Mail-only attendance-intent display/selection; complete timezone-aware invitation provenance; Calendar access verification; exact BODY.PEEK; queue-only local records and fail-closed join | Attendance queue, mail viewer, event correlation and authenticated preflight; ADR-0024 extension | Deterministic queue/mail/dashboard tests reported | **CODE/CI EVIDENCE; LIVE PENDING** — live IMAP UIDVALIDITY/BODY.PEEK and exact Google access proof remain unverified |

## Non-functional requirements

The PRD expresses these as unnumbered normative requirements; do not invent NFR IDs.

| PRD NFR | Repository control/evidence | Status |
|---|---|---|
| Reliability: fail closed on missing permission/consent/authority/entitlement | Consent/delegation/runtime gates; quality-gate cases 1–14; authenticated Vexa gate | **CODE/CI EVIDENCE; live failure injection pending** |
| Privacy: least privilege, minimal retention, deletion | Read-only mail; metadata-only index; in-memory transcript evidence; private report; audit ledger | **PARTIAL; end-to-end retention/deletion and backup-expiry proof pending** |
| Security: tenant isolation, secrets hygiene, injection resistance | Keychain and scoped Vexa storage design; prompt-injection/security gates; redacted logs | **PARTIAL; adversarial and Mac operational acceptance pending** |
| Observability: redacted logs, trace IDs, audit events | Local audit ledger and status/dashboard health | **PARTIAL; live operational evidence pending** |
| Maintainability: adapter ports, typed contracts, pinned dependencies, ADRs | Adapter architecture, pinned Vexa v0.12.28, accepted ADRs, quality gates | **CODE EVIDENCE; drift/upgrade controls still require review** |
| Cost: zero incremental monetary spend | Local Mac, local Whisper, no hosted/paid/extra-model architecture boundary | **POLICY/ARCHITECTURE; actual egress/resource/cost evidence pending** |
| Accessibility: multilingual support only after actual tests | Multilingual behavior expectation in PRD | **TRACEABILITY GAP** — language matrix and target-device/provider tests not explicitly mapped |

## PRD traceability defects requiring owner resolution

1. **Duplicate IDs:** FR-42 through FR-48 are defined once in the ADR-0023 local monitoring section and reused with different meanings in the later authenticated Vexa section. Examples: FR-42 is both Hostinger/Gmail source separation and authenticated Compose-only deployment; FR-43 is both Google OAuth identity and human-controlled browser provisioning. This makes references ambiguous across PRD, issues and code. Do not silently renumber accepted requirements. Create a controlled PRD/ADR change that assigns unique identifiers, updates every reference and preserves the original requirement text.
2. **Missing IDs:** FR-28, FR-29 and FR-30 are absent from the functional requirement list. Confirm whether intentionally retired, omitted or reserved; do not infer.
3. **Non-functional requirements are unnumbered:** keep them cited by exact text/section until an approved PRD revision assigns stable IDs.
4. **Test traceability is not yet test-name granular:** project documents summarize test coverage, but this matrix does not yet map every requirement to exact test functions and source lines. This remains Phase 0 work, not a pass.
5. **Issue history is stale:** Issues #58–#61 contain historical statements that PR #62 is Draft/not merged despite PR #62 being merged. The current status must be appended with merge evidence while preserving history.

## Phase 0 exit assessment

**NOT COMPLETE.** Baseline CI is now evidenced and PR #64 is merged, but the FR matrix is an initial grouped audit, not the required final requirement-to-file/test/evidence matrix. Duplicate/missing IDs and test-name-level mapping remain open. Historical issue status must be reconciled. Phase 1 runtime work must not be advanced as though Phase 0 has exited.

## Exact next actions

1. Append a current-status correction to issues #58–#61; retain historical updates and mark stale Draft statements superseded by PR #62 merge.
2. Expand this matrix to exact implementation modules and test function names from the current main tree.
3. Resolve PRD ID collisions/missing FR-28–30 through an explicit PRD change/decision; preserve requirement meaning and update all cross-references.
4. Update roadmap and status documents after each completed slice; Phase 0 stays IN PROGRESS until all four actions have evidence.

## Exact source-path index (verified against current `main`)

The following implementation and verification paths were confirmed through repository search. This is a path-level index, not yet a complete test-function/line-level matrix.

| Requirement group | Implementation source paths | Verification/test paths or contracts | Evidence limit |
|---|---|---|---|
| FR-01/02/41/44/66 — Calendar, event identity and access | `src/quantum_ai/cli.py`; `src/quantum_ai/dashboard.py`; Calendar and Google integration modules referenced by `docs/integrations/GOOGLE_CALENDAR_AND_DUAL_MAILBOX_MONITORING.md` | `tests/test_dashboard.py`; `docs/integrations/GOOGLE_CALENDAR_AND_DUAL_MAILBOX_MONITORING.md`; ADR-0023 | Need enumerate Calendar adapter tests and live OAuth/sync proof. |
| FR-03/17/18/19/47/67 — Mail context and attachments | `src/quantum_ai/mailbox_monitor.py`; mail integration modules documented by `docs/integrations/HOSTINGER_MAIL_READ_ONLY.md` | Mailbox tests under `tests/`; `docs/integrations/GOOGLE_CALENDAR_AND_DUAL_MAILBOX_MONITORING.md`; ADR-0023/0024 | Need exact parser/UID/BODY.PEEK test names and live mailbox evidence. |
| FR-04/14/21/22/24/31–36/62 — Capture, consent and transcript | `src/quantum_ai/capture_runner.py`; transcript bridge documented in `docs/integrations/VEXA_TRANSCRIPT_BRIDGE.md`; foreground workflow in `docs/integrations/CAPTURE_ONLY_CLI.md` | PR #53 tests; `tests/` transcript/capture/consent suites; ADR-0022 | CI validates contracts/mocks; no live admission/transcript accepted. |
| FR-05/43/58–61/63/68 — Authenticated Vexa | `docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md`; Vexa preparation/provisioning/preflight scripts listed by that blueprint; PR #62 merged commit | Dedicated Vexa workflow #49105705680 and Foundation #49105705625 on `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`; issues #58–#61 | Code/CI pass only; Mac storage/profile/identity/Meet gates pending. |
| FR-06/10/25/27/37/38 — Audio and barge-in | Audio host and DSP primitives documented in `docs/architecture/ACOUSTIC_MEDIA_PRIMITIVES.md`; `docs/integrations/AUDIO_DUPLEX_CONTROLLER.md`; `docs/integrations/MACOS_AUDIO_AND_LOCAL_TTS.md` | Audio unit tests under `tests/`; corresponding architecture acceptance notes | No target Mac/Meet loopback, acoustic AEC or audibility proof. |
| FR-07/23/39 — Reports and attribution | `src/quantum_ai/capture_runner.py`; report modules documented by `docs/implementation/REMAINING_INTEGRATIONS.md`; transcript contract in `docs/integrations/VEXA_TRANSCRIPT_BRIDGE.md` | Report/transcript tests under `tests/`; PR #53 post-merge run #267 | No live report acceptance; diarization remains unverified. |
| FR-16/40 — Audit | Audit ledger modules documented in `docs/implementation/REMAINING_INTEGRATIONS.md` and `docs/PROJECT_STATUS.md` | Audit/security tests under `tests/`; `docs/testing/QUALITY_GATES.md` | Need exact function/line references and Mac tamper/retention tests. |
| FR-42 (ADR-0023 meaning)/49–57 — Inbox/Sent, hourly monitor and dashboard | `src/quantum_ai/mailbox_monitor.py`; `src/quantum_ai/dashboard.py`; `src/quantum_ai/cli.py`; `docs/integrations/HOURLY_MAIL_MONITORING_AND_MEETING_DASHBOARD.md` | `tests/test_dashboard.py`; mailbox/monitor tests under `tests/`; PR #64 run #49306196711 | Dashboard deterministic suite passed; live IMAP and LaunchAgent acceptance pending. |

### Confirmed test name from CI remediation
- `tests/test_dashboard.py::test_snapshot_separates_inbox_sent_and_uses_calendar_as_schedule` — time-relative Asia/Kolkata fixture; passed in PR #64 Foundation validation run #49306196711 (run 553).

### Traceability work still open
- Search results verify implementation path names but do not expose a complete test inventory. The next audit must fetch the relevant test files and enumerate exact test function names per requirement, including negative/failure-path tests. Do not treat directory-level references as test-level completion.
- PR #62 workflow evidence is recorded on exact merged commit `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`: Foundation #49105705625 and Vexa authenticated Compose/transparent-browser #49105705680 both passed.
- Issue #58–#61 current-status corrections have been appended; their old historical Draft statements remain for audit history but are explicitly superseded.
