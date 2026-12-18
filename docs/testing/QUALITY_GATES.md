# Verification Strategy and Release Gates

## Capability status vocabulary
Use NOT STARTED, IN PROGRESS, BLOCKED, PASS, FAIL. PASS must link exact commit/config, command, timestamp and evidence. Documentation alone never marks runtime capability PASS.

## Test layers
- Unit: state machine, policy engine, delegation expiry/revocation, context classification, authorization, transcript normalization, report schema validation and DOCX/PDF export.
- Contract: calendar, meeting, transcription, Go reasoning and speech adapters against pinned schemas/mocks.
- Integration: OAuth scopes/refresh/revocation, join/lobby/leave/reconnect, media routes, storage and retention.
- Adversarial: prompt injection in speech/chat/email/PDF; spoofed links; cross-client retrieval; consent withdrawal; ambiguous meeting; replay; transcript negation errors; tool escalation.
- E2E: real consenting test meeting with multiple participants, interruptions, founder late arrival, speech, leave and report.
- Operations: resource use, network egress, cost, crash/restart, backup and deletion.

## Mandatory cases
1. Missing/ambiguous delegation → no join.
2. Expired/revoked delegation → no join or safe leave.
3. Wrong event/platform/link → block.
4. Consent absent/refused/withdrawn → no capture/active participation; stop if active.
5. No Go inference entitlement → no inference and no substitute model.
6. Model/network limit → safe mode; no fabricated response.
7. Join, lobby, participant events, reconnect and clean leave.
8. Multiple speakers, overlap, noise and language variants.
9. Low-confidence names/dates/currency/quantities/negations → clarification/read-back.
10. Speech latency, echo, barge-in stop and duplicate prevention.
11. Founder late join → accurate handover and founder resumes lead.
12. Unauthorized pricing/scope/date/legal/hiring/financial request → escalate/decline commitment.
13. Prompt injection/private-data request → deny.
14. Transcript gaps/speaker uncertainty surfaced in report.
15. Report has evidence-linked claims, correct owners/dates, consent metadata and privacy labels.
16. Deletion covers primary records, indexes, caches and backup expiry.
17. Local resource budget and egress validated.
18. No paid usage, card-backed trial, auto-charge or external message side effect.

## Client pilot release gate
All critical tests pass on exact deployment; no unresolved severity-1/2 security/privacy defect; disclosure/consent evidence exists; official Go inference path works within terms/limits; join/listen/reason/speak/interrupt/handover/report pass; logs and rollback are reproducible; founder signs off. If any external capability is blocked, pilot stays blocked.


## Authenticated Vexa Compose quality gates (ADR-0025)

1. Lite deployment or unpinned source → no authenticated bot request.
2. BOT_AUTHENTICATED absent/false or scoped BOT_S3 values missing → block.
3. BOT_S3 credentials equal storage root/admin credentials → block.
4. Userdata prefix empty, unsafe or outside the dedicated userdata namespace → block.
5. storage-init prefix proof fails or has not completed successfully → block.
6. Profile provisioning timeout/abort → durable profile remains unchanged.
7. Same-context OIDC email/sub missing, unverified, expired, revoked or mismatched → no POST /bots.
8. Host Keychain-HMAC receipt invalid/tampered, older than 90 days, or inconsistent with current OAuth identity → no POST /bots.
9. Pinned profile generation missing/replaced/mismatched, or session restore/write-back fails → no join.
10. Stealth/fingerprint/automation masking/fake media/humanized input present in the built browser source → CI fails.
11. Ordinary Playwright interaction rejected by Google Meet → report platform limitation; no evasion fallback.
12. Same browser identity already in use by another bot → conflict; no concurrent spawn.
13. Local Whisper not reachable from Compose-spawned bot → block transcription and never fall back to hosted STT.
14. Consent absent/withdrawn, disclosure missing, delegation mismatch or cost gate failure → no join/capture.
15. Live acceptance must independently verify exact Google account, manual host admission, finalized transcript, remote leave, private report and local-only egress on the founder's Mac.


## Mandatory roadmap governance

Before any implementation or testing task, read [`docs/PROJECT_ROADMAP.md`](../PROJECT_ROADMAP.md) and the applicable PRD requirement, blueprint and ADR. Identify the phase, requirement IDs, dependencies and required evidence before changing code.

After each completed slice, update the roadmap and every affected existing project document in the same change set. Record exact test commands/results, commit SHA, PR/CI references and any founder-side live evidence. A missing result stays PENDING/BLOCKED; do not infer PASS from code, mocks, synthetic tests or CI alone. Resume future work from the first incomplete dependency.

The roadmap is the mandatory execution sequence; this file remains the normative verification criteria. In any conflict, the PRD and accepted ADRs govern and the conflict must be resolved explicitly rather than silently weakening a requirement.

## Deterministic time fixtures
- Tests that assert an event is upcoming/past must derive timestamps relative to the test's current clock (with an explicit timezone); fixed dates eventually become past/future and make CI nondeterministic.
- Dashboard regression: `test_snapshot_separates_inbox_sent_and_uses_calendar_as_schedule` uses a future Asia/Kolkata timestamp generated at runtime. Exact PR #64 head passed Foundation validation run #49306196711 (run 553), including deterministic core tests and mandatory context-file validation; PR #64 merged as `47407cbe1a950f0cf2c7352863fa9d75c2470ca3`.

## Phase 0 requirement-specific regression gates (2026-12-18)

- FR-11: raw transcript rows default to `participant_assertion`; no automatic promotion to `fact`, `decision` or `commitment`. Verify source reference, speaker, confidence and founder-confirmation status are preserved in Markdown/DOCX/PDF.
- FR-19: correction must target exactly one existing source reference, require a founder note, preserve the input payload, append history and rebuild decision/open-question projections. Duplicate refs and empty corrections fail closed. The source-driven `quantum-ai report correct` CLI must be tested for source immutability, exact evidence-reference selection, founder-note requirement, owner-only output and no-overwrite behavior; a dashboard editor remains a separate UX item.
- FR-20: CLI exposes no mail send/reply/forward/invite or Calendar create/update/delete/invite commands. Static command-surface tests do not replace egress/call-graph review.
- FR-36: capture remains CAPTURE_ONLY. Negative tests must prove no model call, speech output, Calendar mutation, outbound mail, external report share or commitment path. Existing tests cover portions only; full spy matrix remains required.
- FR-51: LaunchAgent installer must encode RunAtLoad + StartInterval 3600, use absolute binary path, restrict plist permissions to 0600 and refuse overwrite. Live launchctl installation, restart, sleep/wake and Keychain environment acceptance remain Mac-only.



## Requirement traceability gate
- Maintain `docs/requirements/TRACEABILITY_MATRIX.md` for all PRD functional and non-functional requirements.
- A requirement is not auditable until it has a unique stable ID (or exact unnumbered source-section reference), exact implementation module, exact test function/command, exact CI commit/run, and explicit live evidence or PENDING status.
- Current PRD has duplicated FR-42–FR-48 identifiers across sections and missing FR-28–FR-30; do not resolve by silently renumbering. Require a controlled PRD change and update every cross-reference.
- Grouped mapping is an initial audit only and does not satisfy Phase 0 exit. Phase 0 stays IN PROGRESS until test-name-level traceability and identifier remediation are complete.

## Traceability matrix source-path standard
- `docs/requirements/TRACEABILITY_MATRIX.md` now lists verified implementation and contract/document paths per requirement group.
- Directory-level `tests/` references are not sufficient for final traceability. Enumerate exact test function names and failure-path cases for every requirement before Phase 0 exit.
- Duplicate/missing FR identifiers are a PRD defect and require a controlled cross-reference update; do not silently renumber.

## Exact test mapping requirement
The traceability matrix now includes function-name-level test inventory for core Calendar, mailbox, transcript, capture, identity, audio, report, policy, audit and dashboard suites. This is still a grouped inventory; verify positive and negative coverage per individual requirement and add exact source line references before Phase 0 exit. Live integration and hardware evidence remain independent gates.


## Participant identity, addressing and time-awareness gates (FR-69–FR-72)

1. Unmapped diarization cluster remains “Unverified speaker”; display-name-only, email-only, voiceprint, accent and transcript-claim mapping is rejected.
2. Authenticated participant resource and founder-confirmed mapping retain attribution basis and cannot be silently remapped to a conflicting person.
3. Verified names are consistent in Quantum-AI-owned participant context and evidence outputs; no claim that Quantum-AI changes Google Meet's native UI.
4. Greeting uses the meeting IANA timezone, not machine-local timezone; cover morning, afternoon, evening, late-night neutral wording, DST/timezone conversion, invalid timezone and naive clock rejection.
5. Repeat participant contact does not cause repeated greetings.
6. Missing consent or FULL_DELEGATION authorization blocks participant-facing greeting; CAPTURE_ONLY stays silent.
7. Overlap, unknown speaker, low-confidence transcript or stale identity suppresses name-based addressing and triggers clarification/safe stop.
8. Conversational follow-ups remain blocked until official inference authorization/eligibility is verified; no substitute model or alternate request path.


## Google Meet participant roster gates (FR-05/26/69/70)

1. Participant API pagination remains bounded; invalid/repeated page tokens and malformed participant pages fail closed.
2. Roster entries must be bound to the exact conference record's participant resource path; cross-conference/malformed resource names are not exposed.
3. Signed-in identity is marked verified only when the API supplies a syntactically valid stable `users/{id}` resource. Display labels alone never verify identity.
4. Anonymous/phone entries retain their platform label/kind but remain identity-unverified.
5. Roster display labels are sanitized and bounded; duplicate participant resource names are deduplicated.
6. The adapter does not infer or assign diarization speaker clusters to roster entries. That requires explicit founder confirmation or a separately validated mapping source.


## Phase 0 identifier integrity gate
- Every FR-42–FR-48 reference must include its section context: ADR-0023 mail/calendar or ADR-0025 authenticated Vexa browser.
- FR-28–FR-30 remain explicit reserved gaps until a sourced product decision assigns requirements; do not fill by inference.
- Traceability must cover all source PRD IDs plus FR-69–FR-72, with implementation, exact positive/negative test names, CI SHA/run, live evidence or PENDING status.


## Current repository/PR evidence gate — 2026-12-15

- PR #67 merged as `b4ecce772eda4cdcd50f90bbc37892641c47c866`; exact PR Foundation #589 and post-merge #590 passed.
- PR #68 merged as `639bb5b76f478809b4d80daa89560813372e9633`; exact PR Foundation #592 (333 deterministic tests) and post-merge #593 passed.
- PR #69 merged as `a3f0f601bf2f4a7bdd52cca0129805965c8b50f2`; exact PR Foundation #596 and post-merge #597 passed.
- Prior status entries that show these PRs open/pending are historical and must not be used as current release state.
- Phase 0 does not exit until each FR has its exact implementation module, named positive/negative tests, commit-specific CI run, and live acceptance/PENDING state.


## FR-69/FR-70 participant identity propagation gates
1. Free-form labels cannot identify a diarization cluster; assignment fails closed.
2. Named attribution requires a registry-confirmed identity with supported basis, stable participant resource reference and confirmation source.
3. Unmapped transcript segments remain `Unverified speaker`.
4. Verified resource/basis provenance is retained in founder report context.
5. Dashboard never promotes an ordinary platform display name into a verified participant; absent a trusted mapping source, it returns an empty participant-context collection.
6. Consent withdrawal clears evidence/mapping state; report generation remains blocked.


## FR-70 report-export provenance correction — 2026-12-15
- DOCX/PDF export now renders the `MeetingReport.participant_context` collection through the shared section builder, matching Markdown output. Each row retains display label, participant resource reference and attribution basis.
- The JSON export importer deliberately does not accept a caller-supplied `participant_context` field: imported JSON cannot self-assert verified identity provenance. Verified context must originate from the consent-gated evidence pipeline and trusted speaker registry.
- Added a regression test for the shared DOCX/PDF section data. CI pending; no live transcript or client acceptance is implied.


## Local report library quality gates
1. Only regular DOCX/PDF files directly within the configured reports directory are listed.
2. Symlinks and files with group/world permission bits are omitted.
3. API returns metadata only; no report content, download or arbitrary path-read endpoint exists.
4. Missing/unreadable report directories return an empty list without crashing the dashboard.
5. Listing is loopback-only, bounded to 200 records and does not mutate report artifacts.

## Client-demo report destination integration — 2026-12-15
- CLI capture and JSON report export now default to the same private directory indexed by the dashboard: `QUANTUM_REPORTS_DIR` or `~/.local/share/quantum-ai/reports`.
- Default directory creation uses owner-only permissions; an existing directory with group/world permissions or a symlink is rejected rather than silently chmodded or followed.
- Explicit `--output` remains supported. Existing report files are never overwritten; filenames are timestamped and sanitized.
- CI pending. Founder must still verify the actual Mac directory permissions.


## FR-69/FR-70 live roster propagation gates
1. Roster polling uses the approved Google OAuth vault and the exact active conference record for the delegated Meet URL.
2. Participant API failure never blocks transcript capture or creates guessed identities; it disables roster enrichment.
3. Only sanitized platform display labels and API identity-kind metadata are shown.
4. Platform roster is reported separately from speaker attribution; no diarization cluster is automatically mapped.
5. Imported report JSON cannot provide its own platform-roster or verified participant provenance.
6. CAPTURE_ONLY remains silent; roster polling never triggers model inference, greeting or TTS.


## Report presentation provenance tests
- DOCX/PDF shared section test proves platform roster is separate from speaker identity.
- Markdown report test proves the platform roster section is labelled as display metadata and does not become transcript speaker attribution.


## Phase 0 requirement traceability audit gate
1. Every non-reserved FR has an explicit implementation reference or an owned implementation gap.
2. Every FR has a positive test and negative/fail-closed test, or an explicit `NO TEST / GAP` record.
3. Test references resolve to exact current-main test function names.
4. Exact source line ranges, live acceptance and founder approval are tracked separately from CI.
5. No Phase 0 exit while any requirement is unowned or the crosswalk is incomplete.



## Live roster dashboard quality gates
1. Capture publishes roster state only after consented session start and exact Google OAuth/Vexa identity match.
2. State file contains only sanitized display labels, participant kind and signed-in-user-resource presence; it must not contain Google resource IDs, tokens or transcript text.
3. State directory/file permissions are 0700/0600; symlinks and non-private directories fail closed for roster display without blocking transcript capture.
4. Dashboard reads only the dedicated roster snapshot endpoint and escapes all display strings before HTML rendering.
5. Roster state is cleared on capture stop and expires after 45 seconds without refresh.
6. UI explicitly distinguishes platform display labels from verified diarization speaker identity.


## Private report download gates
- Accept only one basename for `.docx` or `.pdf`; reject traversal and symlinks.
- Require the resolved file to remain directly inside the configured reports root, be regular, and have no group/world permissions.
- Open with `O_NOFOLLOW`, re-check the opened descriptor with `fstat`, stream as an attachment, and set no-store/nosniff headers.
- Dashboard download URL-encodes the report basename; metadata API never exposes file content.


## Founder-confirmed speaker attribution gates
- A `SpeakerIdentity` not issued by `SpeakerAttributionRegistry` must be rejected by the evidence pipeline.
- A diarization cluster may be mapped only after explicit founder confirmation of one current roster entry using the `YES <number>` prompt.
- Blank, malformed, out-of-range or absent confirmation leaves the cluster unverified.
- A confirmed mapping must update previously retained segments for that cluster and carry participant resource/basis into report evidence.
- CAPTURE_ONLY remains silent; no participant-facing speech is authorized by identity confirmation.


## Report download same-origin quality gate
- Reject cross-site `Sec-Fetch-Site`, mismatched `Origin`/`Referer`, and browser requests with no same-origin request-context evidence.
- Same-origin dashboard download links remain functional; report bytes remain attachment-only with no-store/nosniff headers.


## Audio device diagnostic gates
- Device inspection must use the device enumeration API only and must not open microphone/speaker streams.
- Report input/output capabilities and host API metadata explicitly.
- Reject a selected route if the chosen output lacks output channels or the Meet microphone lacks input channels.
- Candidate loopback diagnostics never count as proof of actual Meet audibility; two-person consented live tests remain required.


## Release acceptance boundary — 2026-12-15

- Diarization cluster IDs must never be presented as automatic human voice recognition.
- The capture runner may only offer manual founder confirmation for a roster participant whose signed-in Google resource ID matches the authenticated browser identity subject; other participants remain unverified.
- The founder's identity appearing in the same conference does not prove that a client diarization cluster belongs to that founder. A mapping is still a human assertion, not biometric recognition.
- CAPTURE_ONLY must remain free of model calls, TTS, greetings, participant responses and autonomous actions.
- Do not enable FULL_DELEGATION unless official provider authorization and exact permitted use are independently verified.
- Authenticated profile, real Meet capture, finalized transcript, remote leave, report and Mac acoustic acceptance require redacted real-founder evidence. CI and synthetic tests are not substitutes.


## Local audio loopback test quality gates
- Command is opt-in and requires explicit input/output device indexes and 0.5–5 seconds.
- The selected endpoints must be available, input/output capable and have the same device name.
- Stream faults, permission denial, overflow and empty/near-silent return are failures.
- A local returned signal is not evidence of Google Meet injection or remote audibility; second-participant acceptance remains mandatory.

Founder Mac blockers confirmed 2026-12-15:
- Authenticated Vexa is not ready while required Compose values are blank/missing; running containers are not evidence of authenticated readiness.
- Whisper memberships on `vexa-lite-net` and `vexa-v012_vexa` do not satisfy the dedicated STT-only network contract. Preserve them until dedicated network config and rollback are validated.
- CI is not proof of founder-side spawned-bot connectivity, Google identity, Meet admission, transcript, private report, physical audio or handover.
- Inspect Docker image/cache disk usage before additional local Docker builds when available disk is low.


## Scheduled report privacy quality gate
- Direct and scheduled capture must use the same owner-private report destination helper.
- Owner-only report directory mode is 0700; exported report files are 0600.
- Shared or symlinked directories fail closed before the capture callback is invoked.
- The configured `QUANTUM_REPORTS_DIR` and explicit scheduler directory are both supported.

## Consolidated founder acceptance preflight gates
- `quantum-ai acceptance preflight` is read-only and must not print secrets or mutate Docker, browser profiles, credentials, networks or audio routes.
- Authenticated Compose/Google identity, Whisper network configuration and device enumeration are configuration-only checks.
- Spawned-bot-to-Whisper connectivity, actual Meet admission, finalized transcript, remote leave, report generation and physical Meet audio are separate live acceptance gates.
- The report must retain CAPTURE_ONLY, state that voiceprints cannot establish identity, and state that participant-triggered autonomous conversation is blocked without official provider authorization.
- Return non-zero while any required release acceptance gate remains pending or blocked.

- Acceptance preflight must not aggregate manual/unsupported capability checks into a permanently unreachable local-readiness result. `local_preflight_ready` is true only when the four local CAPTURE_ONLY prerequisites pass; exit 0 permits a founder-led internal acceptance attempt, not production/client release. `release_ready` remains false and `release_status=PENDING_LIVE_ACCEPTANCE` while live gates remain pending.
