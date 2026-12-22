# 2026-12-22 implementation addendum — superseded technical candidate status

ADR-0029 remains the accepted threat-model decision: hostile processes under the founder's same macOS UID are in scope. Its older investigation text below predates the selected architecture in ADR-0032. ADR-0032 selected and PR #131 implemented the native WKWebView + code-signing-pinned XPC broker + one-use Ed25519 protected-request proof boundary, with a separate helper-only Keychain XPC service. PR #134 adds broker crash/restart and ad-hoc signed upgrade/rollback contract tests, fail-closed operator relaunch behavior, dashboard accessibility contracts and Docker/worker host-boundary checks.

This is not production release acceptance. Developer ID signing, authorized App Group entitlement, macOS 15+ SIP behavior, real Keychain ACL/process-chain, production-signed upgrade/rollback and founder-Mac adversarial acceptance remain open. Do not treat synthetic/ad-hoc CI as proof of the founder's release build. Keep issue #119 open until those gates pass.

---

# ADR-0029: Local dashboard same-user trust boundary

- **Status:** ACCEPTED — threat-model decision selected; technical implementation and macOS acceptance OPEN.
- **Decision date:** 2026-12-19
- **Phase:** 1 — Architecture and security
- **Decision owner:** Founder / security owner
- **Related:** ADR-0027, ADR-0028, `docs/security/SECURITY_AND_PRIVACY.md`, `docs/phase1/PHASE1_ARCHITECTURE_SECURITY_REVIEW.md`, `docs/architecture/SYSTEM_ARCHITECTURE.md`, `docs/blueprints/LOCAL_CALLER_ISOLATION_AND_REMOTE_CONTROL.md`, GitHub issue #119.

## Context

The dashboard currently runs as a local web application bound to IPv4 loopback (`127.0.0.1`). It validates Host and Origin, requires JSON for POST, bounds request bodies, applies browser security headers and restricts report downloads to private files under the configured report directory.

These controls defend against remote-network access and ordinary cross-origin browser/CSRF requests. They do not authenticate a process running as the same macOS user. A same-user process can construct the accepted Host/Origin headers and call loopback endpoints. Exposed operations include local mailbox/context snapshots and local integration/delegation setup.

## Founder decision

**YES — malicious processes running under the same macOS user account are inside the threat model.**

Quantum-AI must not treat an arbitrary local process as trusted merely because it runs under the founder's macOS UID. The founder does not accept the same-user process as the application security boundary.

This decision rejects the previous proposal to treat every process under the macOS user account as trusted. It does not assert that the required mitigation already exists.

## Required security outcome

Before the local dashboard is treated as an authorization boundary:

1. A protected operation must be reachable only through an authenticated, OS-backed caller boundary or a demonstrably equivalent dedicated OS process/account boundary.
2. Caller authorization must be verified by the trusted host-side component, not asserted by caller-supplied HTTP Host/Origin headers.
3. A same-user untrusted process that can make direct loopback requests must be unable to read protected mailbox/context/report data or invoke integration, delegation or consequential-operation endpoints.
4. Missing, malformed, stale, replayed, revoked or unverified caller identity must fail closed.
5. The test suite must include adversarial same-UID callers and direct HTTP/API attempts, not only browser/CSRF tests.
6. macOS acceptance must verify the signed production build, caller identity, startup/restart, Keychain access, authorization failures, revocation/update behavior and failure recovery.
7. A random reusable token in an ordinary file, a browser Origin check, loopback binding alone, or Docker packaging alone is not an acceptable implementation.

## Implementation investigation — not an architecture selection

Apple's macOS 15+ App Group container System Integrity Protection is now an additional candidate to evaluate alongside XPC peer requirements and a dedicated service identity. App Group data containers can restrict access from apps outside the group even without the App Sandbox capability, subject to platform authorization and signing/entitlement setup. See [LOCAL_CALLER_ISOLATION_AND_REMOTE_CONTROL.md](../blueprints/LOCAL_CALLER_ISOLATION_AND_REMOTE_CONTROL.md#6a-additional-candidate--app-group-container-sip--private-xpc-macos-15).

This candidate is not selected. It must be validated using the founder's actual macOS version, a properly signed App Group member and an unrelated same-user executable. macOS prompts outside-group apps that attempt access; the test must prove denial when the user refuses, and account for social-engineering attempts. A registered `group.<name>` identifier requires provisioning-profile authorization; Apple's unprovisioned `<TEAM_ID>.<group>` form is supported for macOS group containers but is not supported as a Keychain access group. This means file-container protection and shared Keychain access may require different entitlement decisions. It also requires a tested migration of existing sensitive files into the protected group container, a minimal member list and a no-bypass design for the current HTTP routes. Do not assume that the CI CDHash XPC proof tests App Group SIP.


The detailed route inventory, candidate comparisons, data-flow boundaries, remote-control constraints and acceptance sequence are recorded in [LOCAL_CALLER_ISOLATION_AND_REMOTE_CONTROL.md](../blueprints/LOCAL_CALLER_ISOLATION_AND_REMOTE_CONTROL.md). Implementation is tracked in [issue #119](https://github.com/Hugs-4-Bugs/Quantum-AI/issues/119). Future phone-browser/Cloudflare architecture is tracked separately in [issue #120](https://github.com/Hugs-4-Bugs/Quantum-AI/issues/120).

Apple's XPC APIs expose code-signing requirements for incoming connections, including listener-side rejection of connections whose peer does not match the configured code-signing requirement. This is a candidate for a signed native broker/helper boundary. It is not yet selected as the complete architecture: the browser UI, Python runtime, container boundary, Keychain access and host-device integrations must be designed and tested together.

The implementation issue must compare at least:
- signed native XPC broker/helper with strict peer code-signing requirements;
- dedicated macOS service identity/account and narrowly scoped IPC;
- a hybrid design in which a native host component mediates OS resources and a containerized worker handles only non-host-privileged work.

No option may weaken the accepted threat model. No secrets may be copied into source, ordinary `.env` files, container environment variables, browser storage, logs or Git.

## Prototype evidence — XPC peer identity (2026-12-19)

A narrow NSXPC peer-code-identity proof passes on a GitHub-hosted macOS 15 ARM64 runner (PR #122; macOS run #13 and Foundation run #967 on head `cd331268a83109998d916f28548d95b23badcfc1`). The trusted client was accepted; a distinct rogue same-user executable with the same bundle identifier but a different code-directory hash received no XPC response; a subsequent trusted client was accepted.

This is **prototype evidence only**. It uses ad-hoc signatures and CDHash pinning in ephemeral CI. It does not prove production signing/update policy, trusted browser UI bridging, per-operation authorization, Keychain/Docker integration, protection against launch/automation of the legitimate client, or the full current dashboard route surface. The existing HTTP dashboard remains unprotected against direct same-UID requests. Issue #119 remains OPEN; Phase 1 is not complete.

## WebKit bridge prototype evidence (2026-12-19)

PR #124 demonstrates a native AppKit/WKWebView shell routing a single allowlisted main-frame local-file message to the code-pinned XPC broker. macOS workflow #4 and Foundation #978 passed on exact head `30793decaa86e83eb75c2eade7d3a9f815da38f2`. The test rejects subframe calls, unsupported operations and external navigation.

This remains synthetic UI evidence only. It does not replace the production dashboard, mediate current Python HTTP routes or close the direct same-user API bypass. It does not validate production signing, App Group SIP, Keychain, human/action intent or per-operation authorization. Issue #119 remains OPEN and Phase 1 remains IN PROGRESS.

## Local-first and future remote-control constraints

- The immediate operating target remains local-first on the founder's Mac. Docker may host suitable application/worker components, but Docker alone does not satisfy this ADR and does not grant a Linux container direct access to macOS Keychain or host audio devices.
- Preserve current databases, Docker volumes, Vexa/Whisper assets, browser profiles and local reports. No destructive migration or broad permission change is authorized.
- The dashboard remains the primary control surface. Do not require a separate native app on the founder's phone; the eventual phone interface should be the authenticated responsive web dashboard.
- The local service remains loopback-only until the complete caller and remote-access boundaries are implemented and accepted. Do not bind it to `0.0.0.0`, expose a raw port, or create an unauthenticated tunnel as a shortcut.
- Future remote browser access may use Cloudflare Access with a Cloudflare Tunnel or a separately hosted authenticated control plane. That is a future deployment decision, not authorized by this ADR. Cloudflare Access identity must be validated at the origin/trusted edge; do not trust client-supplied identity headers.
- If the Mac remains the execution host, it must be powered on, awake as required, connected to the network, and its local agent/tunnel must be healthy for remote commands to execute. A phone browser cannot execute work on a sleeping/offline Mac.
- A future Cloudflare-hosted control plane must separate remote user authentication/command routing from the Mac-resident execution agent that owns Keychain and local device access.

## Consequences

- Phase 1 remains OPEN until the OS-backed boundary is implemented, adversarially tested and accepted on macOS.
- The dashboard must not be described as protected from same-user malware until the required caller isolation is live.
- Phase 2 integration work must not expose currently loopback-only endpoints remotely.
- Remote phone operation is a browser-dashboard requirement; no standalone phone application is required.
- Any design that cannot preserve existing Keychain and local-device behavior must be rejected or explicitly redesigned without weakening protections.

## Acceptance checklist

- [ ] Threat model includes hostile processes under the founder's macOS UID.
- [ ] Candidate macOS isolation approach selected from evidence, not assumption.
- [ ] Signed native/OS boundary implemented and reviewed.
- [ ] Direct same-UID API access denied for protected operations.
- [ ] Hostile caller, replay, revocation, restart and upgrade tests pass.
- [ ] Real Mac acceptance is recorded on the exact release build.
- [ ] Dashboard remains usable through its browser UI.
- [ ] Local Docker/host-service separation preserves Keychain and device boundaries.
- [ ] No public/remote exposure occurs before the remote-access security gate passes.
