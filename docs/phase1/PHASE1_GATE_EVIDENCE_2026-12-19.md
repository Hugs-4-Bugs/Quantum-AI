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


## Credential-vault backend revalidation — code fix under review (2026-12-19)

Source hardening on branch `phase1/guard-every-keyring-credential-access` revalidates the active `keyring` backend immediately before each credential access:
- SIWC saved-token reads, connection status and logout/delete.
- Google OAuth credential load, save and logout.
- Vexa API-key read.
- Vexa browser identity receipt HMAC-key read.
- Vexa Google-profile attestation signing-key read/write.

The guard allows only the supported OS credential-vault backend modules already defined by `_assert_secure_keyring()`; an unsupported backend fails closed before the operation. This prevents an application path that was initially written through a supported backend from later silently reading/deleting through an insecure backend selected at runtime.

Regression tests added:
- `test_status_refuses_unapproved_backend_before_reading_credentials`
- `test_logout_refuses_unapproved_backend_before_delete_or_pointer_removal`
- `test_load_credentials_refuses_unapproved_backend_before_reading`
- `test_credential_read_write_and_delete_each_revalidate_the_vault`
- `test_unapproved_backend_blocks_google_secret_read_write_and_delete`
- `test_local_vexa_key_read_refuses_unapproved_backend_before_access`
- `test_unapproved_backend_blocks_signing_key_read`
- `test_signing_key_refuses_unapproved_backend_before_read_or_write`

This is application-level backend selection hardening, not a substitute for macOS Keychain ACL, code-signing or founder-Mac restart/reauthorization acceptance. Exact-head CI and review are pending; this section must not be read as merged evidence until the PR merges.



## Vexa Compose host/container trust boundary audit — 2026-12-19

Reviewed the pinned upstream release source at Vexa `v0.12.28`, exact verified commit `f1a62fbbdfd2c98cb162582d82c31fe8102acc89`. PR #127 adds that immutable commit assertion to both preparation and CI paths.

Findings requiring closure before Phase 1 production acceptance:
1. **Critical Docker daemon authority:** upstream runtime mounts the read/write Docker socket and defaults supplementary group to GID 0. The runtime can create spawned bot containers; compromise of this service/runtime code is effectively host Docker-administrator authority.
2. **Network exposure:** all inspected host-published ports bind to loopback, but all services share a normal non-internal `vexa` bridge. Loopback binding does not constrain container egress or lateral service access.
3. **Session persistence:** authenticated browser profile material includes cookies/local/session storage. Upstream docs state the Compose S3-compatible storage persists these as plain files in `storage-data`; prefix-scoped credentials are not encryption-at-rest or protection from runtime/storage administrators.
4. **Credential forwarding:** optional host Claude credentials are mounted read-only into runtime and selected credentials can be forwarded into worker containers. Read-only is not unreadable; disable unless required and audit recipient scope/lifetime.
5. **Weak service defaults:** upstream example values include default DB, MinIO root and admin credentials; runtime internal secret also has a development fallback; optional dashboard has a development session/JWT secret. Current preflight validates BOT_S3 and MINIO storage secrets but does not yet validate every service's effective rendered secret. Do not deploy with defaults.
6. **Supply chain:** exact Vexa source commit is pinned, but upstream Docker base image tags remain mutable and the CI dependency install uses `--no-frozen-lockfile`. Source pinning alone is not reproducible image provenance.

Current evidence boundary: GitHub CI's Docker socket mount/network fixture is a disposable CI host proof only. It does not prove founder-Mac daemon policy, volume ACL/encryption, DNS/egress, credential presence, or running deployment behavior. No local Docker resources or credentials were changed.

These findings are open Phase 1 exit gates and must be carried into the eventual production architecture review. They do not imply that Vexa can currently join authenticated Google Meet: ADR-0026 remains controlling and live joining is blocked.


### Additional code controls in PR #127 — under review

- Runtime credential access revalidates the approved OS credential-vault backend before every SIWC, Google OAuth, Vexa API-key and Vexa identity-signing-key operation.
- Authenticated Vexa Compose preflight now requires strong, non-default, pairwise-distinct secrets for DB, meeting admin, runtime internal API, MinIO root and scoped bot userdata, and verifies effective rendered environment values for PostgreSQL, meeting-api and runtime.
- Vexa source acceptance checks both release tag v0.12.28 and the exact verified commit f1a62fbbdfd2c98cb162582d82c31fe8102acc89 during preparation, preflight and CI.
- New negative tests cover weak/default/missing/reused secrets, environment shadowing, unapproved credential backends and mutable release-tag identity.

All these controls are under review in PR #127, not merged evidence. They do not mitigate raw Docker-socket authority, plaintext-at-object-layer profile persistence, mutable upstream base-image/dependency inputs, or the same-UID dashboard HTTP bypass.


PR #128 further includes `VEXA_DISPATCH_SIGNING_KEY` and `NEXTAUTH_SECRET` in the required strong/distinct secret set, and verifies the corresponding effective values in agent-api, terminal, admin-api and gateway in addition to postgres, meeting-api and runtime. The final required-service/config assertions are under review, not yet merged.
