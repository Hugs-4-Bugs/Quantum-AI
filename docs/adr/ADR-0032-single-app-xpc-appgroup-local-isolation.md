# ADR-0032: Single-application native host, XPC authorization and protected local data

- **Status:** SELECTED IMPLEMENTATION DIRECTION — PARTIALLY IMPLEMENTED IN THE WORK BRANCH / NOT RELEASE-ACCEPTED
- **Decision date:** 2026-12-21
- **Phase:** 1 — Architecture and security
- **Decision owner:** Founder / security owner
- **Supersedes:** The unselected candidate comparison in ADR-0029's blueprint; does not supersede ADR-0029's accepted same-UID threat model.
- **Related:** FR-73; NFR-SEC-01 through NFR-SEC-12; ADR-0027; ADR-0029; ADR-0031; blueprint `LOCAL_CALLER_ISOLATION_AND_REMOTE_CONTROL.md`; issue #119.

## Context

The production dashboard is a Python `ThreadingHTTPServer` bound to `127.0.0.1`. Host/Origin and browser headers are not same-UID authentication. The implementation now places an Ed25519 verifier before every enumerated sensitive GET/POST operation; the XPC broker issues one-use proofs bound to method, raw target/query and exact body; the WKWebView bridge obtains those proofs; and the host starts the Python dashboard child with a fresh per-session public key and ephemeral loopback port. Real HTTP tests prove direct unauthenticated GET and POST requests are denied before protected handlers execute. This closes the direct HTTP route bypass in the current branch, but the application is not yet a complete signed/protected product bundle.

The founder explicitly placed malicious same-UID processes inside the threat model. FR-73 additionally requires one Quantum-AI product and one primary dashboard, not a second recorder, meeting client, companion app or replacement UI.

## Decision

Select the following as the only implementation target for issue #119:

**One signed Quantum-AI macOS application bundle, embedding the existing responsive dashboard in WKWebView, with a narrow XPC authorization broker and macOS 15+ App Group System Integrity Protection (SIP) for sensitive local files.** Docker remains an optional worker runtime for non-host-privileged processing only; it is not the authorization or same-user data-isolation boundary.

The .app bundle is the single Quantum-AI application surface. Its WKWebView renders the existing dashboard UI; it is not a second product experience. Native host and XPC components are internal implementation pieces of that same package.

## Required trust and data flow

1. The signed Quantum-AI host owns the dashboard WKWebView. The bridge accepts messages only from the exact trusted main frame and a fixed named-operation allowlist. It rejects subframes, external navigation, arbitrary shell, arbitrary file access, arbitrary HTTP proxying and reflection.
2. The XPC listener enforces a server-side code-signing requirement for the expected Quantum-AI host. The host independently pins the XPC service identity. Caller-supplied HTTP headers are never accepted as proof of process identity.
3. For each protected dashboard request, the broker issues a short-lived Ed25519 proof bound to the exact HTTP method, raw request target (including query), SHA-256 of the exact body bytes, timestamp and cryptographically random nonce. The Python API verifies the pinned public key, target allowlist, expiry, body digest and signature, then consumes the nonce exactly once. Replays, altered requests, stale proofs, revoked/restarted broker keys and missing proofs fail closed. No reusable bearer is written to disk, browser storage, environment, container or logs.
4. The native host starts and supervises the Python dashboard process, supplies only the broker's public verification key through a private process-start channel, and restarts the dashboard when the broker identity/key generation changes. The public key is not a secret; the private signing key never leaves the broker.
5. Sensitive local files move to the Quantum-AI App Group container protected by macOS 15+ SIP. The App Group entitlement is granted only to the native host and bundled Python backend, which need the protected data path. The approval XPC service, Keychain XPC service and Keychain helper receive no App Group entitlement; they access their capabilities only through their respective narrow XPC contracts. Existing databases, audit ledgers, mailbox indexes, private reports and protected local metadata are migrated by copy-and-verify with a rollback path. Source files and backups are not deleted until founder-Mac acceptance confirms the new data path.
6. Keychain and founder-approval capabilities are split across two embedded XPC services inside the same Quantum-AI.app. The approval broker accepts only the signed native host and exposes only session-key rotation, request-proof signing and native-confirmed, meeting/action-bound approval-receipt signing. A separate Keychain broker accepts only the signed Keychain helper; the helper first validates its own location and signed backend → signed host process chain, then invokes allowlisted Keychain get/set/delete operations. The helper cannot reach the approval broker, and the native host cannot reach the Keychain broker. Existing credentials are preserved; no secret is put into Git, ordinary files, browser storage, .env or container environment. Python may receive only the minimum credential material needed for a host-side provider operation through the authenticated product process channel. No credential bytes are passed to Linux containers.
7. Docker workers do not receive the Docker socket, the App Group container, Keychain access, host credential files or broad host-volume mounts. Internal worker ports remain unpublished outside the intended product network. Host-only audio and Keychain operations remain on macOS.
8. All existing attendance, consent, exact-event delegation, CAPTURE_ONLY, no-outbound-email, no-Calendar-mutation and zero-incremental-cost policies remain unchanged.

## Why this direction

- **Signed XPC + WKWebView alone is rejected as insufficient:** it authenticates the native caller but does not protect ordinary same-UID-readable files or remove the current HTTP bypass.
- **Dedicated macOS service account is not selected as the default:** it would split the founder workflow across OS identities and requires separate session, Keychain, OAuth, audio-device and lifecycle acceptance not currently demonstrated. It is the fallback investigation only if the App Group route cannot be signed or accepted without paid services.
- **Docker-first isolation is rejected as the security boundary:** a process running as the founder can control the local Docker daemon/socket in the current threat model; container ports and bind mounts add attack surface and do not protect macOS Keychain or host devices.
- **App Group SIP is required for sensitive file isolation:** Apple documents SIP-protected App Group containers on macOS 15 and later, including apps without App Sandbox. macOS may prompt when an app outside the group attempts access; acceptance must demonstrate that denying the prompt blocks access. It is not a silent guarantee against a user who approves a hostile app.
- **XPC code signing is required for process identity:** Apple's listener API enforces a code-signing requirement on incoming peers. A code signature identifies an executable, not human intent, so every XPC method must remain narrow and the product policy must independently bind operations to consent, delegation and authority.

## macOS, signing and zero-cost gate

- Minimum target for the selected App Group SIP path is macOS 15. The founder's actual OS version and exact signing identity are not yet verified in this repository.
- A provisioned `group.*` identifier requires the entitlement to be authorized by the provisioning profile. Apple's macOS `TEAM_ID.group-name` unprovisioned form does not require a profile, but it is not a Keychain access group. File-container entitlement and Keychain access therefore remain separate design concerns; do not assume one group identifier solves both.
- No paid developer membership, paid service, certificate, subscription or signing bypass may be introduced. The implementation must prove the current zero-cost signing route on the founder's actual Mac. If no supported zero-cost signing/entitlement path exists, stop before migration and return to the dedicated-service-identity feasibility decision. Do not fall back to an unprotected loopback API.
- CI ad-hoc CDHash proofs are not production-signing or founder-device acceptance.

## Required implementation sequence

1. Re-inventory all dashboard routes, all filesystem resources, Keychain services, LaunchAgents, Docker volumes, ports, mounts and host-only resources. Keep the inventory synchronized with code.
2. Build the native Quantum-AI host and XPC broker as components of one .app bundle; establish signed identity and mutual peer requirements.
3. Implement the operation allowlist and per-request Ed25519 proof contract in the XPC broker and Python verifier. Add exact route/body binding, expiry, replay, key-generation revocation, crash/restart and malformed-proof tests.
4. Convert the existing dashboard fetches/downloads to the main-frame bridge; launch the existing Python dashboard only from the native host. Remove direct unauthenticated access to every protected HTTP route. A browser without the trusted native bridge may receive the UI shell but must not receive protected data or invoke protected operations.
5. Move Keychain operations behind the native broker and migrate sensitive files into the SIP-protected App Group by verified copy, preserving originals/backups until acceptance.
6. Review Docker configuration and prove the worker cannot access protected host resources, Docker socket, App Group data or credential stores.
7. Run adversarial same-UID tests for every route group and resource, including forged Host/Origin, direct HTTP, invalid peer signature, request/body tampering, replay, stale/revoked key, service restart, upgrade, crash and broker failure.
8. Run founder-Mac acceptance on the exact signed release candidate: macOS 15+, entitlement validation, denied outside-group access prompt, Keychain ACL and restart, full dashboard usability, preserved data and rollback. Record the exact OS/build/commands/results.
9. Only after all local checks pass may Phase 1 be considered for exit. Issue #120 remote browser access remains disabled until local isolation and separate remote identity controls pass.

## Acceptance evidence

Issue #119's eight acceptance points remain mandatory. In addition:
- A route inventory generated from the live server dispatch and the XPC allowlist must have no omissions.
- Direct requests to each protected GET and POST route fail without a valid one-use native proof.
- A valid proof succeeds only once and only for the exact method, target and body; a changed query, body, route or method fails.
- Broker restart invalidates every prior proof/key generation and does not leave the dashboard in a fail-open state.
- The signed host is the only XPC caller accepted; a distinct same-UID executable is denied.
- Denying the macOS outside-group authorization prompt leaves protected data inaccessible.
- No destructive migration or Docker-volume mutation occurs before founder approval.
- Existing dashboard behavior and accessibility remain intact inside the single Quantum-AI application.

## Current status

**Architecture direction selected. The current work branch contains implementation for the same-user HTTP authorization boundary, XPC proof broker and peer-signing checks, WKWebView bridge, native host/backend supervision, one-bundle build script/workflow, embedded XPC service packaging, Keychain broker get/set/delete operations with a signed helper and Python keyring adapter, plus copy-and-verify App Group migration and fail-closed protected-storage startup. The builder now scopes the App Group entitlement to the host/backend only; the helper and both XPC services are signed without that filesystem entitlement. A source-level regression test enforces the signer target list. The branch's macOS CI uses temporary/ad-hoc signing and does not prove the founder's production signing identity, authorized App Group entitlement, macOS 15+ SIP denial prompt, real Keychain ACL/process-chain behavior or preservation/recovery on the founder's Mac. The two embedded XPC interfaces are now split: the approval service trusts only the native host; the Keychain service trusts only the helper, which independently validates the signed backend-to-host process chain. Docker socket/port/mount review and broker/service crash/restart/upgrade recovery acceptance also remain. Treat implementation and CI as evidence of code paths only, not Phase 1 exit or a production release. Issue #119 remains OPEN and Phase 1 remains BLOCKED.
