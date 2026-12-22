## Broker restart recovery correction — 2026-12-22

The native host now treats an XPC broker call failure as a fatal session-boundary event: it terminates the current dashboard/backend rather than continuing with the stale Ed25519 public key. The operator must relaunch Quantum-AI, which obtains a fresh broker key and starts a new backend session. The macOS XPC harness now kills the launchd-managed broker, reconnects, verifies a new session key and proves that a pre-crash request proof is rejected by the restarted broker's key.

The launchd harness now also compiles two ad-hoc signed broker versions with the same stable service identifier, upgrades and rolls back the executable, checks the expected version marker, and rejects stale session IDs and old proofs across both transitions. This is CI-level update/rollback contract evidence, not production Developer ID-signed release acceptance. Recovery is fail-closed operator relaunch, not transparent in-process rekeying. The exact-head macOS workflow must pass, and founder-Mac crash/restart acceptance remains required.

---

# 2026-12-22 implementation reconciliation — PR #131 and Docker boundary follow-up

This dated addendum supersedes earlier status statements in this file that say production dashboard route mediation is not implemented. It does **not** supersede the remaining founder-Mac, production-signing or live acceptance gates.

- PR #131 is merged to `main` as `f334fedca97c6f4b7b031d2added91a07ff7a206`.
- The merged code now routes enumerated sensitive dashboard GET/POST operations through one-use Ed25519 request proofs issued by the native XPC broker and delivered by the trusted WKWebView main-frame bridge. Python verifies the exact method, request target/query, body digest, timestamp and nonce. The ordinary HTTP path fails closed without a valid proof. Deterministic tests cover direct same-UID GET/POST denial before protected handlers, proof tampering, expiry, replay, session rotation and route parity.
- The one-app build packages separate approval and Keychain XPC trust domains, a signed helper, backend, dashboard host and App Group migration path. CI ad-hoc signatures and synthetic XPC tests are not production signing, authorized App Group/SIP acceptance or real Keychain ACL evidence.
- PR #134 adds a rendered Compose boundary validator, actual pinned upstream Compose validation, adversarial DockerBackend worker create-payload checks, broker crash/restart and ad-hoc signed upgrade/rollback contracts, dashboard accessibility contracts and localized visible Meet admission selectors. Its Foundation exact-head run passed 604 deterministic tests and traceability validation (70 normative FR IDs, 73 crosswalk rows and 240 cited test names). Its Vexa authenticated Compose workflow is still the outstanding exact-head check at the time of this update.

## Corrected Phase 1 disposition

**Production dashboard route mediation:** IMPLEMENTED IN SOURCE / DETERMINISTICALLY TESTED. Do not repeat the older claim that all protected dashboard routes remain directly accessible without native proof.

**Phase 1 exit:** STILL BLOCKED / NOT MAC-ACCEPTED. The following remain outstanding:
1. Production Developer ID signing identity, provisioning and authorized App Group entitlement.
2. macOS 15+ outside-group App Group SIP denial/prompt behavior on the founder's Mac.
3. Real Keychain ACL and backend → host → signed helper → Keychain XPC process-chain acceptance, including preservation of existing credentials.
4. Broker/XPC crash, restart, revocation, update, rollback and stale-session recovery tests on the production release build.
5. Complete source-to-sink data-flow, egress, telemetry, developer-tool and Docker/host boundary acceptance. PR #134's static Compose gate and mocked worker create-payload contract are additional code evidence, not live daemon proof.
6. Supported dashboard accessibility/usability acceptance on the founder's Mac.
7. Native founder-approval receipt signing, verification and one-use audit consumption are implemented and Foundation-tested. There is deliberately no consequential side-effect executor while CAPTURE_ONLY is the permitted mode; do not implement one without a separately approved product/authority decision.
8. All issue #119 acceptance points evidenced and reviewed.

No live Mac service, Keychain item, App Group directory, Docker container/network/volume, browser profile, credential, or meeting was modified by these PRs. Do not move to live Meet/pilot or mark Phase 1 complete based solely on CI.

---

# Phase 1 — Architecture and security review

**Verified baseline:** `a0b0d55b864ab32581c7a7780085e4ed533be4fe` (PR #124 merge; 2026-12-19).  
**Status:** IN PROGRESS — prototypes and prior code hardening are merged, but production caller isolation is not implemented; Phase 1 remains blocked by #119.

## Current verified disposition — 2026-12-19

This section is authoritative for current status. Dated execution records later in this file are retained as history; when they state that ADR-0029 is undecided or #110 is open, those statements describe earlier snapshots and are superseded here.

- **Main:** `a0b0d55b864ab32581c7a7780085e4ed533be4fe` (PR #124 merge).
- **PR #111:** already merged as `16f43d0d34bd57dc4be72bdebc16a82fae67ac7f`; Phase 0 remains COMPLETE. There are no open PRs at this snapshot.
- **Phase 1:** IN PROGRESS / BLOCKED by issue #119. Phase 2 has not started.
- **ADR-0029:** ACCEPTED threat-model decision. Founder selected YES: malicious processes running under the same macOS user are in scope. This decision is not implementation evidence.
- **#110 / CodeQL:** alert-level triage is complete and #110 is CLOSED. Alert #3 (`py/weak-sensitive-data-hashing`) was narrowly dismissed as a false positive because the tainted Keychain item contains mailbox address and IMAP username, while the password is stored separately; the SHA-256 sink creates a deterministic event key. Alerts #1/#2 (`py/redos`) were previously dismissed as mitigated; PR #117 later removed the ambiguous regex overlap and added adversarial regression tests. CodeQL is currently disabled at the founder's direction (`Default Setup: not-configured`, Advanced workflow removed); zero open alerts is not a current scan result and no current-head CodeQL pass is claimed.
- **Caller-isolation prototypes:** PR #122 proves a narrow XPC peer code-signing primitive; PR #124 proves a synthetic WKWebView main-frame-to-XPC bridge. Both are prototypes. Neither routes production dashboard operations through XPC, removes the Python HTTP surface, proves production signing/App Group/SIP, or provides operation-level authorization. Existing routes still accept direct same-UID loopback requests with forged Host/Origin headers.
- **App Group/SIP:** PR #123 documents a macOS 15+ candidate. It remains unselected and unproven on the founder's Mac. No production signing identity, provisioning profile, entitlement, group identifier or migration design is assumed.
- **Delegation and founder authority:** runtime authority is now bound to immutable exact-event Delegation, and the supervisor rejects mismatches before joining. Consequential commitments remain fail-closed because the production authenticated delegation verifier and founder approval UI/receipt service are not wired.
- **Credential storage:** Hostinger password is stored separately in the OS credential vault from mailbox-selection metadata; Google OAuth client secret/access/refresh tokens and SIWC tokens are stored in the OS credential vault. The repository retains a documented, explicit one-process `QUANTUM_MAIL_IMAP_PASSWORD` diagnostic override; it is not a persistent `.env`/container credential path and must be unset immediately. Actual founder-Mac Keychain ACL, prompt, restart, reauthorization, deletion and recovery acceptance has not been performed. Local Google credential deletion does not revoke Google's remote grant; local Hostinger password deletion does not rotate/revoke it at the provider.
- **Trust/data-flow:** the endpoint inventory is documented in the local caller isolation blueprint. Full source-to-sink, egress, telemetry, developer-tool, Docker socket/volume/network and process-boundary acceptance remains open.
- **Latest main CI:** Foundation run `50472220947`, Vexa authenticated Compose run `50472220839`, and macOS WKWebView/XPC bridge run `50472220770` all report success on exact main head `a0b0d55b864ab32581c7a7780085e4ed533be4fe`. They validate repository CI/prototypes, not production route mediation or founder-Mac acceptance.
- **Remote phone access:** product requirement recorded in #120, but no LAN/internet exposure, Cloudflare Tunnel or control plane is authorized until local isolation and remote identity gates pass. The Mac remains the execution host; offline/asleep Mac means unavailable, not completed.

### Remaining Phase 1 exit gates

1. Founder-directed architecture selection and production design for the same-UID boundary, using the existing candidate comparison; do not infer a chosen architecture or macOS compatibility floor.
2. Implement production caller isolation and mediate every protected dashboard operation; remove or disable direct unauthenticated HTTP bypasses.
3. Production signing/entitlements/update policy, narrow operation schema, authenticated per-operation authority, replay/revocation and crash/restart behavior.
4. Actual founder-Mac adversarial tests for a hostile same-UID executable, direct HTTP attempts, Keychain ACL/prompts, restart, reauthorization, deletion and recovery.
5. Complete data-flow/egress/telemetry/developer-tool and Docker/host-boundary review with exact source/test evidence.
6. Implement a production authenticated delegation verifier and founder approval UI/receipt path, or keep consequential commitments permanently blocked.
7. Explicit credential lifecycle evidence for remote Google grant revocation and Hostinger provider-side password rotation/revocation; no remote action has been performed here.

**Exit decision:** Phase 1 is NOT complete. Do not start Phase 2, expose remote access, or mark the product production-ready until the blocking gates have actual implementation and acceptance evidence.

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
- Runtime-level commitment requests require FULL_DELEGATION or LATE_ARRIVAL_COVER mode, active consent and active AI control. CAPTURE_ONLY/NOTES_ONLY, pre-consent, stopped and founder-handover states block before approval verification. **Historical note:** the original PR #112-era implementation still accepted a constructor-supplied mode; this was superseded by PR #115, which derives mode and meeting identity from the exact immutable Delegation and rejects supervisor/runtime delegation mismatch before join. No production authenticated delegation verifier or founder approval UI/receipt is currently configured, so consequential commitments remain blocked. Tests cover the unconditional CAPTURE_ONLY/NOTES_ONLY blocks.
- The runtime emits a privacy-minimized authorization/denial event.

**Current limitation, intentionally fail-closed:** no production founder-authentication/approval verifier is wired into the application yet. Therefore restricted commitments remain blocked in production by default. Unit tests inject a test verifier only to exercise the policy contract; that is not live founder authorization, UI approval or end-to-end evidence.

**Tests added/updated:** `tests/test_policy.py` covers missing proof, verifier rejection/acceptance/exception, wrong meeting/action, stale/naive timestamps, unknown actions, replay rejection through a single-use verifier contract, and refusal to authorize conversation labels. `tests/test_meeting_runtime.py` covers boolean rejection, inactive/withdrawn/stopped runtime blocking, meeting-scoped verifier integration and CAPTURE_ONLY/NOTES_ONLY blocking even when a test verifier returns true. `tests/test_siwc.py` also proves rollback is attempted when the Keychain pointer file cannot be persisted.

## 3. Architecture and security observations

### P1 — Reconcile ADR-0025 / ADR-0026: browser join vs supported post-meeting artifacts

ADR-0026 is now recorded as ACCEPTED for the architecture direction the founder approved: stop retrying the Google-rejected automated Chromium sign-in path, preserve the transparent/no-evasion patch, and prioritize the supported Meet REST post-meeting transcript-artifact adapter. ADR-0025's no-evasion, no-guest-fallback, one-event delegation, disclosure, consent and fail-closed constraints remain binding; its browser-profile provisioning path is superseded where it assumes that the current automation route can be made reliable. The Meet REST API artifact path is post-meeting only and does not satisfy live join, live intervention, live audio, host handover or participant-facing conversation requirements. Live Vexa remains BLOCKED until an ordinary, supported, non-evasive sign-in/admission path is proven on the founder's exact Mac. This is an explicit capability boundary, not a replacement claim.


### P1/P2 — Local dashboard trust boundary

The founder selected YES in [ADR-0029](../adr/ADR-0029-local-dashboard-trust-boundary.md): malicious processes under the same macOS user are in scope. The decision is accepted; the required OS-backed caller-isolation implementation is NOT implemented and remains a Phase 1 blocker.

The dashboard binds to IPv4 loopback (`127.0.0.1`), validates Host on GET/POST, validates exact Origin on POST, requires JSON, limits request bodies to 16 KiB, and uses no-store/nosniff/frame/referrer/CSP headers. Report downloads add same-origin/fetch-metadata, basename, symlink, owner and private-file checks.

**Residual boundary:** it has no independent per-request local-process authentication or session capability. A same-user local process can construct the accepted Host/Origin headers and call loopback APIs, including data-bearing message/snapshot endpoints and local integration/delegation operations. Browser-origin checks protect against ordinary cross-site browser requests, not malicious processes already running as the local user. Same-user processes are explicitly untrusted under the accepted ADR-0029 decision. Add a verified OS-backed caller boundary before treating the dashboard as an authorization boundary. An ordinary-file bearer token, Host/Origin validation or loopback binding is insufficient. No such change is claimed in the current code.

### P1 — CodeQL issue #110

PR #111's exact-head CodeQL run #10 passed all configured JavaScript/TypeScript, Python and Actions analyses; post-merge CodeQL #11 also passed on the merge commit. Earlier PR #109 SARIF upload/configuration failure was documented as the default-setup/advanced-configuration conflict and subsequently corrected.

Alert-level triage is complete and issue #110 is closed. The exact finding dispositions and current CodeQL-disabled status are recorded in the authoritative disposition above. Do not treat historical successful runs or the zero-open-alert API snapshot as a fresh security scan.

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
- [x] ADR-0029 threat-model decision recorded YES: hostile same-user local processes are in scope. [ ] Implement and adversarially test production OS-backed caller isolation; prototypes #122/#124 do not mediate production routes. Host/Origin controls remain browser CSRF/network-origin defenses, not local-process authentication. Do not add an ordinary-file token or claim loopback Origin checks are sufficient.
- [x] Bind MeetingRuntime mode and meeting identity to the validated exact-event immutable Delegation; supervisor rejects a mismatched delegation before join (PR #115; regressions cover mode override, read-only authority fields and mismatch-before-join).
- [ ] Implement a genuine authenticated founder approval verifier and explicit founder approval flow before enabling restricted commitment types. Until then, those actions remain blocked.
- [x] Inspect and narrowly disposition the alert inventory: #110 closed after alert-level source-to-sink triage. CodeQL is currently disabled at founder direction; no fresh scan or ongoing scan coverage is claimed.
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
- Phase 1 remains IN PROGRESS. Issue #110 remains OPEN; ADR-0029 is ACCEPTED as a threat-model decision; implementation remains OPEN. Mac Keychain and live consented Meet acceptance remain outstanding.



Additional hardening in the current PR #115 branch: the runtime's Delegation and meeting ID are read-only properties backed by the frozen Delegation. This prevents reassignment of the authority object or meeting identity after construction. Regression: `test_runtime_delegation_and_meeting_identity_are_read_only`.

## Current-main Phase 1 security reconciliation — 2026-12-19

**Current main:** `7e87546fb391ef6da4b0004345cc45970e9bf324`.

### Merged code-level remediations
- **PR #115** merged as `f26caad7e84b204ae1f37e098adf179c55d8f9d1`: runtime mode and meeting identity are derived from the exact immutable Delegation; the supervisor rejects a mismatched delegation before join. Consequential commitments require a current, valid delegation and trusted verifier; production remains fail-closed. Exact-head Foundation #943 passed 499 deterministic tests.
- **PR #116** merged as `7e759202f77cf27d9b80772e5eeeaf1d8b9d5773`: Google OAuth refresh now persists a rotated refresh token only after stable subject/email verification, retains the old token when no replacement is returned, rejects empty tokens and invalid expiry values (including bool/zero/negative). Foundation #946 passed 504 tests; traceability passed with 69 normative FR IDs, 70 source identifiers including duplicates, 72 crosswalk rows and 222 cited test names.
- **PR #117** merged as `7e87546fb391ef6da4b0004345cc45970e9bf324`: IMAP LIST quoted-string parsing uses disjoint escaped/ordinary byte alternatives; the 4 KiB bound remains. Added valid escaped-quote and adversarial repeated-escape regressions. Foundation #948 passed 506 tests; the post-merge Foundation #949 also passed 506 tests and the same traceability validation.

### Code-scanning alert disposition
- Issue #110 is CLOSED after exact alert-level triage.
- Alert #3 (`py/weak-sensitive-data-hashing`, former source at `meeting_invitations.py:266`) was dismissed as a narrow false positive: its taint source was Keychain metadata containing mailbox address and IMAP username, while the IMAP password is stored in a separate Keychain item; the SHA-256 sink produces a deterministic event key, not a password verifier.
- Alerts #1 and #2 (`py/redos`) had previously been dismissed by the repository owner as mitigated. PR #117 now structurally removes the ambiguous regex overlap that those historical instances identified.
- The current API inventory contains zero OPEN alerts. This is not a fresh scan result: CodeQL Default Setup is `not-configured`, and `.github/workflows/codeql.yml` was removed at the founder's request in commit `8ca024ba6b5097627ee5895069b8c4edbec832f0`. No automatic CodeQL analyses are currently configured. No current-head CodeQL pass or “zero vulnerabilities” claim is made.

### Remaining Phase 1 exit gates
1. **ADR-0029 decision is ACCEPTED: YES.** Malicious same-user processes are in scope. The production OS-backed implementation remains open; XPC and WKWebView proof-of-concept PRs do not mediate current dashboard APIs. No decision is inferred.
2. **Production founder authority is not implemented.** The production authenticated delegation verifier and explicit authenticated founder-approval UI/receipt are not wired. Consequential commitments remain blocked; test-injected verifiers are not production identity proof.
3. **Full trust-boundary/data-flow review is not fully accepted.** The boundary evidence matrix is recorded in `docs/phase1/PHASE1_GATE_EVIDENCE_2026-12-19.md`; unverified egress, telemetry/developer paths, cross-process local access and live provider behavior remain explicit gaps.
4. **Credential lifecycle is not fully accepted.** Google/SIWC local logout removes local credential records but is not proof of remote grant revocation. Hostinger password removal deletes the local Keychain value only; provider-side password rotation/revocation requires the account owner. No remote revocation was performed.
5. **Actual Mac acceptance is outstanding.** No live macOS Keychain ACL/prompt/restart/reauthorization/deletion test was performed by CI. The founder's Mac and connected Google/Hostinger accounts were not accessed in this run.
6. **Meet/Vexa live join remains blocked by design.** ADR-0026 keeps the rejected automated browser sign-in/evasion path retired and prioritizes post-meeting Meet REST artifacts. No live consented Meet, live audio or remote-join acceptance is claimed.

**Disposition:** Phase 0 COMPLETE; Phase 1 remains IN PROGRESS; product/release NOT READY. Phase 2 must not begin until the remaining Phase 1 acceptance gates are explicitly resolved.