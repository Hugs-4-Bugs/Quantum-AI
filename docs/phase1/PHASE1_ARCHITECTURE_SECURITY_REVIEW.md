# Phase 1 — Architecture and security review

**Baseline:** main merge commit `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f` (PR #111).  
**Status:** IN PROGRESS — one targeted authorization hardening change implemented; broader architecture/security acceptance remains open.

## 1. Scope and rules

Phase 1 follows the founder-approved sequence and covers architecture/ADR reconciliation, identity and authority boundaries, consent, data compartments, credential lifecycle, injection resistance, auditability, security findings and explicit external platform constraints. No Phase 2+ work is being pulled forward or marked complete by this review.

The existing single-founder modular-monolith boundary remains appropriate; a microservice split or multi-tenant SaaS tenancy model is not justified by the current operating mode. Do not introduce paid services, alternate inference providers, public tunnels, or browser/platform policy bypasses.

## 2. Confirmed finding and code remediation

The policy is formalized in [ADR-0028](../adr/ADR-0028-evidence-backed-founder-commitment-approval.md).

### P1 — Caller-asserted founder approval and open-ended action allowlist

**Before:** `may_make_commitment()` treated every action string outside a hard-coded restricted set as allowed. It also accepted `explicit_founder_approval=True`, a boolean supplied by the caller rather than proof of founder identity, action, meeting or approval time. `MeetingRuntime.request_commitment()` forwarded that boolean.

**Change on this branch:**
- Added typed `FounderApprovalEvidence` bound to an approval ID, exact meeting ID, exact commitment type and timezone-aware approval timestamp.
- Restricted approvals expire after five minutes; future timestamps beyond a small clock-skew allowance, naive timestamps, wrong meeting/action, missing verifier, verifier exception or verification failure all block.
- A restricted commitment is allowed only when an injected trusted verifier explicitly returns `True`.
- Unknown/unregistered action types and non-binding conversation labels now block. The commitment gate authorizes only registered consequential commitments after verified approval; future conversation requires a separate Phase 4 policy.
- Runtime-level commitment requests require FULL_DELEGATION or LATE_ARRIVAL_COVER mode, active consent and active AI control. CAPTURE_ONLY/NOTES_ONLY, pre-consent, stopped and founder-handover states block before approval verification. The runtime mode is still supplied to the constructor; the production attendance path must bind that mode to a validated, exact-event founder delegation before any real approval verifier is wired. No production verifier is currently configured, so restricted commitments remain blocked. Tests construct a CAPTURE_ONLY and a NOTES_ONLY runtime with a verifier that returns true and assert both still block.
- The runtime emits a privacy-minimized authorization/denial event.

**Current limitation, intentionally fail-closed:** no production founder-authentication/approval verifier is wired into the application yet. Therefore restricted commitments remain blocked in production by default. Unit tests inject a test verifier only to exercise the policy contract; that is not live founder authorization, UI approval or end-to-end evidence.

**Tests added/updated:** `tests/test_policy.py` covers missing proof, verifier rejection/acceptance/exception, wrong meeting/action, stale/naive timestamps, unknown actions, replay rejection through a single-use verifier contract, and refusal to authorize conversation labels. `tests/test_meeting_runtime.py` covers boolean rejection, inactive/withdrawn/stopped runtime blocking, meeting-scoped verifier integration and CAPTURE_ONLY/NOTES_ONLY blocking even when a test verifier returns true. `tests/test_siwc.py` also proves rollback is attempted when the Keychain pointer file cannot be persisted.

## 3. Architecture and security observations

### P1 — Reconcile ADR-0025 / ADR-0026: browser join vs supported post-meeting artifacts

ADR-0026 is now recorded as ACCEPTED for the architecture direction the founder approved: stop retrying the Google-rejected automated Chromium sign-in path, preserve the transparent/no-evasion patch, and prioritize the supported Meet REST post-meeting transcript-artifact adapter. ADR-0025's no-evasion, no-guest-fallback, one-event delegation, disclosure, consent and fail-closed constraints remain binding; its browser-profile provisioning path is superseded where it assumes that the current automation route can be made reliable. The Meet REST API artifact path is post-meeting only and does not satisfy live join, live intervention, live audio, host handover or participant-facing conversation requirements. Live Vexa remains BLOCKED until an ordinary, supported, non-evasive sign-in/admission path is proven on the founder's exact Mac. This is an explicit capability boundary, not a replacement claim.


### P1/P2 — Local dashboard trust boundary

The proposed threat-boundary decision is recorded in [ADR-0029](../adr/ADR-0029-local-dashboard-trust-boundary.md). It remains PROPOSED pending founder/security-owner selection; this PR does not accept the same-user malware risk.

The dashboard binds to IPv4 loopback (`127.0.0.1`), validates Host on GET/POST, validates exact Origin on POST, requires JSON, limits request bodies to 16 KiB, and uses no-store/nosniff/frame/referrer/CSP headers. Report downloads add same-origin/fetch-metadata, basename, symlink, owner and private-file checks.

**Residual boundary:** it has no independent per-request local-user authentication or session capability. A same-user local process can construct the accepted Host/Origin headers and call loopback APIs, including data-bearing message/snapshot endpoints and local integration/delegation operations. Browser-origin checks protect against ordinary cross-site browser requests, not malicious processes already running as the local user. The threat model must state whether all same-user local processes are trusted; otherwise add an ephemeral authenticated local session/capability before treating the dashboard as an authorization boundary. No such change is claimed in this patch.

### P1 — CodeQL issue #110

PR #111's exact-head CodeQL run #10 passed all configured JavaScript/TypeScript, Python and Actions analyses; post-merge CodeQL #11 also passed on the merge commit. Earlier PR #109 SARIF upload/configuration failure was documented as the default-setup/advanced-configuration conflict and subsequently corrected.

Issue #110 remains open because the available GitHub connection did not expose the active CodeQL alert inventory/alert-level annotations. A green analysis workflow is not proof of zero open high/critical alerts. Do not close #110 until rule IDs, affected files/ranges, dataflows and current alert states are inspected.

### P1/P2 — SIWC local credential-reference filesystem hardening

The SIWC flow keeps access/refresh/ID tokens and OAuth records in the OS credential vault. The on-disk host-id and chatgpt-client-id are metadata references only, not tokens. Phase 1 hardening now rejects symlinked or non-owner .config / .config/quantum-ai paths, verifies current-user ownership and private app-directory mode, and reads metadata only from owner-only regular files with bounded size, lstat/inode checks and O_NOFOLLOW. Client-ID reference writes now use random same-directory temporary names, O_EXCL|O_NOFOLLOW, mode 0600, fsync and atomic replace. The app-directory permission is applied through an opened O_DIRECTORY|O_NOFOLLOW file descriptor and fchmod. Before reauthorization overwrites an existing Keychain item, the code snapshots its previous value. If metadata-pointer persistence fails, a new item is deleted only when there was no previous item; an existing item is restored on a best-effort basis. The login path now reads the client-ID reference through the no-follow owner/mode/size-checked helper rather than Path.exists/read_text, and validates metadata before opening the local OAuth callback listener. Regression coverage in tests/test_siwc.py includes symlinked config and host-ID paths, shared permissions, hostile temporary-name symlink, the actual credential-save path, deletion of a new vault item on pointer failure, restoration of a pre-existing item on reauthorization failure, and fail-closed handling when the previous vault item cannot be read.

This hardens local metadata path handling; it does not defend against a malicious process already running as the same macOS user, revoke keychain grants or prove real Keychain ACL behavior on the founder's Mac.

### P2 — Identity and secret trust

- Google OAuth uses the approved account identity and read-only Calendar/Meet scopes; dashboard refresh reads credentials from the OS vault and returns non-secret status metadata.
- Vexa browser identity receipts are HMAC-verified with a key in the OS keychain and revalidated against the current Google OAuth subject/email. This does not prove the browser profile is live, accepted by Google or usable for a real Meet join.
- Hostinger remains read-only IMAPS; no outbound mail/calendar mutation or public report sharing is enabled.
- Static tests and CodeQL do not prove live keychain permissions, account revocation, profile restore/write-back, real provider behavior or network egress.

## 4. Phase 1 exit checklist

- [x] Reconcile ADR-0025/ADR-0026 status and product capability boundary: browser profile automation remains blocked after Google's rejection; supported Meet artifact import is post-meeting only and does not prove live joining.
- [ ] Reconcile remaining architecture/ADR contradictions with explicit decisions and source links.
- [ ] Complete trust-boundary/data-flow and threat-model review for browser, local dashboard, mail, Calendar, Vexa/STT, reports, audit store and developer/telemetry paths.
- [ ] Founder/security-owner decision on proposed ADR-0029: whether same-user local processes are in scope. Current Host/Origin controls are browser CSRF/network-origin defenses, not local-process authentication. If in scope, require OS-backed caller isolation; do not add a file token or claim loopback Origin checks are enough.
- [ ] Bind MeetingRuntime mode to a validated, current, exact-event founder delegation; do not treat caller-supplied MeetingMode as proof of authority.
- [ ] Implement a genuine authenticated founder approval verifier and explicit founder approval flow before enabling restricted commitment types. Until then, those actions remain blocked.
- [ ] Inspect current CodeQL alert inventory, resolve or narrowly disposition every finding, and close #110 only with rule/file/dataflow evidence.
- [x] Harden SIWC local metadata paths: home and `.config` must be current-user-owned and not group/world-writable; child directories are created/opened by validated dir_fd with O_NOFOLLOW; app dir is 0700; metadata files have owner/mode/size checks, O_NOFOLLOW bounded reads, exclusive random temp writes and atomic replace. Regression tests cover writable parent rejection and symlinked home/config/app entries.
- [ ] Complete remaining secret lifecycle review: Keychain backend validation on Mac, OAuth refresh/revocation/error handling, redacted logs, credential deletion behavior and real Keychain ACL acceptance.
- [ ] Reconcile PRD/ADR requirements and add positive/negative tests where architecture/security claims lack exact references.
- [x] Exact-head validation records: code head `65d38ebbb7c83dcd0a74efb4ff918697315998d8` passed Foundation #920 / CodeQL #39; docs-inclusive head `74c5560ffa0d7b5337d717f66389b14e15b0ee04` passed Foundation #921 / CodeQL #40; `806dd7e61c6292cea212b104134efcd8db05036e` passed Foundation #922 / CodeQL #41; `0a6ee8c32445f3912e273d62b6d89e2585e4c805` passed Foundation #929 (492 deterministic tests; traceability validator 69 normative FR IDs, 72 rows, 217 cited test functions) / CodeQL #48 (Python, JavaScript/TypeScript and Actions). No Vexa workflow was triggered by this code/doc path set; live browser/Meet and Mac/provider acceptance remain separate.

## 5. Current disposition

**Phase 0:** COMPLETE — PR #111 merged as `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f`; pre-merge Foundation #891 and CodeQL #10 passed; post-merge Foundation #892 and CodeQL #11 passed.

**Phase 1:** IN PROGRESS — PR #112 exact current head `0a6ee8c32445f3912e273d62b6d89e2585e4c805` passed Foundation #929 (492 deterministic tests; traceability validator: 69 normative FR IDs, 72 crosswalk rows, 217 cited test functions) and CodeQL #48 (Python, JavaScript/TypeScript and Actions). The two intermediate Foundation failures (#925/#926) were caused by incorrect symlink-error classification only; `O_NOFOLLOW` blocked the paths, no tests were weakened, and #929 passed after portable no-follow-stat classification was added. The Keychain reauthorization rollback issue is corrected: prior value is restored if pointer persistence fails, only newly created records are deleted, and an unreadable prior record blocks overwrite. Remaining blockers: proposed ADR-0029 founder decision, production delegation-bound mode source, authenticated founder approval verifier/UI, alert-level CodeQL triage #110, full trust/data-flow review and Mac Keychain acceptance. Codex's automated review service hit its usage limit on the final review request; a clean current-head automated review was not obtained.

**Product/release:** NOT READY. CAPTURE_ONLY, consent, manual host admission, ₹0 incremental spend, no external mail/calendar mutations, no model substitution and no bypass constraints remain unchanged.


## 2026-12-19 — Parent-directory hardening CI autopsy

- Foundation #925 and #926 ran 491 tests and failed exactly two existing symlink-diagnostic assertions. The implementation refused both symlinks through `O_NOFOLLOW`; the defect was assuming the failure would report `ELOOP`. The runner reported a different errno for a directory symlink.
- Corrected the implementation to inspect the failed directory entry with `os.stat(..., follow_symlinks=False)` and report a symlink rejection only when the entry is a symlink. No tests were weakened.
- Added a symlinked-home regression test. Final exact head `0a6ee8c32445f3912e273d62b6d89e2585e4c805` passed Foundation #929 (492 tests; 217 cited tests) and CodeQL #48 across all configured languages.


## Final verification — 2026-12-19

- Exact PR #112 head: `0a6ee8c32445f3912e273d62b6d89e2585e4c805`.
- Foundation #929: PASS — 492 tests; traceability validator PASS (69 normative FR IDs, 72 crosswalk rows, 217 cited test names).
- CodeQL Advanced #48: PASS — Python, JavaScript/TypeScript and Actions.
- Intermediate Foundation #925/#926 failures were not suppressed: two strict symlink diagnostic assertions failed because the error mapping assumed one errno. Portable no-follow stat classification fixed the messages; #929 passed all 492 tests.
- Automated Codex review for the newest final code/doc head was unavailable due to the configured review usage limit. This is recorded as unavailable, not as a passed review.
- Merge is blocked by open CodeQL issue #110: the historical high-severity alert has not been triaged at rule/file/dataflow level. The repository operating contract explicitly prohibits merging around this finding.



## Superseding review update — 2026-12-19

The validation entries above are historical evidence for the exact commits named in each entry; they must not be read as validation of later branch heads.

- Current code remediation commit: `2929e39dddb4cbd1924a1d3f30369008c6cc7cf5`.
- Fixed the post-`os.replace` directory-`fsync` failure path in `_save_credentials`: before rolling back a newly written Keychain value, the code now re-reads the local pointer. If the pointer names the new client ID, or its state cannot be inspected, the new vault entry is retained rather than creating a dangling pointer. If the pointer is confirmed not to name the new ID, the previous rollback behavior remains.
- Added regression tests for a committed pointer after directory-fsync failure and for an unreadable/unknown pointer state. Existing pre-commit rollback and reauthorization-preservation tests remain.
- Foundation #931 and CodeQL #50 were triggered for code commit `2929e39dddb4cbd1924a1d3f30369008c6cc7cf5`; results were pending when this note was prepared.
- This documentation update itself changes the PR head and requires fresh exact-head CI. No older green run is being represented as evidence for it.
- Issue #110 remains open: no alert-level rule/file/dataflow evidence has been retrieved. A successful CodeQL workflow is not a substitute for alert triage.




## Current-main Phase 1 reconciliation — 2026-12-19

**Current main:** `3fa2e7b318b1c9406d488fbd998b28e1f84855cb` (PR #112 squash merge; includes PR #111 Phase 0 audit).

**Current exact-main CI evidence:**
- Foundation #934: PASS on the exact main commit; 494 deterministic tests passed. Traceability validation passed: 69 normative FR IDs, 70 source identifiers including duplicates, 72 crosswalk rows and 217 cited test names resolved.
- CodeQL Advanced #53: PASS on the exact same main commit for Python, JavaScript/TypeScript and Actions.
- PR #112 exact head Foundation #933 and CodeQL #52 also passed before merge.
- These scans prove workflow completion, not an empty code-scanning alert inventory.

**Phase 0:** COMPLETE — PR #111 merged; exact-head Foundation #891 / CodeQL #10 and post-merge Foundation #892 / CodeQL #11 passed.

**Phase 1:** IN PROGRESS — PR #112 merged its scoped commitment-policy and SIWC Keychain fixes. The following acceptance gates remain open:
1. Issue #110: alert-level rule ID, alert number/state, file/range and source-to-sink evidence have not been retrieved. The GitHub connector exposes workflow results but not the code-scanning alert annotations endpoint in this session. No alert is classified or suppressed.
2. ADR-0029: proposed local dashboard trust boundary remains unaccepted; the same-user local-process threat decision is a founder/security-owner decision.
3. Bind MeetingRuntime mode to a validated, current, exact-event delegation in the production attendance path; a constructor enum alone is not authority.
4. Implement a genuine authenticated founder approval UI/verifier and durable, single-use, meeting/action-bound approval receipt before enabling consequential commitments. Production remains fail-closed.
5. Complete trust-boundary/data-flow review across browser/dashboard, Google OAuth/Calendar, Hostinger IMAPS, Vexa/browser identity, STT/audio, report storage, audit persistence, logs/telemetry and developer tooling.
6. Complete Google/Hostinger Keychain lifecycle and revocation review plus actual macOS Keychain ACL, restart, reauthorization and deletion acceptance on the founder's Mac.
7. Reconcile remaining ADR/PRD contradictions and map each security requirement to exact source, test, ADR, CI and live acceptance evidence.

**Founder-directed merge exception:** PR #112 was merged at the founder's explicit direction while #110 remained open. This is a recorded one-time risk exception, not a security finding disposition and not a change to the standing rule against treating green CI as alert triage. Issue #110 remains OPEN.

**Release status:** NOT READY. No live Google OAuth, Hostinger account, macOS Keychain, authenticated Vexa join, real consented Meet, audio, remote leave, retention/deletion or founder pilot acceptance is claimed by GitHub CI.



## PR #114 — exact-event runtime authority binding — 2026-12-19

- Code change: `MeetingRuntime` now requires the exact immutable `Delegation` object and derives its meeting ID/mode from it; no independent mode parameter exists.
- `MeetingCaptureSupervisor.start` rejects a delegation differing from the runtime-bound object before remote join.
- Consequential commitments require active/unexpired timezone-aware delegation plus an injected trusted verifier returning literal `True`; missing, false, throwing, expired or revoked delegation blocks.
- Regression coverage added for mode override, supervisor/runtime delegation mismatch, missing delegation verifier, expiry and revocation. CAPTURE_ONLY/NOTES_ONLY blocks remain unconditional.
- Exact-head Foundation #939 PASS on `8534f03a4becd8a2bf70316d721d5804181a4443`: 498 deterministic tests; traceability 69 normative FR IDs, 72 crosswalk rows, 221 test references resolved.
- Exact-head CodeQL Advanced #58 PASS on the same SHA for Python, JavaScript/TypeScript and Actions.
- This fixes the runtime-mode/delegation mismatch seam but does not provide a production authenticated delegation verifier or founder approval UI. Consequential commitments remain blocked in production.
- Phase 1 remains IN PROGRESS. Issue #110 remains OPEN; ADR-0029 remains PROPOSED. Mac Keychain and live consented Meet acceptance remain outstanding.



Additional hardening in the current PR #115 branch: the runtime's Delegation and meeting ID are read-only properties backed by the frozen Delegation. This prevents reassignment of the authority object or meeting identity after construction. Regression: `test_runtime_delegation_and_meeting_identity_are_read_only`.