# PRD Requirement Traceability Matrix

## 2026-12-18 Mac bootstrap and local installation remediation

| Requirement | Implementation | Regression / live evidence | Status |
|---|---|---|---|
| Local CLI bootstrap prerequisite for FR-49–FR-53 monitoring workflow | `scripts/bootstrap-macos.sh` detects Python 3.11+, checks at least 1 GiB free disk, creates .venv only if absent, refuses to replace incomplete .venv, installs `.[reports,mail]`, verifies .venv/bin/quantum-ai. | `scripts/test-bootstrap-macos.sh`; Foundation workflow shell checks and smoke test. Founder Mac run still required. | IMPLEMENTED / CI PENDING on new head; live Mac install pending. |
| FR-51 — LaunchAgent uses exact project CLI executable without relying on interactive PATH | `scripts/install-quantum-ai-monitor-launch-agent.sh` resolves explicit QUANTUM_AI_BIN, PATH, then checkout .venv/bin/quantum-ai; plists are generated through the selected CLI interpreter. It checks existing plists before creating directories and refuses overwrite. | `tests/test_monitor_launch_agent.py::test_installer_finds_repo_virtualenv_without_activated_path`; existing plist generation, no-overwrite, missing CLI tests. | IMPLEMENTED / CI PENDING on new head; macOS launchctl acceptance pending. |
| Local operator setup / secrets hygiene | `docs/FOUNDER_LOCAL_SETUP.md` documents bootstrap, exact venv commands, test, Keychain, Google OAuth, monitor/dashboard, LaunchAgent, report/cache preservation and live release boundary. | Runbook review; real credentials and account validation only on founder Mac. | DOCUMENTED; live setup pending. |

## 2026-12-18 targeted Google Calendar CLI regression

| Requirement | Implementation | Regression evidence | Status |
|---|---|---|---|
| FR-41 | `src/quantum_ai/cli.py`: `google calendar-sync` uses `GoogleTokenProvider.from_vault()` and revalidates the approved identity before read-only sync. | `tests/test_cli_google_auth.py::test_calendar_sync_reuses_vault_credentials_without_shell_secrets` | CODE COMMITTED; exact-head CI and live Google sync PENDING |
| FR-02 / exact meeting resolution prerequisite | `src/quantum_ai/cli.py`: `google resolve` reuses the vault-backed provider. | `tests/test_cli_google_auth.py::test_meet_resolve_reuses_vault_credentials_without_shell_secrets` | CODE COMMITTED; exact-head CI and live Meet API check PENDING |

This targeted addition closes the FR-19 dashboard editing gap at code level: the existing Reports tab can open an owner-private structured source, correct one exact evidence reference with a founder note, save a new immutable correction artifact, and export reviewed DOCX/PDF only after all evidence is founder-confirmed. Exact-head CI and live founder usability remain required.




Baseline: `main` at PR #88 merge commit `dbdde169b7952c3cb8d56f2996c5b4a0196ecbd6`.
PRD source: `docs/PRODUCT_REQUIREMENTS.md` (current main; section-qualified duplicate IDs; see PR #69).
Audit date: 2026-12-15.
Scope: repository documentation and recorded implementation/CI evidence. This matrix does not claim live acceptance.

## Status interpretation

- **CODE/CI EVIDENCE RECORDED**: implementation and deterministic/contract CI evidence are described in the current project ledger; not equivalent to live acceptance.
- **PARTIAL / LIVE PENDING**: only primitives or mocked/synthetic coverage are recorded, or target hardware/provider behavior remains unverified.
- **BLOCKED / DEFERRED**: a required provider permission, release boundary, or explicit founder decision prevents the capability.
- **TRACEABILITY GAP**: PRD identifiers or implementation/test evidence are insufficiently unique or explicit to make an auditable claim.

The current permitted release is CAPTURE_ONLY. Participant-facing model inference/speech and autonomous external actions remain disabled.

## Functional requirement inventory and normalized identifier policy

The source PRD currently defines FR-01–FR-27, FR-31–FR-27 etc.; FR-42–FR-48 are reused in two different ADR sections. The context-qualified references below preserve the original IDs without silent renumbering. FR-28–FR-30 remain explicit gaps and are not invented. New FR-69–FR-72 are the participant-intelligence requirements approved in PR #67.

| ID / source context | Normative requirement summary | Phase / disposition |
|---|---|---|
| FR-01 | Calendar is canonical schedule source; resolve exact event occurrence and timezone. | P0/P2 |
| FR-02 | Meeting selection requires an explicit founder delegation bound to one event occurrence. | P0/P3 |
| FR-03 | Meeting context comes only from approved, least-privilege sources. | P0/P2 |
| FR-04 | Disclose AI identity and obtain explicit participant consent before capture. | P0/P3 |
| FR-05 | Meeting platform adapter must support lifecycle boundaries: join, lobby, participant observation, leave and reconnect. | P0/P1/P3 |
| FR-06 | Audio I/O must use validated PCM framing and explicit device/media routes. | P5 |
| FR-07 | Produce private evidence-linked meeting reports from finalized transcript evidence. | P4 |
| FR-08 | Conversational reasoning requires an officially authorized inference route. | Deferred |
| FR-09 | Adaptive discovery conversation must stay within the approved playbook and authority. | Deferred |
| FR-10 | Speech interruption must cancel active playback safely. | P5 |
| FR-11 | Distinguish facts, hypotheses, assertions, requests, decisions and commitments. | P4/P6 |
| FR-12 | Founder arrival/handover must use authenticated platform identity and transfer control. | P5 |
| FR-13 | High-impact commitments require explicit founder approval. | P3/P6 |
| FR-14 | CAPTURE_ONLY must not invoke model inference or participant-facing speech. | P3 |
| FR-15 | Stop/leave safely and export a private founder-reviewed report. | P3/P4 |
| FR-16 | Persist privacy-minimized append-only audit events and fail closed on tampering. | P6 |
| FR-17 | Founder-approved context must be versioned and provenance-backed. | P2 |
| FR-18 | Separate founder-only and client-safe information; redact sensitive data. | P2/P6 |
| FR-19 | Founder can review/correct extracted decisions before external use through a source-driven founder review workflow in the existing Reports tab. | **IMPLEMENTED IN SOURCE / FOUNDATION TESTED** — private JSON sources are stored beside rendered reports; native-proof-protected detail/correction/export routes use exact evidence refs and founder notes; corrections create new 0600 artifacts and never overwrite the source; DOCX/PDF export requires every evidence/decision row to be founder-confirmed. |
| FR-20 | No automated outbound email or Calendar mutation absent separate approval. | P2/P6 |
| FR-21 | Transcript ingestion is consent-gated, bounded, deduplicated and in-memory by default. | P4 |
| FR-22 | Consent withdrawal immediately stops capture and purges buffered evidence. | P3/P4 |
| FR-23 | Every report claim links to evidence and labels unverified statements. | **IMPLEMENTED IN SOURCE / FOUNDATION TESTED** — serialization normalizes decision rows into the evidence-review register; the export gate rejects any unverified evidence or decision row; unreviewed transcript assertions remain explicitly labelled. |
| FR-24 | Transcript adapter validates meeting identity, finalized segments, timestamps and unverified diarization labels. | P4 |
| FR-25 | Audio adapter validates PCM/VAD/AEC ordering with aligned far-end reference. | P5 |
| FR-26 | Founder presence requires exact signed-in platform user resource and freshness checks. | P3/P5 |
| FR-27 | Duplex pipeline performs AEC before VAD and fails safe on cancellation errors. | P5 |
| FR-28 | Reserved identifier; no requirement with this ID exists in the current source PRD. | GAP — owner/source decision required |
| FR-29 | Reserved identifier; no requirement with this ID exists in the current source PRD. | GAP — owner/source decision required |
| FR-30 | Reserved identifier; no requirement with this ID exists in the current source PRD. | GAP — owner/source decision required |
| FR-31 | CAPTURE_ONLY may join one explicitly delegated meeting after platform, disclosure, consent, media and zero-cost gates pass. | P3 |
| FR-32 | CAPTURE_ONLY must not infer, speak, respond, commit or act autonomously. | P3 |
| FR-33 | FULL_DELEGATION/LATE_ARRIVAL_COVER require verified provider inference authorization. | Deferred |
| FR-34 | Foreground capture requires operator attestation for disclosure, consent and local zero-cost STT. | P3 |
| FR-35 | Foreground capture stops remote capture on interruption, consent loss or runtime/poll failure. | P3/P4 |
| FR-36 | Capture command cannot schedule/invite, call models, speak, respond, commit or share reports. | P3; explicit runtime/CLI negative tests now exist, while live egress acceptance remains separate. |
| FR-37 | Optional macOS microphone capture and PCM playback require explicit device selection. | P5 |
| FR-38 | Offline macOS TTS uses built-in tools; output is not Meet injection without verified loopback. | P5 |
| FR-39 | Never claim diarization from mixed-channel audio; identity needs validated source separation and confirmation. | P4 |
| FR-40 | Persist privacy-minimized append-only hash-chained audit events without transcript/audio/secrets. | P6 |
| FR-41 | Google Calendar is canonical, read-only, recurrence/timezone preserving and sync-token recoverable. | P2 |
| FR-42 | (ADR-0023 — Mail/Calendar identity) Hostinger is primary read-only correspondence; Gmail optional read-only context; mail never authorizes attendance. | P2 |
| FR-43 | (ADR-0023 — Google OAuth identity) Verify stable Google subject and exact email; authenticated Vexa session proves same identity before each join. | P1/P3 |
| FR-44 | (ADR-0023 — Meeting selection) Continuous monitoring may summarize; founder selects one exact occurrence; changes invalidate delegation. | P2/P3 |
| FR-45 | (ADR-0023 — Local control surface) Mac-local surface exposes connector health, upcoming events, eligibility, delegation/revoke/stop, consent and capture status. | P2 |
| FR-46 | (ADR-0023 — Host lobby authority) Unexpected entrants require actual authenticated host and explicit host decision via documented control. | P3 |
| FR-47 | (ADR-0023 — Data compartmentalization) Mail/context data isolated by mailbox/client/event; bounded local extraction; no default external uploads. | P2/P6 |
| FR-48 | (ADR-0023 — Outbound side effects) Email sending and Calendar mutation remain disabled until separate authorization. | P2/P6 |
| FR-49 | Scan Hostinger Inbox and server-identified Sent with read-only IMAPS. | P2 |
| FR-50 | Perform bounded UID/UIDVALIDITY backfill and recoverable per-folder cursors. | P2 |
| FR-51 | Run local monitor at login/hourly while awake; store metadata only in index. | P2; LaunchAgent plist and metadata-only index tests implemented; macOS launchctl acceptance pending. |
| FR-52 | Parse ICS/timezones/Meet URLs and correlate candidates against Calendar. | P2 |
| FR-53 | Provide loopback dashboard for mail, meetings, queue, reports and health. | P2 |
| FR-54 | Support explicit per-event WITH_FOUNDER and ON_BEHALF intent modes. | P2/P3 |
| FR-55 | Current operating mode remains CAPTURE_ONLY; no participant-facing speech. | P3 |
| FR-56 | Unexpected lobby entrants remain under human host control. | P3 |
| FR-57 | Separate Calendar-confirmed events from email-derived candidates and show provenance. | P2 |
| FR-58 | Authenticated Vexa join requires founder-provisioned persistent browser profile; no guest fallback. | P1 |
| FR-59 | Bind browser session to exact verified Google OIDC subject/email in same context; revalidate each join. | P1 |
| FR-60 | No stealth, fingerprint spoofing, fake media or permission evasion; platform rejection is terminal. | P1 |
| FR-61 | Use zero-cost host-protected userdata storage; restore safely and avoid unrelated browser data. | P1 |
| FR-62 | No capture before disclosure, consent, platform permission and local STT readiness. | P1/P3 |
| FR-63 | Lobby admission requires explicit verified actual-host approval. | P3 |
| FR-64 | Attendance Queue may present a full mail-only invitation as separate source; founder selection is one intent only. | P2/P3 |
| FR-65 | Mail-only intent requires timezone-aware start/end, canonical URL and stable source UID; revalidate before join. | P2/P3 |
| FR-66 | Calendar access must prove organizer/accepted attendee/authorized membership; ICS fields do not prove access. | P2/P3 |
| FR-67 | Viewer fetches only exact indexed folder/UID with read-only BODY.PEEK and matching UIDVALIDITY. | P2 |
| FR-68 | Queue only creates/revokes local intent; mail-only remains blocked absent Calendar/platform access proof. | P2/P3 |
| FR-69 | During consented meeting, map diarization cluster to a name only through authenticated platform participant resource or explicit founder confirmation; unknown remains unverified. | P4 |
| FR-70 | Verified speaker context remains distinct; read-only Meet roster is shown during capture and included in a separate platform-metadata report section. | `tests/test_meeting_roster.py::test_reads_platform_labels_without_claiming_speaker_attribution`, `tests/test_capture_runner.py::test_capture_displays_roster_and_includes_it_in_private_report`, `tests/test_report_export.py::test_platform_roster_is_rendered_as_metadata_not_speaker_attribution`, existing evidence-report registry test. Foundation #614 and post-merge #615 passed. | **PENDING** — live Meet roster availability and real report consistency not validated. |
| FR-71 | Authorized time-sensitive greeting uses timezone-aware clock in meeting IANA timezone; neutral fallback on invalid/missing time. | Deferred / P1 helper code |
| FR-72 | Natural addressing/turn-taking only with verified identity, consent and approved inference; clarify on uncertainty and suppress interruption/overlap speech. | Deferred |


## 2026-12-18 implementation follow-up — FR-11 / FR-19 / FR-20 / FR-36 / FR-51

| Requirement | Implementation | Exact regression coverage | Status / remaining proof |
|---|---|---|---|
| FR-11 — distinguish fact/assertion/hypothesis/inference/request/decision/commitment/open question | `src/quantum_ai/report.py::EvidenceKind`; `src/quantum_ai/evidence_report.py::build_report_draft` emits raw transcript as `participant_assertion`, with stable evidence ref, speaker and confidence. No decision/commitment is inferred. | `tests/test_evidence_report.py::test_report_classifies_transcript_as_participant_assertion_with_evidence_ref`; `tests/test_report.py::test_markdown_shows_classified_evidence_and_founder_review_status`; `tests/test_report_export.py::test_evidence_classification_and_founder_review_history_render_in_docx_sections` | IMPLEMENTED / UNIT-TESTED pending exact-head CI. Classification of assertion is automatic and conservative; promotion to fact/decision requires founder correction. |
| FR-19 — inspect/correct extracted decisions before external use | `src/quantum_ai/report.py::correct_report_evidence`; `src/quantum_ai/report_export.py::report_to_dict`, `correct_report_json_dict`, `save_report_json` and `save_corrected_report_json`; `src/quantum_ai/dashboard.py` protected GET `/api/reports/detail` and POST `/api/reports/correct`/`/api/reports/export`; existing Reports tab. Corrections require exactly one evidence reference and a founder note, append review history, create a new 0600 JSON file, and never overwrite the source. | `tests/test_report_export.py::test_founder_can_correct_classified_evidence_and_history_is_preserved`; `tests/test_cli_report_review.py::test_cli_writes_new_private_corrected_json_without_mutating_source`; `tests/test_dashboard_report_review.py::test_structured_report_round_trip_preserves_evidence_and_provenance`; `test_private_json_source_is_owner_only_indexed_and_never_overwritten`; `test_private_json_resolver_rejects_symlinks_traversal_and_permissive_files`; `test_native_protected_report_review_correction_and_export_work_end_to_end`; `test_legacy_decisions_are_added_to_review_register_and_cannot_be_pre_marked_reviewed` | IMPLEMENTED IN SOURCE / FOUNDATION-TESTED. Exact-head CI, native XPC release acceptance and founder-Mac usability remain separate gates. |
| FR-20 — prohibit automated mail/calendar side effects | CLI surface has no mail send/reply/forward/invite or Calendar create/update/delete/invite commands; mail adapter exposes read-only IMAP EXAMINE/BODY.PEEK; Google Calendar adapter is GET/list sync only. | `tests/test_cli_side_effects.py::test_cli_has_no_mail_send_reply_forward_or_invite_commands`; `test_cli_has_no_calendar_create_update_delete_or_invite_commands`; `test_report_export_is_a_local_file_operation_only`; existing `tests/test_mail_intelligence.py` read-only mutation-surface cases | Code-level guard tests committed; CI pending. This is API-surface/CLI proof, not network-egress proof. |
| FR-36 — capture command must not schedule/invite, infer, speak, commit or share | `src/quantum_ai/capture_runner.py::run_capture_command` sets `CAPTURE_ONLY`, `go_inference_authorized=False`, and `media_routes_approved=False`; reports are exported privately and not shared. | `tests/test_capture_runner.py::test_capture_does_not_export_empty_report_when_no_transcript_arrives` asserts CAPTURE_ONLY, inference/media disabled, no TTS/enqueue_speech calls, no empty export; `tests/test_cli_side_effects.py` rejects mail/calendar/send command names; existing supervisor tests cover fail-closed stop. | CODE + deterministic negative checks; exact-head CI pending. Live call-graph/egress proof and founder operational acceptance remain separate. |
| FR-51 — Mac login/hourly monitor while awake, metadata only | `scripts/install-quantum-ai-monitor-launch-agent.sh` creates RunAtLoad + StartInterval=3600 monitor plist, loopback dashboard plist, owner-only plist files, refuses overwrite, and rolls back partial agent startup. | `tests/test_monitor_launch_agent.py::test_installer_generates_read_only_hourly_monitor_and_loopback_dashboard_plists`; `test_installer_refuses_to_overwrite_existing_launchagent_and_preserves_it`; `test_installer_finds_repo_virtualenv_without_activated_path`; `test_installer_uses_repo_virtualenv_when_quantum_ai_is_not_on_path`; `test_installer_fails_clearly_when_cli_and_repo_virtualenv_are_missing`; `test_installer_rolls_back_first_plist_if_second_creation_fails`; `test_installer_rolls_back_monitor_when_dashboard_bootstrap_fails`; `test_installer_rejects_symlinked_log_directory`; metadata-only index test. | Implemented and covered by deterministic tests; actual macOS launchctl bootstrap/login/sleep-wake catch-up remains a Mac acceptance requirement. |

### Identifier disposition

- FR-28–FR-30 remain reserved gaps, not inferred requirements.
- Duplicated FR-42–FR-48 continue to be section-qualified as ADR-0023 mail/calendar vs ADR-0025 authenticated Vexa browser. No silent renumbering.
- NFRs remain unnumbered in the source PRD; add stable NFR IDs only through controlled PRD decision.
- The evidence register implements conservative classification for raw transcript material. It does not establish objective truth; founder review is the only current promotion/correction path.


### Remaining traceability limitations
- This inventory is now function-name-level for core Calendar, mail, transcript, capture, identity, audio, audit, report, policy and dashboard suites. It is not a proof of exhaustive coverage: the matrix still needs every requirement cross-checked against every relevant positive and negative test, and exact source line ranges.
- No test can substitute for live Google OAuth, Hostinger mailbox, authenticated browser profile restore/write-back, actual Meet admission, physical audio, live transcript/report, deletion/retention, egress or cost acceptance.
- Some PRD requirements (notably multilingual accessibility, client/founder data separation, participant disclosure delivery, actual host admission and founder-presence identity signal) have no directly demonstrated live evidence in the current ledger and remain PENDING or BLOCKED.



## Canonical PRD source-line map

The following links identify the exact normative source line in `docs/PRODUCT_REQUIREMENTS.md` for each requirement. FR-42–FR-48 intentionally have two rows each because the source PRD reuses those identifiers in two distinct ADR contexts; the identifiers must remain context-qualified. FR-28–FR-30 are reserved gaps and have no source requirement. FR-73 records the founder's single-application boundary.

| Requirement | Source context | Exact PRD line |
|---|---|---|
| FR-01 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L24](PRODUCT_REQUIREMENTS.md#L24) |
| FR-02 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L25](PRODUCT_REQUIREMENTS.md#L25) |
| FR-03 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L26](PRODUCT_REQUIREMENTS.md#L26) |
| FR-04 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L27](PRODUCT_REQUIREMENTS.md#L27) |
| FR-05 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L28](PRODUCT_REQUIREMENTS.md#L28) |
| FR-06 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L29](PRODUCT_REQUIREMENTS.md#L29) |
| FR-07 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L30](PRODUCT_REQUIREMENTS.md#L30) |
| FR-08 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L31](PRODUCT_REQUIREMENTS.md#L31) |
| FR-09 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L32](PRODUCT_REQUIREMENTS.md#L32) |
| FR-10 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L33](PRODUCT_REQUIREMENTS.md#L33) |
| FR-11 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L34](PRODUCT_REQUIREMENTS.md#L34) |
| FR-12 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L35](PRODUCT_REQUIREMENTS.md#L35) |
| FR-13 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L36](PRODUCT_REQUIREMENTS.md#L36) |
| FR-14 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L37](PRODUCT_REQUIREMENTS.md#L37) |
| FR-15 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L38](PRODUCT_REQUIREMENTS.md#L38) |
| FR-16 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L39](PRODUCT_REQUIREMENTS.md#L39) |
| FR-17 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L40](PRODUCT_REQUIREMENTS.md#L40) |
| FR-18 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L41](PRODUCT_REQUIREMENTS.md#L41) |
| FR-19 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L42](PRODUCT_REQUIREMENTS.md#L42) |
| FR-20 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L43](PRODUCT_REQUIREMENTS.md#L43) |
| FR-21 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L44](PRODUCT_REQUIREMENTS.md#L44) |
| FR-22 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L45](PRODUCT_REQUIREMENTS.md#L45) |
| FR-23 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L46](PRODUCT_REQUIREMENTS.md#L46) |
| FR-24 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L47](PRODUCT_REQUIREMENTS.md#L47) |
| FR-25 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L48](PRODUCT_REQUIREMENTS.md#L48) |
| FR-26 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L49](PRODUCT_REQUIREMENTS.md#L49) |
| FR-27 | Core functional requirements | [PRODUCT_REQUIREMENTS.md#L50](PRODUCT_REQUIREMENTS.md#L50) |
| FR-28 | Reserved identifier; no normative PRD requirement | NO SOURCE — reserved |
| FR-29 | Reserved identifier; no normative PRD requirement | NO SOURCE — reserved |
| FR-30 | Reserved identifier; no normative PRD requirement | NO SOURCE — reserved |
| FR-69 | Participant intelligence | [PRODUCT_REQUIREMENTS.md#L52](PRODUCT_REQUIREMENTS.md#L52) |
| FR-70 | Participant intelligence | [PRODUCT_REQUIREMENTS.md#L53](PRODUCT_REQUIREMENTS.md#L53) |
| FR-71 | Participant intelligence | [PRODUCT_REQUIREMENTS.md#L54](PRODUCT_REQUIREMENTS.md#L54) |
| FR-72 | Participant intelligence | [PRODUCT_REQUIREMENTS.md#L55](PRODUCT_REQUIREMENTS.md#L55) |
| FR-73 | Single Quantum-AI application boundary | [PRODUCT_REQUIREMENTS.md#L56](PRODUCT_REQUIREMENTS.md#L56) |
| FR-31 | ADR-0017 — capture-only operation | [PRODUCT_REQUIREMENTS.md#L104](PRODUCT_REQUIREMENTS.md#L104) |
| FR-32 | ADR-0017 — capture-only operation | [PRODUCT_REQUIREMENTS.md#L105](PRODUCT_REQUIREMENTS.md#L105) |
| FR-33 | ADR-0017 — capture-only operation | [PRODUCT_REQUIREMENTS.md#L106](PRODUCT_REQUIREMENTS.md#L106) |
| FR-34 | ADR-0018 — foreground capture | [PRODUCT_REQUIREMENTS.md#L110](PRODUCT_REQUIREMENTS.md#L110) |
| FR-35 | ADR-0018 — foreground capture | [PRODUCT_REQUIREMENTS.md#L111](PRODUCT_REQUIREMENTS.md#L111) |
| FR-36 | ADR-0018 — foreground capture | [PRODUCT_REQUIREMENTS.md#L112](PRODUCT_REQUIREMENTS.md#L112) |
| FR-37 | ADR-0019 — local audio host | [PRODUCT_REQUIREMENTS.md#L116](PRODUCT_REQUIREMENTS.md#L116) |
| FR-38 | ADR-0019 — local audio host | [PRODUCT_REQUIREMENTS.md#L117](PRODUCT_REQUIREMENTS.md#L117) |
| FR-39 | ADR-0019 — local audio host | [PRODUCT_REQUIREMENTS.md#L118](PRODUCT_REQUIREMENTS.md#L118) |
| FR-40 | Audit persistence | [PRODUCT_REQUIREMENTS.md#L121](PRODUCT_REQUIREMENTS.md#L121) |
| FR-41 | ADR-0023 — Calendar | [PRODUCT_REQUIREMENTS.md#L126](PRODUCT_REQUIREMENTS.md#L126) |
| FR-42 | ADR-0023 — Mail/Calendar | [PRODUCT_REQUIREMENTS.md#L127](PRODUCT_REQUIREMENTS.md#L127) |
| FR-43 | ADR-0023 — Mail/Calendar | [PRODUCT_REQUIREMENTS.md#L128](PRODUCT_REQUIREMENTS.md#L128) |
| FR-44 | ADR-0023 — Mail/Calendar | [PRODUCT_REQUIREMENTS.md#L129](PRODUCT_REQUIREMENTS.md#L129) |
| FR-45 | ADR-0023 — Mail/Calendar | [PRODUCT_REQUIREMENTS.md#L130](PRODUCT_REQUIREMENTS.md#L130) |
| FR-46 | ADR-0023 — Mail/Calendar | [PRODUCT_REQUIREMENTS.md#L131](PRODUCT_REQUIREMENTS.md#L131) |
| FR-47 | ADR-0023 — Mail/Calendar | [PRODUCT_REQUIREMENTS.md#L132](PRODUCT_REQUIREMENTS.md#L132) |
| FR-48 | ADR-0023 — Mail/Calendar | [PRODUCT_REQUIREMENTS.md#L133](PRODUCT_REQUIREMENTS.md#L133) |
| FR-49 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L138](PRODUCT_REQUIREMENTS.md#L138) |
| FR-50 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L139](PRODUCT_REQUIREMENTS.md#L139) |
| FR-51 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L140](PRODUCT_REQUIREMENTS.md#L140) |
| FR-52 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L141](PRODUCT_REQUIREMENTS.md#L141) |
| FR-53 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L142](PRODUCT_REQUIREMENTS.md#L142) |
| FR-54 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L143](PRODUCT_REQUIREMENTS.md#L143) |
| FR-55 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L144](PRODUCT_REQUIREMENTS.md#L144) |
| FR-56 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L145](PRODUCT_REQUIREMENTS.md#L145) |
| FR-57 | ADR-0024 — Mail monitoring / queue | [PRODUCT_REQUIREMENTS.md#L146](PRODUCT_REQUIREMENTS.md#L146) |
| FR-58 | ADR-0025 — Authenticated Vexa browser | [PRODUCT_REQUIREMENTS.md#L151](PRODUCT_REQUIREMENTS.md#L151) |
| FR-59 | ADR-0025 — Authenticated Vexa browser | [PRODUCT_REQUIREMENTS.md#L152](PRODUCT_REQUIREMENTS.md#L152) |
| FR-60 | ADR-0025 — Authenticated Vexa browser | [PRODUCT_REQUIREMENTS.md#L153](PRODUCT_REQUIREMENTS.md#L153) |
| FR-61 | ADR-0025 — Authenticated Vexa browser | [PRODUCT_REQUIREMENTS.md#L154](PRODUCT_REQUIREMENTS.md#L154) |
| FR-62 | ADR-0025 — Authenticated Vexa browser | [PRODUCT_REQUIREMENTS.md#L155](PRODUCT_REQUIREMENTS.md#L155) |
| FR-63 | ADR-0025 — Authenticated Vexa browser | [PRODUCT_REQUIREMENTS.md#L156](PRODUCT_REQUIREMENTS.md#L156) |
| FR-64 | ADR-0024 — Mail-only attendance | [PRODUCT_REQUIREMENTS.md#L161](PRODUCT_REQUIREMENTS.md#L161) |
| FR-65 | ADR-0024 — Mail-only attendance | [PRODUCT_REQUIREMENTS.md#L162](PRODUCT_REQUIREMENTS.md#L162) |
| FR-66 | ADR-0024 — Mail-only attendance | [PRODUCT_REQUIREMENTS.md#L163](PRODUCT_REQUIREMENTS.md#L163) |
| FR-67 | ADR-0024 — Mail-only attendance | [PRODUCT_REQUIREMENTS.md#L164](PRODUCT_REQUIREMENTS.md#L164) |
| FR-68 | ADR-0024 — Mail-only attendance | [PRODUCT_REQUIREMENTS.md#L165](PRODUCT_REQUIREMENTS.md#L165) |
| FR-42 | ADR-0025 — Authenticated Google Meet browser | [PRODUCT_REQUIREMENTS.md#L170](PRODUCT_REQUIREMENTS.md#L170) |
| FR-43 | ADR-0025 — Authenticated Google Meet browser | [PRODUCT_REQUIREMENTS.md#L171](PRODUCT_REQUIREMENTS.md#L171) |
| FR-44 | ADR-0025 — Authenticated Google Meet browser | [PRODUCT_REQUIREMENTS.md#L172](PRODUCT_REQUIREMENTS.md#L172) |
| FR-45 | ADR-0025 — Authenticated Google Meet browser | [PRODUCT_REQUIREMENTS.md#L173](PRODUCT_REQUIREMENTS.md#L173) |
| FR-46 | ADR-0025 — Authenticated Google Meet browser | [PRODUCT_REQUIREMENTS.md#L174](PRODUCT_REQUIREMENTS.md#L174) |
| FR-47 | ADR-0025 — Authenticated Google Meet browser | [PRODUCT_REQUIREMENTS.md#L175](PRODUCT_REQUIREMENTS.md#L175) |
| FR-48 | ADR-0025 — Authenticated Google Meet browser | [PRODUCT_REQUIREMENTS.md#L176](PRODUCT_REQUIREMENTS.md#L176) |
| NFRs | Non-functional requirements (unnumbered in the PRD) | [PRODUCT_REQUIREMENTS.md#L58](PRODUCT_REQUIREMENTS.md#L58) |

## Requirement-by-requirement positive/negative test crosswalk (automatically checked)

Each non-reserved FR has a positive/implementation reference and a negative/fail-closed reference or an explicit no-test/deferred/gap disposition. Test names are parsed from the current `tests/` Python AST by `scripts/check_requirement_traceability.py`; a typo, removed test, missing requirement row or stale PRD source-line link fails Foundation validation. This automated crosswalk is deterministic evidence only; live acceptance remains separate.

| Requirement | Positive / implementation evidence | Negative / fail-closed evidence | Remaining gap / live acceptance |
|---|---|---|---|
| FR-01 | `test_initial_sync_persists_event_and_sync_token`; `test_incremental_sync_uses_saved_token_and_records_cancellation` | `test_expired_sync_token_triggers_full_resync`; `test_rejects_bad_pagination_token` | Live Calendar recurrence/timezone acceptance pending. |
| FR-02 | `test_delegates_exact_calendar_event_without_starting_a_bot` | `test_rejects_unknown_event_and_invalid_mode`; `test_blocks_overlapping_delegated_meetings` | Founder selection and revoke on Mac pending. |
| FR-03 | `test_only_approved_public_facts_are_returned` | `test_unknown_instruction_field_is_rejected`; `test_expired_fact_is_excluded` | Full cross-client compartment isolation not yet demonstrated. |
| FR-04 | `test_capture_refuses_without_operator_consent_confirmation`; `test_capture_requires_consent` | `test_withdrawal_stops_capture_and_speech`; `test_capture_fails_closed_when_local_stt_preflight_fails` | Live disclosure delivery and all-participant consent pending. |
| FR-05 | `test_join_poll_stop_and_report_draft`; `test_bridge_polls_and_stops_remote_bot` | `test_poll_failure_fails_closed`; `test_mismatched_pipeline_meeting_blocks_before_join`; `test_unconfirmed_remote_leave_purges_evidence_and_blocks_report` | Actual Google Meet admission/reconnect pending. |
| FR-06 | `test_callback_routes_pcm_through_controller`; `test_enqueue_speech_synthesizes_and_queues_after_start` | `test_invalid_frame_configuration`; `test_rejects_malformed_pcm_before_opening_device` | Physical device acceptance pending. |
| FR-07 | `test_export_founder_report_connects_live_evidence_to_exporter`; `test_exports_docx_without_overwriting`; `test_exports_pdf_without_overwriting` | `test_rejects_unknown_fields`; `test_rejects_naive_timestamps`; `test_capture_does_not_export_empty_report_when_no_transcript_arrives` | Real transcript-to-report acceptance pending. |
| FR-08 | No positive participant-inference test by design; capability is deferred. | `test_missing_go_authorization_blocks`; `test_participant_triggered_inference_is_always_blocked` | Provider authorization/Go eligibility not established; remains blocked. |
| FR-09 | No implementation/positive test for adaptive discovery conversation. | `test_participant_triggered_inference_is_always_blocked`; `test_no_runtime_flag_can_enable_participant_triggered_inference` | Deferred pending separately approved inference and authority model. |
| FR-10 | `test_speech_barge_in_cancels_active_playback_once` | `test_playback_callback_failure_surfaces_force_stop_requirement`; `test_invalid_frame_fails_without_claiming_cancellation` | Hardware interruption latency pending. |
| FR-11 | `src/quantum_ai/report.py::EvidenceKind` and `src/quantum_ai/evidence_report.py::build_report_draft` classify raw transcript segments conservatively as `participant_assertion` with evidence reference, speaker and confidence. | `tests/test_evidence_report.py::test_report_classifies_transcript_as_participant_assertion_with_evidence_ref`; `tests/test_report.py::test_markdown_shows_classified_evidence_and_founder_review_status`; `tests/test_report_export.py::test_evidence_classification_and_founder_review_history_render_in_docx_sections`; `tests/test_evidence_report.py::test_builds_evidence_linked_draft_without_inventing_decisions` | IMPLEMENTED / UNIT-TESTED. Objective truth, hypothesis, decision or commitment is not inferred; founder review/correction remains required. |
| FR-12 | `test_handover_requires_founder_presence`; `test_requires_two_authenticated_active_identity_samples` | `test_display_name_does_not_prove_identity`; `test_historical_founder_participant_is_not_present` | Live founder arrival and handover pending. |
| FR-13 | `src/quantum_ai/founder_approval.py::FounderApprovalVerifier`; `src/quantum_ai/policy.py::may_make_commitment`; `src/quantum_ai/meeting_runtime.py::request_commitment`; `src/quantum_ai/meeting_supervisor.py::request_commitment`; native host `DashboardHost.swift::founderApproval` NSAlert/bridge; host-only `BrokerService.swift::issueFounderApproval`; durable `AppendOnlyAuditLedger.append_once`. | `tests/test_policy.py::test_restricted_commitment_requires_authenticated_meeting_scoped_approval`; `tests/test_meeting_runtime.py::test_commitment_gate_requires_matching_verified_approval`; `tests/test_founder_approval.py::test_valid_native_signed_receipt_is_accepted_once_and_audited`; `test_receipt_replay_is_blocked_after_verifier_reconstruction`; `test_receipt_cannot_be_reused_for_another_action_summary`; `test_tampered_signature_wrong_principal_and_expired_receipts_fail`; `test_receipt_parser_rejects_unknown_fields_and_noncanonical_encoding`; `test_capture_only_supervisor_never_authorizes_even_a_valid_native_receipt`; `tests/test_audit_ledger.py::test_append_once_durably_rejects_duplicate_event_key`; macOS CryptoKit-to-Python receipt interoperability in `scripts/test-macos-xpc-peer-isolation.sh`. | **NATIVE RECEIPT SIGNING/VERIFICATION IMPLEMENTED / FOUNDATION-TESTED.** A signed host-only XPC receipt is bound to exact meeting/type/action, UID and freshness; one-use consumption is durable and audited. **No consequential side-effect executor is connected.** The actual capture runner remains CAPTURE_ONLY, so valid receipts still cannot authorize commitment execution. Signed production bundle, native founder UX, FULL_DELEGATION authority, and founder-Mac/real-meeting acceptance remain separate gates. |
| FR-14 | `test_capture_only_allows_transcription_without_meet_duplex_route_or_inference` | `test_meeting_speech_remains_disabled_even_with_consent_and_route`; `test_participant_triggered_inference_is_always_blocked` | Live CAPTURE_ONLY acceptance pending. |
| FR-15 | `test_join_poll_stop_and_report_draft`; `test_remote_leave_can_be_retried_after_first_failure` | `test_unconfirmed_remote_leave_purges_evidence_and_blocks_report`; `test_capture_does_not_export_empty_report_when_no_transcript_arrives` | Live remote leave/report acceptance pending. |
| FR-16 | `tests/test_audit_ledger.py::test_appends_hash_chained_records`; `test_file_permissions_are_private`; `src/quantum_ai/dashboard.py::_append_report_audit_event` records only opaque IDs and fixed reason codes for founder report correction/export. | `test_tampering_is_detected`; `test_corrupt_existing_ledger_blocks_future_append`; `test_unexpected_record_fields_are_rejected`; `test_symlinked_ledger_is_rejected_for_append_verify_and_read`; `test_group_or_world_readable_existing_ledger_is_rejected`; `test_group_or_world_accessible_parent_directory_is_rejected`; `test_symlinked_parent_directory_is_rejected`; `tests/test_dashboard_report_review.py::test_report_review_audit_fails_closed_on_corrupt_or_symlinked_ledger`; end-to-end review test verifies no report title/text/email appears in ledger. | CODE/FOUNDATION-TESTED. OS-backed retention, backup/restore, disk-full recovery and actual founder-Mac/App Group tamper acceptance remain pending. |
| FR-17 | `test_only_approved_public_facts_are_returned` | `test_expired_fact_is_excluded`; `test_unknown_instruction_field_is_rejected` | Founder context curation workflow/live approval pending. |
| FR-18 | `test_message_parser_extracts_text_and_attachment_metadata`; `test_on_demand_fetch_uses_indexed_uidvalidity_and_does_not_write_message_body` | `test_oversized_message_is_skipped_before_body_fetch_and_other_messages_continue`; `test_message_parser_rejects_excessive_mime_part_count` | Cross-client data isolation and client-safe redaction remain gaps. |
| FR-19 | `quantum-ai report correct` validates one exact evidence reference, preserves unrelated decisions/questions, and writes a new owner-only JSON artifact; original evidence file remains unchanged. | `tests/test_report_export.py::test_founder_correction_preserves_unrelated_decisions_and_questions`; `test_founder_correction_updates_only_the_matching_open_question`; `tests/test_cli_report_review.py::test_cli_writes_new_private_corrected_json_without_mutating_source`; `test_cli_refuses_to_overwrite_existing_corrected_report`; `test_cli_refuses_correction_output_in_non_private_directory`; `test_cli_rejects_unknown_source_reference_without_creating_output`; `test_cli_rejects_symlinked_source_report`; `test_cli_rejects_group_or_world_readable_source_report`; `test_cli_rejects_symlinked_output_directory` | CLI workflow implemented; exact-head CI and live founder review/dashboard UX tracked separately. |
| FR-20 | `tests/test_cli_side_effects.py::test_mail_and_calendar_connectors_expose_no_write_operations` verifies mail/Calendar adapters expose no write methods; Google Calendar sync is GET-only. | `tests/test_cli_side_effects.py::test_cli_has_no_mail_send_reply_forward_or_invite_commands`; `tests/test_cli_side_effects.py::test_cli_has_no_calendar_create_update_delete_or_invite_commands`; `tests/test_cli_side_effects.py::test_report_export_is_a_local_file_operation_only` | CODE-LEVEL NEGATIVE TESTS RECORDED. Network-egress capture remains a separate operational acceptance item; no automatic mail or Calendar mutations are authorized. |
| FR-21 | `test_ingests_final_segment_and_creates_stable_reference` | `test_partial_segments_are_not_retained`; `test_duplicate_segment_is_ignored`; `test_withdrawal_stops_and_purges_in_memory_evidence` | Live finalized transcript acceptance pending. |
| FR-22 | `test_withdrawal_stops_and_purges_in_memory_evidence`; `test_withdrawal_stops_capture_and_speech` | `test_consent_withdrawal_blocks_ingestion`; `test_refuses_after_consent_withdrawal`; `test_unconfirmed_remote_leave_purges_evidence_and_blocks_report` | Live consent withdrawal and deletion verification pending. |
| FR-23 | `test_builds_evidence_linked_draft_without_inventing_decisions`; `test_report_is_private_and_evidence_linked` | `test_rejects_unknown_fields`; `test_capture_does_not_export_empty_report_when_no_transcript_arrives` | Live report evidence verification pending. |
| FR-24 | `test_ingests_only_completed_and_labels_diarization_unverified`; `test_current_vexa_contract_start_end_fields_are_ingested` | `test_wrong_meeting_rejected`; `test_naive_or_partial_absolute_timestamps_are_rejected`; `test_invalid_confidence_rejected` | Real Vexa transcript delivery pending. |
| FR-25 | `test_nlms_reduces_correlated_echo`; `test_vad_start_hangover_end` | `test_aec_rejects_mismatch_and_nonfinite`; `test_vad_rejects_bad_frame` | Physical audio loopback and acoustic quality pending. |
| FR-26 | `test_requires_two_authenticated_active_identity_samples` | `test_display_name_does_not_prove_identity`; `test_invalid_snapshot_resets_debounce`; `test_malformed_records_fail_unknown` | Live Google Meet presence API pending. |
| FR-27 | `test_aligned_far_end_reference_is_required`; `test_speech_barge_in_cancels_active_playback_once` | `test_invalid_frame_fails_without_claiming_cancellation`; `test_playback_callback_failure_surfaces_force_stop_requirement` | Hardware timing/echo acceptance pending. |
| FR-28 | Reserved identifier; no PRD requirement exists. | N/A | Product-owner/source decision required; do not invent requirement. |
| FR-29 | Reserved identifier; no PRD requirement exists. | N/A | Product-owner/source decision required; do not invent requirement. |
| FR-30 | Reserved identifier; no PRD requirement exists. | N/A | Product-owner/source decision required; do not invent requirement. |
| FR-31 | `test_all_gates_allow_exact_meeting`; `test_capture_only_allows_transcription_without_meet_duplex_route_or_inference` | `test_missing_delegation_blocks`; `test_wrong_meeting_blocks`; `test_expired_delegation_blocks`; `test_missing_go_authorization_blocks` | Actual authenticated join and consent acceptance pending. |
| FR-32 | `test_meeting_speech_remains_disabled_even_with_consent_and_route` | `test_participant_triggered_inference_is_always_blocked`; `test_no_runtime_flag_can_enable_participant_triggered_inference` | Live runtime inspection pending. |
| FR-33 | No positive FULL_DELEGATION acceptance; deferred. | `test_full_delegation_requires_approved_media_routes`; `test_full_delegation_still_requires_go_inference_authorization` | Official provider authorization and eligibility blocked. |
| FR-34 | `test_capture_runner_initializes_runtime_before_readiness_snapshot` | `test_capture_refuses_without_operator_consent_confirmation`; `test_capture_authentication_failure_happens_before_consent_prompt` | Founder operator attestation on Mac pending. |
| FR-35 | `test_join_poll_stop_and_report_draft` | `test_poll_failure_fails_closed`; `test_consent_withdrawal_purges_and_stops`; `test_unconfirmed_remote_leave_purges_evidence_and_blocks_report` | Live stop/leave behavior pending. |
| FR-36 | `tests/test_capture_runner.py::test_capture_does_not_export_empty_report_when_no_transcript_arrives` asserts CAPTURE_ONLY, inference disabled, media routes not approved, no TTS/enqueue_speech, and no empty report. | `tests/test_cli_side_effects.py::test_cli_has_no_mail_send_reply_forward_or_invite_commands`; `test_cli_has_no_calendar_create_update_delete_or_invite_commands`; `test_mail_and_calendar_connectors_expose_no_write_operations` | Deterministic negative checks pass; call-graph/egress proof and Mac acceptance remain pending. |
| FR-37 | `test_enqueue_speech_requires_running_host`; `test_device_status_fault_silences_output` | `test_invalid_frame_configuration`; `test_capture_queue_overrun_fails_closed` | Real device selection and permissions pending. |
| FR-38 | `test_enqueue_speech_synthesizes_and_queues_after_start` | `test_tts_rejects_invalid_text`; `test_callback_after_stop_is_silent_and_skips_dsp` | Meet injection explicitly unverified; loopback hardware test pending. |
| FR-39 | `test_ingests_only_completed_and_labels_diarization_unverified`; `test_unmapped_speaker_stays_unknown` | `test_display_name_is_not_identity_proof`; `test_free_form_speaker_label_cannot_establish_identity` | Source separation and live diarization acceptance not demonstrated. |
| FR-40 | `test_appends_hash_chained_records` | `test_tampering_is_detected`; `test_corrupt_existing_ledger_blocks_future_append` | Operational tamper resistance/backup acceptance pending. |
| FR-41 | `test_initial_sync_persists_event_and_sync_token` and `test_incremental_sync_uses_saved_token_and_records_cancellation` assert HTTP GET with no request body and persisted sync token/status. | `test_expired_sync_token_triggers_full_resync`; `test_rejects_bad_pagination_token`; `test_rejects_bad_token_provider` | Live Calendar OAuth and recurrence/timezone acceptance pending. |
| FR-42 (ADR-0023 mail) | `test_scans_inbox_and_sent_and_persists_per_folder_uid_cursors`; `test_folder_discovery_uses_imap_special_use_sent_attribute` | `test_rejects_non_hostinger_mail_endpoint`; `test_credentials_required_before_connection` | Live Hostinger scan pending. |
| FR-43 (ADR-0023 OAuth) | `test_accepts_only_expected_verified_google_identity`; `test_valid_same_browser_receipt_matches_keychain_oauth_subject` | `test_rejects_other_google_account`; `test_wrong_subject_is_rejected`; `test_receipt_must_match_current_google_oauth_identity` | Live browser/OAuth identity restore pending. |
| FR-44 (ADR-0023 selection) | `test_extracts_distinct_meet_links_and_timezone_from_calendar_events`; `test_registry_claims_only_approved_due_meetings` | `test_missing_timezone_requires_review_not_automatic_schedule`; `test_higher_sequence_reschedule_resets_founder_approval`; `test_cancelled_invitation_revokes_approval` | Live event resolution/delegation pending. |
| FR-45 (ADR-0023 dashboard) | `test_snapshot_separates_inbox_sent_and_uses_calendar_as_schedule`; `test_dashboard_wires_mail_view_and_mail_only_attendance_controls` | `test_dashboard_filters_calendar_history_before_future_event_limit`; `test_all_day_events_require_event_or_explicit_calendar_timezone`; `test_report_metadata_omits_symlinks_and_non_private_files`; `test_report_metadata_rejects_shared_report_directory`; `test_private_report_resolver_rejects_shared_report_directory` | Explicit unauthorized-host negative coverage and live local dashboard acceptance remain pending. |
| FR-46 (ADR-0023 lobby) | `test_verified_host_explicit_approval_admits_exact_request`; `test_unlisted_request_asks_actual_host_and_holds` | `test_client_side_vouch_cannot_admit_guest`; `test_unrecognized_confirmer_cannot_vouch`; `test_confirmation_for_different_request_cannot_vouch` | Live host UI/admission pending. |
| FR-47 (ADR-0023 data) | `test_message_parser_extracts_text_and_attachment_metadata`; `test_on_demand_fetch_uses_indexed_uidvalidity_and_does_not_write_message_body`; `test_persistent_mail_index_schema_contains_metadata_only_columns` | `test_oversized_message_is_skipped_before_body_fetch_and_other_messages_continue`; `test_message_parser_rejects_excessive_mime_part_count` | Raw body and extracted attachment text are excluded from the durable index; cross-client isolation and live egress evidence pending. |
| FR-48 (ADR-0023 outbound) | `tests/test_cli_side_effects.py::test_cli_has_no_mail_send_reply_forward_or_invite_commands`; `test_cli_has_no_calendar_create_update_delete_or_invite_commands`; `test_mail_and_calendar_connectors_expose_no_write_operations`; Calendar sync asserts GET-only/no body. | CLI command-surface and adapter method-surface negative tests | No send/update API is implemented. Static/API contract tests are green; network egress capture remains an operational acceptance item. |
| FR-49 | `test_scans_inbox_and_sent_and_persists_per_folder_uid_cursors`; `test_folder_discovery_uses_imap_special_use_sent_attribute` | `test_list_relevant_folders_requires_a_discovered_sent_folder`; `test_rejects_non_hostinger_mail_endpoint` | Live IMAPS access pending. |
| FR-50 | `test_scans_inbox_and_sent_and_persists_per_folder_uid_cursors`; `test_persistent_mail_index_schema_contains_metadata_only_columns` | `test_failed_uid_fetch_is_reported_as_backlog_and_cursor_is_not_advanced`; `test_uidvalidity_change_restarts_folder_scan_without_deleting_history` | Bounded UID/UIDVALIDITY recovery is unit-tested; live large-mailbox catch-up remains pending. |
| FR-51 | `tests/test_monitor_launch_agent.py::test_installer_generates_read_only_hourly_monitor_and_loopback_dashboard_plists`; `test_installer_refuses_to_overwrite_existing_launchagent_and_preserves_it`; `test_installer_finds_repo_virtualenv_without_activated_path`; `test_installer_uses_repo_virtualenv_when_quantum_ai_is_not_on_path`; `test_installer_fails_clearly_when_cli_and_repo_virtualenv_are_missing`; `test_installer_rolls_back_first_plist_if_second_creation_fails`; `test_installer_rolls_back_monitor_when_dashboard_bootstrap_fails`; `test_installer_rejects_symlinked_log_directory`; `tests/test_mailbox_monitor.py::test_persistent_mail_index_schema_contains_metadata_only_columns` | Existing-plist preservation, PATH/repository-venv resolution, missing-CLI fail-closed behavior, private log directory and partial-install rollback tests | LaunchAgent interval/plist behavior and metadata-only index are unit-tested; actual macOS launchctl bootstrap, login and sleep/wake acceptance remain founder-side. |
| FR-52 | `test_extracts_ics_attendee_emails_and_persists_them`; `test_extracts_distinct_meet_links_and_timezone_from_calendar_events` | `test_quantumai_booking_parser_rejects_date_mismatch_and_bad_timezone`; `test_all_day_calendar_event_is_not_scheduled` | Real invitation corpus acceptance pending. |
| FR-53 | `test_dashboard_wires_mail_view_and_mail_only_attendance_controls`; `test_report_metadata_lists_only_private_docx_pdf_without_reading_contents` | `test_report_metadata_omits_symlinks_and_non_private_files` | Live dashboard use and local report directory permissions pending. |
| FR-54 | `test_delegates_exact_calendar_event_without_starting_a_bot`; `test_supports_on_behalf_mode_as_capture_only_queue_item` | `test_rejects_unknown_event_and_invalid_mode`; `test_revocation_is_persisted` | Founder UX/revoke on Mac pending. |
| FR-55 | `test_capture_only_allows_transcription_without_meet_duplex_route_or_inference` | `test_meeting_speech_remains_disabled_even_with_consent_and_route`; `test_no_runtime_flag_can_enable_participant_triggered_inference` | Live mode acceptance pending. |
| FR-56 | `test_unlisted_guest_is_held_for_actual_host`; `test_verified_host_denial_is_respected` | `test_non_host_participant_cannot_admit_even_if_they_vouch`; `test_unverified_host_claim_cannot_admit` | Live lobby host behavior pending. |
| FR-57 | `test_meeting_registry_preserves_actual_inbox_or_sent_source_folder`; `test_email_ics_invitation_matches_exact_calendar_uid_and_time` | `test_same_calendar_uid_with_different_time_is_not_matched` | Live mail/Calendar reconciliation pending. |
| FR-58 | `test_valid_authenticated_storage_env_passes_without_exposing_secrets`; `test_storage_and_prefix_isolation_pass_before_login` | `test_anonymous_mode_is_rejected`; `test_missing_scoped_credentials_are_rejected`; `test_root_credentials_cannot_be_reused_for_userdata` | Founder Mac profile provisioning/restore pending. |
| FR-59 | `test_valid_same_browser_receipt_matches_keychain_oauth_subject`; `test_receipt_must_match_current_google_oauth_identity` | `test_wrong_email_is_rejected`; `test_wrong_subject_is_rejected`; `test_tampered_or_untrusted_signature_is_rejected` | Live same-browser identity acceptance pending. |
| FR-60 | Authenticated Compose workflow #197/#198 passes prohibited-behavior assertions and patched image builds; `scripts/patch-vexa-transparent-browser.py` adds exact Hungarian/Japanese visible admission CTA selectors without stealth or synthetic input; `tests/test_vexa_transparent_browser_patcher.py` covers selector patching/idempotence. | `test_unknown_upstream_source_is_not_blindly_rewritten`; `test_patcher_adds_exact_hungarian_and_japanese_admission_ctas`; `test_patcher_remains_idempotent_after_localized_selectors_are_present`; Vexa workflow validates pinned patch twice and runs join/browser tests. | Live transparent-browser behavior on founder Mac pending. |
| FR-61 | `test_storage_and_prefix_isolation_pass_before_login`; `test_valid_authenticated_storage_env_passes_without_exposing_secrets` | `test_unsafe_or_non_userdata_prefix_is_rejected`; `test_non_compose_storage_endpoint_is_rejected` | Actual S3 prefix read/write/deny proof on Mac pending. |
| FR-62 | `test_capture_authentication_failure_happens_before_consent_prompt`; `test_capture_fails_closed_when_local_stt_preflight_fails` | `test_capture_refuses_without_operator_consent_confirmation`; `test_capture_does_not_export_empty_report_when_no_transcript_arrives` | Live disclosure/consent/STT ordering pending. |
| FR-63 | `test_verified_host_explicit_approval_admits_exact_request` | `test_explicit_block_and_security_flag_override_host_approval`; `test_confirmation_for_different_request_cannot_vouch` | Actual Meet lobby host control pending. |
| FR-64 | `test_mail_only_invitation_stays_blocked_even_if_ics_lists_google_account` | `test_mail_only_invitation_without_google_identity_is_queued_blocked_access`; `test_mail_only_invitation_with_same_calendar_uid_but_different_time_is_blocked` | Founder selection of exact mail-only invite pending. |
| FR-65 | `test_mail_only_invitation_requires_complete_timed_event_and_meet_link` | `test_plain_text_requires_explicit_timezone_aware_start`; `test_missing_timezone_requires_review_not_automatic_schedule` | Live mail invitation revalidation pending. |
| FR-66 | `test_calendar_attendee_must_accept_invitation_before_access_preflight_passes` | `test_mail_only_invitation_stays_blocked_even_if_ics_lists_google_account`; `test_mail_only_invitation_with_cancelled_calendar_uid_is_blocked` | Live access preflight against founder calendar pending. |
| FR-67 | `test_on_demand_uid_fetch_checks_uidvalidity_and_reads_with_body_peek` | `test_on_demand_uid_fetch_rejects_stale_uidvalidity_before_reading_body` | Live mailbox message view acceptance pending. |
| FR-68 | `test_delegates_exact_calendar_event_without_starting_a_bot`; `test_revocation_is_persisted` | `test_mail_only_invitation_stays_blocked_even_if_ics_lists_google_account`; `test_mail_only_invitation_with_exact_calendar_occurrence_must_use_calendar_queue` | Local intent only; no live bot start from queue is claimed. |
| FR-69 | `test_verified_identity_registry_mapping_is_applied`; `test_founder_confirmed_mapping_is_explicit` | `test_free_form_speaker_label_cannot_establish_identity`; `test_verified_mapping_rejects_arbitrary_label_objects`; `test_display_name_is_not_identity_proof` | Live roster-to-diarization binding pending. |
| FR-70 | `test_reads_platform_labels_without_claiming_speaker_attribution`; `test_capture_displays_roster_and_includes_it_in_private_report`; `test_platform_roster_is_rendered_as_metadata_not_speaker_attribution` | `test_from_vault_rejects_google_identity_mismatch`; `test_platform_roster_is_rendered_as_metadata_not_speaker_attribution` rejects caller-supplied JSON provenance | Live Meet roster and report consistency pending. |
| FR-71 | `test_uses_meeting_timezone_not_host_timezone`; `test_afternoon_and_evening_are_time_aware`; `test_late_night_uses_neutral_hello` | `test_naive_time_is_rejected`; `test_invalid_timezone_is_rejected` | Live meeting timezone source pending. |
| FR-72 | No positive conversational speech test by design; helper only formats greeting when approved | `test_capture_only_and_notes_only_cannot_greet`; `test_missing_consent_or_inference_entitlement_blocks_greeting`; `test_unknown_or_unverified_identity_is_rejected` | Blocked pending provider authorization and Go eligibility; no speech enabled. |
| FR-73 | Existing Quantum-AI dashboard and local runtime are the only founder-facing product surface; internal host/broker/worker components must be packaged and operated as components of the same Quantum-AI product. | `DashboardHost.swift` embeds the existing dashboard in WKWebView; `_PAGE.quantumFetch` sends protected fetches through the main-frame native bridge; the host starts the bundled backend and fails closed when the bridge or protected storage is unavailable. `BrokerService.swift` is the native-host-only approval/request broker; `KeychainBrokerService.swift` is the helper-only credential broker. | **IMPLEMENTED IN SOURCE / RELEASE ACCEPTANCE PENDING** — one `.app` now contains both narrowly scoped XPC services, the existing host/backend and the signed Keychain helper. `tests/test_xpc_service_separation.py::test_approval_broker_does_not_export_keychain_operations`; `test_keychain_broker_exports_only_the_keychain_protocol_and_requires_signed_client`; `test_signed_keychain_helper_validates_parent_process_chain_before_connecting`; `test_embedded_bundle_assigns_disjoint_native_host_and_helper_requirements`; `test_native_host_passes_keychain_helper_only_the_dedicated_service_contract`; `test_python_keyring_adapter_uses_dedicated_service_names_only`; `test_swift_package_builds_two_distinct_xpc_service_executables`; `test_app_group_entitlement_is_limited_to_host_and_backend` lock the two trust boundaries and least-privilege filesystem entitlement scope. Production signing/App Group entitlement, exact signed bundle launch, protected dashboard usability and founder-Mac accessibility acceptance remain open. No second user-facing application may be introduced. |
| FR-73 | Existing Quantum-AI dashboard and local runtime remain the only founder-facing product surface; internal host/broker/worker components must be packaged and operated as components of the same Quantum-AI product. | `DashboardHost.swift` and the existing `_PAGE` implement the same dashboard surface through WKWebView and XPC-backed request authorization; ADR-0031 keeps Vexa Desktop out of the product runtime; the two XPC executables are internal bundle components only. | **IMPLEMENTED IN SOURCE / RELEASE ACCEPTANCE PENDING** — `tests/test_xpc_service_separation.py::test_approval_broker_does_not_export_keychain_operations`; `test_keychain_broker_exports_only_the_keychain_protocol_and_requires_signed_client`; `test_native_host_passes_keychain_helper_only_the_dedicated_service_contract`; `test_swift_package_builds_two_distinct_xpc_service_executables`; `test_app_group_entitlement_is_limited_to_host_and_backend` verify separate host-only approval and helper-only Keychain contracts and App Group entitlement minimization. Signed production bundle, authorized App Group, Mac accessibility and release acceptance remain unproven. No second user-facing application may be introduced. |

### Crosswalk limitations
- This first pass maps the repository's currently named positive and negative test functions. It does not yet contain exact source line ranges or a full assertion-by-assertion audit.
- Requirements marked GAP require new tests or a product-owner decision; they are not accepted because adjacent tests pass.
- Live Mac, Google OAuth, Hostinger, Vexa browser profile, Meet host/admission, physical audio, privacy deletion/retention, egress and cost gates remain founder-side acceptance.

## New participant intelligence requirements (FR-69–FR-72)

| PRD requirement | Capability / implementation | Automated verification | Live acceptance |
|---|---|---|---|
| FR-69 | Registry-issued identity proof is required; founder explicitly confirms a current roster entry with `YES <number>`; mapping backfills earlier retained segments. | `tests/test_capture_runner.py:L101-L124` (explicit confirmation); `L125-L146` (plain YES rejected); `tests/test_evidence_pipeline.py:L37-L45` (free-form label rejected), `L68-L96` (retroactive mapping and forged identity rejected); `tests/test_speaker_attribution.py:L12-L22` (registry confirmation). Foundation #638 and post-merge #641 passed. | **PENDING** — live Meet roster-to-speaker confirmation by founder not validated. |
| FR-70 | Verified speaker context remains distinct; read-only Meet roster is displayed during capture, local dashboard and a separate platform-metadata report section. | `tests/test_meeting_roster.py:L9-L32` (roster metadata only), `L33-L45` (OAuth identity mismatch rejected); `tests/test_capture_runner.py:L100-L147`; `tests/test_participant_roster_state.py:L13-L93` (private permissions, sanitization, clear, expiry, symlink rejection); `tests/test_dashboard.py:L38-L42`; `tests/test_report.py:L8-L32`; `tests/test_report_export.py:L83-L102`. Foundation #624 and post-merge #625 passed. | **PENDING** — live Meet roster availability, Mac permissions and actual dashboard/report consistency not validated. |
| FR-71 | `src/quantum_ai/meeting_interaction.py::build_participant_greeting` uses an explicit aware clock and meeting IANA timezone. | `tests/test_meeting_interaction.py`: `test_uses_meeting_timezone_not_host_timezone`, `test_afternoon_and_evening_are_time_aware`, `test_late_night_uses_neutral_hello`, `test_naive_time_is_rejected`, `test_invalid_timezone_is_rejected`. | **PENDING** — real meeting timezone source and live clock behavior not validated. |
| FR-72 | Deterministic greeting helper re-evaluates `evaluate_join` against exact delegation and runtime readiness; CAPTURE_ONLY/NOTES_ONLY remain silent. Adaptive participant-triggered reasoning remains provider-authorization blocked. | `tests/test_meeting_interaction.py`: `test_capture_only_and_notes_only_cannot_greet`, `test_missing_consent_or_inference_entitlement_blocks_greeting`, `test_wrong_meeting_or_expired_delegation_is_rejected`, `test_unknown_or_unverified_identity_is_rejected`, `test_repeat_contact_does_not_repeat_greeting`. Foundation run #49446823821 / run #588 passed all 331 deterministic tests on `9bc061cbde331317d85021e1391b6374c7d5ffdc`. | **BLOCKED / PENDING** — official inference authorization and Go eligibility are not established; no participant-facing speech enabled. |

The greeting helper formats a deterministic salutation only; it does not invoke an LLM or TTS. This is not evidence that full conversational interaction is enabled.


## Google Meet participant roster implementation follow-up — 2026-12-15

- `src/quantum_ai/google_meet_participants.py` now returns a bounded `ParticipantSnapshot.participants` roster containing the Meet participant resource name, sanitized display label, participant kind and signed-in Google user resource ID where supplied by the API.
- Anonymous/phone/display-name-only entries are explicitly marked `identity_verified=False`; malformed or cross-conference participant resource names are omitted. No diarization cluster is automatically bound to a roster entry.
- Tests: `tests/test_google_meet_participants.py` — `test_fetches_all_pages_and_detects_exact_signed_in_founder`, `test_display_name_without_signed_in_user_is_not_identity_proof`, `test_malformed_participant_resource_is_not_exposed`, plus pagination/token/shape rejection cases.
- Live Google Meet API access and real roster-to-speaker mapping remain PENDING. The roster is API-derived metadata, not proof of who spoke.



## FR-70 live roster dashboard tests
- `tests/test_participant_roster_state.py` covers owner-private permissions, field sanitization, session-scoped clear and stale expiry.
- `tests/test_dashboard.py::test_live_roster_panel_is_wired_to_local_ephemeral_api` verifies the UI panel and dedicated endpoint are present.
- Live Google Meet roster/dashboard refresh and actual Mac permission acceptance remain PENDING.


## Phase 1 SIWC local metadata path hardening — regression evidence

The following exact tests are additional security evidence for the SIWC metadata-only files; they do not prove OAuth entitlement or live Keychain behavior:

- tests/test_siwc.py::test_secure_config_dir_rejects_symlinked_app_directory_without_chmodding_target
- tests/test_siwc.py::test_secure_config_dir_rejects_symlinked_config_parent
- tests/test_siwc.py::test_host_id_reader_rejects_symlink_without_reading_target
- tests/test_siwc.py::test_private_metadata_writer_uses_unique_exclusive_temp_and_never_follows_symlink
- tests/test_siwc.py::test_private_metadata_reader_rejects_symlink_and_shared_permissions
- tests/test_siwc.py::test_save_credentials_uses_owner_private_atomic_metadata_writer


- `tests/test_siwc.py::test_save_credentials_rolls_back_vault_entry_if_pointer_write_fails` — verifies that failed metadata-pointer persistence triggers deletion of the just-created Keychain credential.


- tests/test_siwc.py::test_save_credentials_restores_existing_vault_entry_if_pointer_write_fails — reauthorization rollback restores the prior Keychain record rather than deleting it.
- tests/test_siwc.py::test_save_credentials_fails_closed_if_existing_vault_cannot_be_read — does not overwrite Keychain when the previous record cannot be inspected.


## SIWC parent-directory filesystem regression evidence — 2026-12-19

- `tests/test_siwc.py::test_secure_config_dir_rejects_group_world_writable_config_parent`
- `tests/test_siwc.py::test_secure_config_dir_rejects_group_world_writable_home`
- `tests/test_siwc.py::test_secure_config_dir_opens_app_directory_with_private_mode`

These tests cover local parent directory ownership/mode enforcement. They are deterministic unit tests and do not replace the founder's macOS Keychain or same-user threat-model acceptance.


## SIWC parent-directory regression tests — 2026-12-19
- `tests/test_siwc.py::test_secure_config_dir_rejects_symlinked_home_directory`
- `tests/test_siwc.py::test_secure_config_dir_rejects_group_world_writable_config_parent`
- `tests/test_siwc.py::test_secure_config_dir_rejects_group_world_writable_home`
- `tests/test_siwc.py::test_secure_config_dir_opens_app_directory_with_private_mode`


## Non-functional requirements — stable identifiers and Phase 1 traceability

| NFR | Required evidence / current mapping | Current disposition |
|---|---|---|
| NFR-REL-01 | `src/quantum_ai/policy.py::evaluate_join`, `meeting_runtime.py`, `meeting_supervisor.py`, `capture_runner.py` enforce exact meeting/delegation, expiry, consent, provider entitlement, readiness, remote leave and fail-closed report gates. | `tests/test_policy.py::test_all_gates_allow_exact_meeting`; `test_missing_delegation_blocks`; `test_wrong_meeting_blocks`; `test_expired_delegation_blocks`; `test_missing_go_authorization_blocks`; `test_consent_withdrawal_blocks`; `test_approval_verifier_exception_fails_closed`; `tests/test_meeting_supervisor.py::test_audit_failure_blocks_join`; `test_requires_consent_before_join`; `test_consent_withdrawal_purges_and_stops`; `test_poll_failure_fails_closed`; `test_unconfirmed_remote_leave_purges_evidence_and_blocks_report`; `tests/test_admission_verification.py::test_client_side_vouch_cannot_admit_guest`; `test_unverified_host_claim_cannot_admit`; `test_explicit_block_and_security_flag_override_host_approval`; `tests/test_capture_runner.py::test_capture_refuses_without_operator_consent_confirmation`; `test_capture_fails_closed_when_local_stt_preflight_fails`; `test_capture_authentication_failure_happens_before_consent_prompt`. | CODE/DETERMINISTIC GATES IMPLEMENTED — these named tests cover the core authorization/consent failure paths. Full requirement-clause audit, provider/live meeting reliability and founder-Mac acceptance remain pending. |
| NFR-PRIV-01 | `src/quantum_ai/participant_roster_state.py` sanitizes roster fields, enforces owner-only files, expires stale snapshots after 45 seconds and clears the matching capture session. `src/quantum_ai/mailbox_monitor.py::forget_mailbox_index` deletes one selected mailbox's persisted message metadata, UID cursors and monitor status, enables SQLite secure-delete and compacts the local index; it does not mutate the remote mailbox or another mailbox. | `tests/test_participant_roster_state.py::test_publish_exposes_only_sanitized_active_roster_and_private_permissions`; `test_clear_only_removes_matching_capture_session`; `test_stale_snapshot_expires_and_is_unlinked`; `tests/test_mailbox_monitor.py::test_persistent_mail_index_schema_contains_metadata_only_columns`; `test_forget_mailbox_index_deletes_only_selected_mailbox_metadata`; `test_forget_mailbox_index_rejects_invalid_mailbox_without_mutation`. | PARTIAL — local mailbox-index deletion is implemented; full cross-resource retention/deletion across meeting intents, reports, caches, backups and provider-side records remains unimplemented/unaccepted. No retention duration is invented; the founder must approve a complete retention schedule before automatic expiry is enabled. |
| NFR-SEC-01 | `macos/CallerIsolationPrototype/BrokerService.swift`, `BrokerClient.swift`, `macos/DashboardHostPrototype/DashboardHost.swift`; `src/quantum_ai/dashboard.py`; `tests/test_xpc_service_separation.py::test_approval_broker_does_not_export_keychain_operations`; `test_keychain_broker_exports_only_the_keychain_protocol_and_requires_signed_client`; `test_native_host_passes_keychain_helper_only_the_dedicated_service_contract`; `test_app_group_entitlement_is_limited_to_host_and_backend`. | IMPLEMENTED IN CODE / RELEASE ACCEPTANCE PENDING — the approval/request XPC broker trusts only the signed native host; the WKWebView bridge uses its narrow protocol for main-frame requests and founder approval; the separate Keychain helper is not a trusted peer of this broker. Signed production app-bundle launch and founder-Mac validation remain open. |
| NFR-SEC-02 | `src/quantum_ai/dashboard.py` GET/POST dispatch; `src/quantum_ai/dashboard_auth.py::PROTECTED_ROUTES`; `tests/test_dashboard.py::DashboardNativeAuthorizationTests`. | IMPLEMENTED AT HTTP BOUNDARY — all enumerated protected GET/POST routes fail closed before data access or side effects; direct loopback GET/POST integration test returns 403; Swift/Python route parity is CI-tested. Non-API legacy/root shell remains non-sensitive. |
| NFR-SEC-03 | `src/quantum_ai/dashboard_auth.py::DashboardRequestVerifier`; `macos/CallerIsolationPrototype/BrokerService.swift::beginDashboardSession/authorizeRequest`; `DashboardHost.swift`; `tests/test_dashboard_auth.py`. | IMPLEMENTED / CI-TESTED — native Ed25519 proofs bind method, exact target/query, body digest, timestamp and nonce; short expiry, replay cache, session key rotation and request tampering are tested. The macOS XPC harness now kills/restarts the broker and proves stale proofs fail under the new session key; the host terminates fail-closed on broker call error and requires app relaunch. Transparent in-process recovery is not implemented; founder-Mac crash/restart/revocation acceptance remains pending. |
| NFR-SEC-04 | `macos/CallerIsolationPrototype/KeychainBrokerService.swift::keychainGet/keychainSet/keychainDelete`; `macos/KeychainClient/KeychainClient.swift`; `src/quantum_ai/mac_keychain_proxy.py`; `src/quantum_ai/mail_intelligence.py`; `src/quantum_ai/google_oauth.py`; `tests/test_xpc_service_separation.py::test_keychain_broker_exports_only_the_keychain_protocol_and_requires_signed_client`; `test_signed_keychain_helper_validates_parent_process_chain_before_connecting`; `test_python_keyring_adapter_uses_dedicated_service_names_only`; `test_app_group_entitlement_is_limited_to_host_and_backend`. | IMPLEMENTED IN CODE / NOT MAC-ACCEPTED — a dedicated embedded Keychain XPC broker exposes only allowlisted get/set/delete operations and trusts only the signed helper; the helper validates its signed host/backend process chain and connects only to that broker; the approval broker no longer exports Keychain methods or trusts the helper; Python sends secret values over stdin, not argv/environment. Real signing identity, Keychain ACL, process-chain and credential-preservation tests on the founder's Mac remain pending. |
| NFR-SEC-05 | ADR-0032; `scripts/build-quantum-ai-app.sh`; `macos/DashboardHostPrototype/DashboardHost.swift`; `src/quantum_ai/storage.py`; App Group migration tests. | IMPLEMENTED IN CODE / NOT MAC-ACCEPTED — the release builder wires the macOS App Group identifier/entitlement, the host resolves the container and gates dashboard startup, and storage migration is copy-and-verify with originals preserved. Actual macOS 15+ outside-group authorization-denial behavior, entitlement validation under the founder's signing identity and rollback acceptance remain pending. |
| NFR-SEC-06 | `src/quantum_ai/vexa_compose_preflight.py::validate_compose_security_boundary` checks rendered Compose services for privileged mode, host namespaces, added capabilities, device passthrough, unconfined profiles, cross-container volume inheritance, non-loopback published ports, protected App Group/Keychain mounts, absolute host bind mounts and Docker-socket access restricted to the Vexa runtime orchestrator. | `tests/test_vexa_compose_preflight.py::test_compose_boundary_accepts_loopback_ports_and_runtime_only_socket`; `test_compose_boundary_rejects_publicly_bound_host_port`; `test_compose_boundary_rejects_port_without_explicit_loopback_binding`; `test_compose_boundary_rejects_privileged_and_host_namespace_services`; `test_compose_boundary_rejects_docker_socket_for_non_runtime_service`; `test_compose_boundary_rejects_app_group_and_keychain_mounts`; `test_compose_boundary_rejects_absolute_host_bind_mounts`; `scripts/test-vexa-docker-backend-extra-network.py::assert_worker_isolation_payload` checks the actual Docker create payload for no privileged mode, host/shared namespaces, added capabilities, devices, unconfined profiles, published ports, any host bind mount, Docker socket or sensitive environment keys; `assert_worker_isolation_rejects_adversarial_payloads` mutates the actual payload across those threat classes and requires rejection. The Compose validator also rejects provider inference credentials, custom host-bind volume driver options and unapproved host mounts, allowing only the exact read-only `/dev/null` sentinel required by the pinned Vexa runtime and agent-api services. | IMPLEMENTED STATIC RENDERED-CONFIG GATE / NOT END-TO-END ACCEPTED — the gate does not inspect live daemon state, the runtime's dynamic bot-container create payloads, actual mount permissions or founder-Mac host access. The runtime's Docker socket remains a high-privilege orchestrator exception and requires independent code-path/daemon review; worker containers must be separately proven not to receive it. |
| NFR-SEC-07 | `src/quantum_ai/storage_migration.py`; `tests/test_storage_migration.py::test_copy_only_migration_copies_sqlite_json_config_and_reports`; `test_existing_conflicting_destination_is_never_overwritten`; `test_manifest_verification_detects_changed_destination_file`; `test_migration_is_idempotent_after_manifest_is_committed`; `test_symlinked_source_file_fails_without_following_it`. | IMPLEMENTED IN SOURCE / UNIT-TESTED — migration is copy-only, preserves legacy source files, refuses conflicting destination overwrite and symlink traversal, and verifies an idempotent manifest. Live preservation of existing founder-Mac App Group/SQLite/Keychain/Docker volumes and signed rollback remains pending. |
| NFR-SEC-08 | `tests/test_dashboard_auth.py`; `scripts/test-macos-xpc-peer-isolation.sh`; `tests/test_dashboard.py::DashboardNativeAuthorizationTests`; `tests/test_xpc_service_separation.py::test_dashboard_fails_closed_after_broker_restart_requires_fresh_session`; `test_xpc_harness_restarts_crashed_broker_and_rejects_stale_session_proof`. | PARTIAL — malformed proof, expiry, replay, concurrency, tampering, cache exhaustion, session-key rotation, direct HTTP denial, broker crash/restart, stale session-ID rejection, fail-closed host interruption handling and ad-hoc signed broker upgrade/rollback with stale-session invalidation are implemented/tested. Production Developer ID-signed update/rollback and founder-Mac acceptance remain outstanding; recovery requires operator relaunch, not transparent in-process rekeying. |
| NFR-SEC-09 | FR-73; `AGENTS.md`; `scripts/build-quantum-ai-app.sh`; `.github/workflows/macos-app-bundle.yml`; `DashboardHost.swift`; Python dashboard `_PAGE`; `BrokerService.swift`; `KeychainBrokerService.swift`; ADR-0032; `tests/test_xpc_service_separation.py::test_embedded_bundle_assigns_disjoint_native_host_and_helper_requirements`; `test_swift_package_builds_two_distinct_xpc_service_executables`; `test_app_group_entitlement_is_limited_to_host_and_backend`. | IMPLEMENTED IN SOURCE / NOT RELEASE-ACCEPTED — the single `.app` embeds the existing dashboard host/backend plus distinct host-only approval/request XPC and helper-only Keychain XPC services, with separate code-signing requirements. Ad-hoc CI is not production signing or proof of founder-Mac operation. |
| NFR-SEC-10 | macOS CI prototypes and future signed founder-Mac release evidence. | GAP — CI ad-hoc signing is not release acceptance. |
| NFR-SEC-11 | ADR-0029 and issue #120. | POLICY RECORDED / no remote exposure authorized. |
| NFR-SEC-12 | ADR-0032 residual risk section. | DOCUMENTED / runtime and Mac acceptance pending. |
| NFR-OBS-01 | `src/quantum_ai/audit.py` creates metadata-only audit events; `audit_ledger.py` enforces private hash-chained records; mailbox/dashboard/OAuth adapters expose sanitized status/error surfaces. | `tests/test_audit_ledger.py::test_audit_event_accepts_opaque_resource_identifiers`; `test_audit_event_rejects_free_form_pii_and_secret_like_metadata`; `test_audit_event_rejects_unregistered_event_type`; `test_unexpected_record_fields_are_rejected`; `test_read_recent_verifies_chain_and_returns_bounded_minimal_rows`; `test_file_permissions_are_private`; `tests/test_mailbox_monitor.py::test_mailbox_failure_is_visible_without_persisting_exception_text`; `tests/test_dashboard.py::test_calendar_refresh_redacts_untrusted_exception_text`; `tests/test_auth_lifecycle.py` non-secret status tests. | PARTIAL — metadata-only audit and selected redaction contracts are implemented/tested. Exhaustive application log scan, third-party image/transitive telemetry, DNS/network egress and developer-tool output review remain open. |
| NFR-MAINT-01 | `src/quantum_ai/policy.py` is kept independent from platform/I/O adapters and exposes frozen, slotted typed dataclasses; project dependency declarations live in `pyproject.toml`; architecture decisions are versioned ADRs. | `tests/test_architecture_contracts.py::test_security_policy_has_no_platform_or_io_adapter_dependencies`; `test_policy_contracts_are_immutable_typed_dataclasses`; `test_project_dependencies_are_declared_in_project_metadata`; `tests/test_policy.py` policy gate tests. | PARTIAL — core policy-layer independence and typed contracts now have AST regression checks. A complete module dependency graph audit and a reproducible exact-version/hash lockfile remain unimplemented; `pyproject.toml` currently uses bounded version ranges rather than a complete lock. |
| NFR-COST-01 | `AGENTS.md`, ADR-0005, signing feasibility gate in ADR-0032. | POLICY RECORDED / zero-cost entitlement feasibility unproven. |
| NFR-ACC-01 | `src/quantum_ai/dashboard.py::_PAGE`; `tests/test_dashboard_accessibility.py` — programmatic names for form controls, ARIA tab/panel relationships, arrow/Home/End keyboard navigation, skip link, main landmark, visible focus, scoped table headers and unique IDs. | IMPLEMENTED IN SOURCE / FOUNDATION-TESTED — deterministic accessibility contract checks exist. Actual VoiceOver/screen-reader behavior, contrast, localized end-to-end UI and founder-Mac usability acceptance remain pending. |
