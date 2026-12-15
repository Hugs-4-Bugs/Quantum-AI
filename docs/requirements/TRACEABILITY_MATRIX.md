# PRD Requirement Traceability Matrix

Baseline: `main` at PR #76 merge commit `0d2af1d6165b267bd63d3fa63bafc9687212a49d`.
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
| FR-19 | Founder can review/correct extracted decisions before external use. | P4 |
| FR-20 | No automated outbound email or Calendar mutation absent separate approval. | P2/P6 |
| FR-21 | Transcript ingestion is consent-gated, bounded, deduplicated and in-memory by default. | P4 |
| FR-22 | Consent withdrawal immediately stops capture and purges buffered evidence. | P3/P4 |
| FR-23 | Every report claim links to evidence and labels unverified statements. | P4 |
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
| FR-36 | Capture command cannot schedule/invite, call models, speak, respond, commit or share reports. | P3 |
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
| FR-51 | Run local monitor at login/hourly while awake; store metadata only in index. | P2 |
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

### Remaining traceability limitations
- This inventory is now function-name-level for core Calendar, mail, transcript, capture, identity, audio, audit, report, policy and dashboard suites. It is not a proof of exhaustive coverage: the matrix still needs every requirement cross-checked against every relevant positive and negative test, and exact source line ranges.
- No test can substitute for live Google OAuth, Hostinger mailbox, authenticated browser profile restore/write-back, actual Meet admission, physical audio, live transcript/report, deletion/retention, egress or cost acceptance.
- Some PRD requirements (notably multilingual accessibility, client/founder data separation, participant disclosure delivery, actual host admission and founder-presence identity signal) have no directly demonstrated live evidence in the current ledger and remain PENDING or BLOCKED.


## New participant intelligence requirements (FR-69–FR-72)

| PRD requirement | Capability / implementation | Automated verification | Live acceptance |
|---|---|---|---|
| FR-69 | Registry-backed `SpeakerIdentity` is required by evidence ingestion; free-form labels are rejected; participant resource + basis retained. | `tests/test_evidence_pipeline.py::test_free_form_speaker_label_cannot_establish_identity`, `::test_verified_identity_registry_mapping_is_applied`, `::test_verified_mapping_rejects_arbitrary_label_objects`. | **PENDING** — live roster-to-diarization binding not validated. |
| FR-70 | Verified speaker context remains distinct; read-only Meet roster is displayed during capture and included in a separate platform-metadata report section. | `tests/test_meeting_roster.py::test_reads_platform_labels_without_claiming_speaker_attribution`, `tests/test_capture_runner.py::test_capture_displays_roster_and_includes_it_in_private_report`, `tests/test_report_export.py::test_platform_roster_is_rendered_as_metadata_not_speaker_attribution`, plus evidence-report registry mapping test. Foundation #614 and post-merge #615 passed. | **PENDING** — live Meet roster availability and actual report consistency not validated. |
| FR-71 | `src/quantum_ai/meeting_interaction.py::build_participant_greeting` uses an explicit aware clock and meeting IANA timezone. | `tests/test_meeting_interaction.py`: `test_uses_meeting_timezone_not_host_timezone`, `test_afternoon_and_evening_are_time_aware`, `test_late_night_uses_neutral_hello`, `test_naive_time_is_rejected`, `test_invalid_timezone_is_rejected`. | **PENDING** — real meeting timezone source and live clock behavior not validated. |
| FR-72 | Deterministic greeting helper re-evaluates `evaluate_join` against exact delegation and runtime readiness; CAPTURE_ONLY/NOTES_ONLY remain silent. Adaptive participant-triggered reasoning remains provider-authorization blocked. | `tests/test_meeting_interaction.py`: `test_capture_only_and_notes_only_cannot_greet`, `test_missing_consent_or_inference_entitlement_blocks_greeting`, `test_wrong_meeting_or_expired_delegation_is_rejected`, `test_unknown_or_unverified_identity_is_rejected`, `test_repeat_contact_does_not_repeat_greeting`. Foundation run #49446823821 / run #588 passed all 331 deterministic tests on `9bc061cbde331317d85021e1391b6374c7d5ffdc`. | **BLOCKED / PENDING** — official inference authorization and Go eligibility are not established; no participant-facing speech enabled. |

The greeting helper formats a deterministic salutation only; it does not invoke an LLM or TTS. This is not evidence that full conversational interaction is enabled.


## Google Meet participant roster implementation follow-up — 2026-12-15

- `src/quantum_ai/google_meet_participants.py` now returns a bounded `ParticipantSnapshot.participants` roster containing the Meet participant resource name, sanitized display label, participant kind and signed-in Google user resource ID where supplied by the API.
- Anonymous/phone/display-name-only entries are explicitly marked `identity_verified=False`; malformed or cross-conference participant resource names are omitted. No diarization cluster is automatically bound to a roster entry.
- Tests: `tests/test_google_meet_participants.py` — `test_fetches_all_pages_and_detects_exact_signed_in_founder`, `test_display_name_without_signed_in_user_is_not_identity_proof`, `test_malformed_participant_resource_is_not_exposed`, plus pagination/token/shape rejection cases.
- Live Google Meet API access and real roster-to-speaker mapping remain PENDING. The roster is API-derived metadata, not proof of who spoke.
