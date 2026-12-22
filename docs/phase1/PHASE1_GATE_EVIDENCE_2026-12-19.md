# 2026-12-22 authoritative reconciliation — Phase 1 gate evidence

This supersedes the older pre-PR #131 status snapshots and the first addendum below that labels PR #131 unmerged. PR #131 is merged to main (f334fedca97c6f4b7b031d2added91a07ff7a206) and implements the protected dashboard XPC proof boundary, separated approval/Keychain XPC trust domains, native founder-approval receipts and founder report review/correction. PR #134 extends this with broker crash/restart and ad-hoc signed upgrade/rollback contracts, dashboard accessibility source checks, rendered Compose/worker host-boundary checks and localized visible Meet admission selectors.

The current exact-head PR #134 workflow status must be read from GitHub Actions for its current head; older run numbers and intermediate heads below are historical. Phase 1 remains BLOCKED until production Developer ID signing, authorized App Group/SIP, real Keychain ACL/process-chain, production-signed release recovery, live Docker/host boundary, real accessibility and founder-Mac adversarial acceptance pass. CAPTURE_ONLY remains the permitted mode. Native founder approval receipts are implemented, but no consequential side-effect executor is enabled. No live Mac or meeting acceptance is inferred from CI.

---

# 2026-12-22 work-branch implementation addendum — PR #131 (NOT MERGED)

**Work branch:** `audit/requirements-and-single-application-contract`  
**Last Foundation-tested code head observed:** `66cab70bd7bc295470f907dd240e16fb1d137c77`  
**Current PR head at time of update:** `66cab70bd7bc295470f907dd240e16fb1d137c77`.  
**Disposition:** Phase 1 remains IN PROGRESS / BLOCKED by issue #119.

## New code-level evidence

- Production-sensitive dashboard routes are protected by one-use Ed25519 request proofs bound to HTTP method, raw path/query, exact body digest, timestamp and nonce. The existing WKWebView main-frame bridge obtains those proofs from the native broker; direct unauthenticated loopback GET/POST requests are denied before protected handlers execute.
- The single-app builder now creates two separately identified XPC services inside the same `Quantum-AI.app`: the approval/request broker trusts the native host only; the Keychain broker trusts the signed helper only. The Keychain helper validates the signed backend → host process chain before reaching its own broker. The approval broker no longer exports Keychain operations and no longer trusts the helper.
- The native host confirmation path displays the exact meeting ID, commitment type and action summary before asking the host-only broker to sign a short-lived receipt. The Python verifier checks the session public key, OS UID principal, meeting/type/action digest, expiry, nonce and Ed25519 signature. Durable receipt consumption uses an atomic audit-ledger append-once event so a replay remains rejected after verifier reconstruction.
- The supervisor only returns a policy decision. It does not execute an external side effect. The active capture runner remains CAPTURE_ONLY; therefore a valid receipt cannot authorize a consequential commitment in the actual capture mode. No participant-facing inference/speech or outbound commitment adapter is enabled.
- Founder report review is available in the existing Reports tab through private structured JSON sources, exact evidence-reference correction with founder note, immutable 0600 corrected artifacts, and reviewed-only local DOCX/PDF export. Corrections and exports use privacy-minimized hash-chained audit events.

## Exact validation observed

- Foundation #1222 on exact head `66cab70bd7bc295470f907dd240e16fb1d137c77`: **594 deterministic tests passed**.
- Requirement traceability on the same head: **70 normative FR IDs, 73 crosswalk rows and 233 cited test names resolved**. GitGuardian passed.
- macOS single-app bundle #134, caller isolation #181, WKWebView/XPC bridge #235 and optional legacy importer contract #119 all passed on this head.
- Bundle #134 built one validation-only `Quantum-AI.app`, verified disjoint XPC service requirements and minimized App Group entitlement scope, opened the app through LaunchServices, completed the WKWebView bridge smoke test, then launched the bundled backend and signed Keychain helper for one allowlisted read-only helper-to-Keychain XPC probe. The credential was not printed or modified.
- Caller-isolation #181 accepted the pinned trusted client, verified a live XPC request proof and real CryptoKit-signed founder approval receipt with the production Python verifiers, accepted the approval once and rejected replay, rejected a different same-UID executable, and remained healthy afterward. CI signatures are ad-hoc, not the founder's production signing identity.
- WKWebView bridge #235 passed main-frame authorization, subframe denial, unsupported-operation denial and external-navigation denial. It uses a synthetic bundled page; full production dashboard usability/accessibility on the founder's Mac remains separate.
- Vexa authenticated Compose #650 passed: join/remote-browser tests, module builds, patched worker/runtime image builds and inspection, DockerBackend create/attach/start tests, actual spawned workload connectivity to the disposable local STT health endpoint over the extra Docker network, and upstream Compose authenticated-storage contract validation. No Whisper model or live Meet session was run.
- Optional legacy importer contract #119 passed. The separate Vexa Desktop/ScreenCaptureKit build workflow was retired; this read-only legacy importer test does not build or require a recorder and earns no Phase 3/live-meeting acceptance credit. Existing Vexa-related user data/assets remain preserved.

## Remaining Phase 1 acceptance

A green Foundation run does not close the gate. Still required: green exact-head XPC peer-isolation, WKWebView bridge, two-service app bundle and local-capture workflows; a successful embedded dual-XPC service launch; production Apple signing and authorized App Group entitlement; macOS 15+ outside-group SIP-denial acceptance; real Keychain ACL/process-chain behavior; Docker socket/port/mount/credential review; broker/service crash/restart/upgrade/rollback recovery; and founder-Mac data-preservation/accessibility/adversarial acceptance. Issue #119 remains OPEN and blocks Phase 1 exit.

---

# Phase 1 — Gate evidence and trust-boundary matrix

**Snapshot:** 2026-12-19  
**Current main baseline:** `a0b0d55b864ab32581c7a7780085e4ed533be4fe`  
**Disposition:** Phase 1 IN PROGRESS. This document distinguishes code/unit-test evidence from live acceptance.

## Current-main verification addendum — 2026-12-19

**Exact main head:** `a0b0d55b864ab32581c7a7780085e4ed533be4fe` (PR #124 merge).

- PR #122 XPC peer-code-identity prototype is merged; its documented macOS CI proof is limited to a trusted ad-hoc-signed client accepted and a different same-UID executable rejected by the XPC listener.
- PR #123 adds the macOS 15+ App Group/SIP feasibility candidate. It is not an architecture selection and has not been tested on the founder's Mac.
- PR #124 WKWebView/XPC bridge prototype is merged. It proves only a synthetic bundled main-frame page calling an allowlisted `health` operation; subframes, unsupported operations and external navigation are rejected.
- Latest exact-main workflows on `a0b0d55b864ab32581c7a7780085e4ed533be4fe`: Foundation run `50472220947` PASS; Vexa authenticated Compose run `50472220839` PASS; macOS WKWebView/XPC bridge run `50472220770` PASS.
- The production Python dashboard still binds `127.0.0.1` and accepts protected GET/POST routes after Host/Origin checks. No caller authentication is performed on those routes; a hostile same-UID process can forge those headers. Neither native prototype mediates these routes. Direct same-UID HTTP is therefore still a demonstrated open bypass.
- ADR-0029 founder decision is YES; issue #119 remains OPEN and blocks Phase 1. No production architecture candidate has been selected.
- Issue #110 is CLOSED after alert-level triage. Alert #3 was narrowly classified false positive; #1/#2 remain historically dismissed as mitigated and PR #117 structurally fixed their regex ambiguity. CodeQL is disabled by founder direction, so the empty open-alert snapshot is not a fresh scan or current coverage guarantee.
- The documented one-process Hostinger password diagnostic override remains in `mailbox_from_environment()`; ordinary `.env`/container use is prohibited. The long-lived path stores the Hostinger password in its own Keychain entry and mailbox settings separately. Google OAuth and SIWC credential records are stored via the secure OS keyring backend. Provider-side revocation and founder-Mac Keychain ACL acceptance remain unverified.

## 1. Gate matrix

| Boundary / asset | Source implementation | Regression evidence | Current result | Remaining acceptance |
|---|---|---|---|---|
| Runtime authority and meeting identity | `policy.py`, `meeting_runtime.py`, `meeting_supervisor.py`, `capture_runner.py` | `test_runtime_mode_cannot_be_overridden_independently_of_delegation`; `test_runtime_delegation_and_meeting_identity_are_read_only`; `test_runtime_rejects_a_different_delegation_mode_before_join`; expired/revoked verifier tests | Exact-event frozen Delegation is the single source for runtime mode and meeting ID; mismatch rejected before join. PR #115 merged. | Production authenticated delegation verifier still unwired. |
| Consequential founder commitments | `policy.py`, `meeting_runtime.py`, ADR-0028 | `test_restricted_commitment_requires_authenticated_meeting_scoped_approval`; `test_commitment_approval_cannot_cross_meetings_or_actions`; `test_approval_verifier_exception_fails_closed`; `test_approval_verifier_can_enforce_single_use_receipts`; runtime CAPTURE_ONLY/NOTES_ONLY tests | Fail-closed policy; caller boolean/default allow removed. No production verifier or approval UI/receipt service; consequential commitments remain blocked. | Authenticated founder identity/session, exact meeting/action binding, freshness, single-use/revocation and audit provenance must be implemented and tested before enabling. |
| Local dashboard | `dashboard.py`, ADR-0029 | `test_dashboard_exposes_integration_setup_without_secret_echo`; `test_integration_status_contains_only_non_secret_metadata`; `test_google_connection_status_reads_keyring_but_never_returns_tokens`; report-path and redaction tests in `test_dashboard.py` | IPv4 loopback, Host/Origin checks, JSON/body bounds and non-secret status responses. No independent per-request local-process identity. | Founder selected YES: malicious same-user processes are in scope. OS-backed caller isolation is a required Phase 1 implementation gate; dashboard is not yet an authorization boundary. |
| OpenAI/SIWC credential storage | `siwc.py` | `test_secure_config_dir_rejects_symlinked_home_directory`; writable-parent and symlink tests; pointer rollback/preservation/unknown-state tests; callback state/issuer/duplicate tests | OS-vault-only tokens; secure config path, no-follow bounded metadata, atomic pointer update and rollback protections. | Run on actual macOS Keychain: ACL prompts, restart, reauthorization, deletion, backend behavior and failure recovery. |
| Google OAuth identity and refresh | `google_oauth.py` | `test_accepts_only_expected_verified_google_identity`; wrong-account/unverified/missing-subject tests; PR #116 refresh-rotation, omitted-refresh, invalid-expiry, empty-token and identity-mismatch tests | PKCE installed-app flow; expected verified email and stable subject; read-only scopes; rotated refresh tokens are now persisted only after identity re-verification. Foundation #946 PASS (504 tests). | Live approved Google account/Keychain acceptance and an explicit remote revocation procedure. Local delete does not revoke the Google grant. |
| Google Calendar / Meet artifacts | `google_calendar.py`, `google_meet_conference.py`, `google_meet_transcript_artifacts.py` | sync-token/cancellation/pagination tests; `test_discovers_exact_record_for_delegated_occurrence`; wrong-space/participant, expired auth, duplicate entry, 30-day age and malformed timestamp tests | Code path is read-only and binds artifacts to delegated occurrence/provenance. Meet REST artifact import is post-meeting, not live media. | Live account/API acceptance and retention/deletion verification. |
| Hostinger mailbox | `mail_intelligence.py`, `mailbox_monitor.py` | `test_rejects_non_hostinger_mail_endpoint`; `test_imap_selects_read_only_and_uses_body_peek_only`; oversized-message, UIDVALIDITY/cursor and Keychain separation tests | Host pinned to official IMAPS endpoint/port; read-only selection and BODY.PEEK; password stored separately from mailbox metadata. PR #117 removes ambiguous folder parser regex. | Live IMAPS/Keychain acceptance. Local password removal is not server-side password rotation/revocation; account owner must do that at Hostinger. |
| Vexa/browser identity | `vexa_identity.py`, Vexa profile preflight | `test_valid_same_browser_receipt_matches_keychain_oauth_subject`; wrong-email/subject, tamper, generation and missing signing-key tests | Receipts HMAC-verified and correlated to OAuth identity. Does not prove a live restored browser profile or successful Meet admission. | Authenticated browser join remains BLOCKED under ADR-0026; no evasion or guest fallback. |
| Consent, capture and meeting state | `admission.py`, `meeting_runtime.py`, `meeting_supervisor.py`, `vexa_transcript.py` | consent required/withdrawal tests; speech and participant-triggered inference always blocked; unconfirmed leave purges and blocks report; transcript consent/idempotency tests | CAPTURE_ONLY and consent gates fail closed in unit tests. | Real consented internal meeting and remote leave acceptance are not run by CI. |
| Audio and speaker attribution | `audio_duplex.py`, `speaker_attribution.py`, `turn_manager.py` | barge-in cancellation, invalid frame, unknown speaker and display-name-not-identity tests | Deterministic unit tests only; no claim of real-time device/media behavior. | Founder Mac microphone/output route, interruption latency and device failure testing. |
| Reports and founder corrections | `report.py`, `report_export.py`, `evidence_report.py` | private-directory, no-overwrite, payload validation, evidence-classification and founder-correction history tests | Owner-private DOCX/PDF/JSON validation and evidence provenance are implemented/tested. | Retention schedule, deletion, backup expiry and actual filesystem acceptance. |
| Audit ledger | `audit_ledger.py`, `audit.py` | hash-chain verification, tamper detection, malformed/corrupt chain, bounded minimal rows and private permissions | Local tamper-evident hash chain; not remote immutable storage, a digital signature or backup. | Backup/restore and deletion/retention operational acceptance. |
| Logs, telemetry and developer tooling | security policy and integrations across modules | Sanitized adapter-error/redaction tests in dashboard and mailbox suites | Some error surfaces are redacted and audit payloads are minimized. | Full egress/telemetry/developer-tool inventory and verification remains OPEN; do not infer zero egress from unit tests. |

## Founder decision — ADR-0029

- Decision recorded 2026-12-19: **YES — include malicious processes running under the same macOS user account in the threat model.**
- The former proposal to trust every process under the founder's UID is rejected.
- No OS-backed caller-isolation implementation is claimed by this decision. The current loopback dashboard still uses Host/Origin validation only as browser/network controls.
- A signed native XPC/IPC boundary is an investigation candidate, not an approved implementation. Direct same-UID callers must be denied by the final design and tested on macOS.
- The local-first Docker target must preserve macOS Keychain and host-device boundaries. Docker packaging alone does not close ADR-0029.
- Phone-browser access remains a future authenticated dashboard requirement; no raw port, public bind or tunnel is authorized before caller isolation and remote-origin authentication are accepted.

## ADR-0029 prototype evidence

PR #122 adds an isolated macOS XPC peer-identity prototype. On exact PR head `cd331268a83109998d916f28548d95b23badcfc1`, macOS workflow run #13 PASS and Foundation workflow #967 PASS. The signed trusted test executable was accepted, a distinct same-user executable with a different code-directory hash was rejected (generic NSCocoaErrorDomain 4097 transport wrapper), and a subsequent trusted call succeeded. This validates only a narrow XPC peer identity primitive. It does not mediate current dashboard HTTP routes, prove browser/native UI bridging or complete same-user authorization. Issue #119 remains OPEN and Phase 1 remains IN PROGRESS.

## WebKit-to-XPC bridge prototype evidence

PR #124 provides synthetic native UI bridge evidence on exact head `30793decaa86e83eb75c2eade7d3a9f815da38f2`: macOS workflow #4 PASS and Foundation #978 PASS. Bundled main-frame JavaScript successfully called the code-pinned XPC broker and received a reply. Subframe messages, unsupported operations and external navigation were rejected. This proof does not mediate or disable current Python dashboard HTTP routes, does not use production signing/App Group SIP and does not implement the protected mailbox/Calendar/report/meeting operations. Issue #119 remains OPEN and Phase 1 remains IN PROGRESS.

## 2. Code-scanning disposition

- Alert #3 (`py/weak-sensitive-data-hashing`) was inspected at source-to-sink level and dismissed as a false positive. The tainted value was a Keychain record containing mailbox address and IMAP username; the IMAP password is in a different Keychain item. SHA-256 at the sink derives a deterministic event key, not a password verifier.
- Alerts #1 and #2 (`py/redos`) were previously dismissed by the repository owner as mitigated. PR #117 subsequently changed the quoted-string regex so escaped-byte and ordinary-byte alternatives are disjoint, with adversarial regression coverage.
- Issue #110 is closed. Current Code Scanning API snapshot: zero OPEN alerts.
- CodeQL Default Setup is `not-configured`; `.github/workflows/codeql.yml` is absent after founder-directed commit `8ca024ba6b5097627ee5895069b8c4edbec832f0`. No ongoing CodeQL analyses are configured. The zero-open-alert snapshot is not evidence of a fresh scan.

## 3. Validation record

| Change | Exact PR head / merge | Foundation evidence |
|---|---|---|
| Runtime/delegation authority binding | PR #115 head `baf7e5cfc927fee3fba5485ea836519bec6bb8b2`; merged `f26caad7e84b204ae1f37e098adf179c55d8f9d1` | #943 PASS — 499 tests |
| Google OAuth refresh lifecycle | PR #116 head `7b50e99d26dc621d2e5b6b49f37caf76fc047c74`; merged `7e759202f77cf27d9b80772e5eeeaf1d8b9d5773` | #946 PASS — 504 tests; traceability 69 normative IDs / 70 source identifiers / 72 rows / 222 cited tests |
| IMAP LIST regex hardening | PR #117 head `f07e749d61f13cfe85a2908e673e87a4b05dba28`; merged `7e87546fb391ef6da4b0004345cc45970e9bf324` | #948 PASS — 506 tests; post-merge #949 PASS — 506 tests; traceability 69 / 70 / 72 / 222 |

## 4. Phase 1 exit decision

**Still OPEN; do not mark 100% complete.**

1. **ADR-0029 decision is made: YES.** Same-user malicious processes are in scope. OS-backed caller isolation remains unimplemented and blocks Phase 1 exit.
2. Production authenticated delegation verification and founder approval UI/receipt are not implemented; consequential commitments remain fail-closed.
3. Full data-flow, egress, telemetry and developer-tool review is not yet accepted.
4. Actual macOS Keychain ACL/restart/reauthorization/deletion acceptance is outstanding.
5. Google grant revocation, Hostinger server-side password rotation/revocation and retention/deletion operations have not been performed or accepted.
6. No live provider, Vexa/Meet join, consented meeting, audio, remote-leave or founder pilot acceptance is claimed.

Phase 2 code work may continue only where it does not bypass the open Phase 1 security gates; live remote exposure and release remain blocked.
