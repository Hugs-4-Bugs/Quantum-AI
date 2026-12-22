# 2026-12-22 implementation status reconciliation

ADR-0032 is now the selected architecture and PR #131 has merged its protected dashboard request-proof implementation into main. PR #134 adds broker restart/upgrade/rollback contracts, rendered Vexa Compose and worker-payload host-boundary checks, and accessibility source contracts. The older baseline and route inventory below are historical design inputs, not current implementation status. Current code evidence is recorded in docs/phase1/PHASE1_ARCHITECTURE_SECURITY_REVIEW.md and the requirement matrix. Production signing, App Group/SIP, real Keychain ACL/process-chain and founder-Mac adversarial acceptance remain open. Future remote phone access remains unauthorized and unimplemented.

---

# Local caller isolation and remote dashboard control blueprint

**Status:** SELECTED DIRECTION — PARTIALLY IMPLEMENTED IN SOURCE / NOT RELEASE-ACCEPTED. ADR-0032 is authoritative for the selected architecture. Sections 9–11 below are dated historical prototype snapshots; section 12 records the current implementation and remaining gates.
**Decision:** ADR-0029 YES, 2026-12-19. Hostile processes under the same macOS user are in scope.
**Tracking:** GitHub issues #119 (Phase 1 local caller isolation) and #120 (future phone-browser remote control).

## 1. Purpose

Define the security and deployment work needed to keep Quantum-AI local-first on the founder's Mac, use Docker only for suitable components, preserve macOS Keychain and host-device access, and eventually operate the same browser dashboard from a phone without installing a native phone application.

The accepted implementation direction is documented in ADR-0032. This blueprint remains the detailed requirement/acceptance source; it does not assert that controls exist.

## 2. Current baseline

- Main baseline: d58a1aa5b5b2dc1dc0d0d62688781bf8bd4738a5.
- Dashboard server is implemented in src/quantum_ai/dashboard.py and binds ThreadingHTTPServer to 127.0.0.1.
- It checks Host on GET, Host and Origin on POST, enforces JSON POST bodies and a 16 KiB request-body bound, and applies browser/security headers.
- These checks help with network exposure and browser CSRF/origin controls; they do not authenticate a local process running as the same UID.
- Sensitive integration operations use macOS Keychain through host Python modules. A Linux Docker container does not automatically share the macOS Keychain API or host audio devices.
- Existing Vexa and Whisper Docker resources are separate components. They must not be deleted, migrated or re-created as part of this investigation.
- No remote dashboard/tunnel is currently authorized.

## 3. Protected local dashboard surface inventory

Initial source inspection of dashboard.py identifies the following routes. The inventory must be revalidated against source on every implementation PR and extended to every new route:

| Method | Route | Data / capability | Security consequence |
|---|---|---|---|
| GET | / | Dashboard application shell | UI delivery; does not itself authorize API access |
| GET | /api/sync-status | Provider sync status and errors | Operational metadata |
| GET | /api/integrations/status | Mailbox and Google connection metadata | Reveals connected account/status data |
| GET | /api/participant-roster | Current meeting participant state | Participant/context data |
| GET | /api/message | Selected mailbox message body via read-only fetch | Private message content |
| GET | /api/messages | Mailbox message listing | Private mailbox metadata |
| GET | /api/reports | Private report metadata | Private business/meeting metadata |
| GET | /api/reports/download | Private DOCX/PDF report bytes | High-sensitivity report data |
| GET | /api/snapshot | Combined dashboard context including mailbox/Calendar data | High-sensitivity aggregate context |
| POST | /api/integrations/hostinger/connect | Writes Hostinger credentials to Keychain and initiates sync | Credential mutation and external connection |
| POST | /api/integrations/hostinger/disconnect | Removes local mailbox credential | Credential lifecycle mutation |
| POST | /api/integrations/google/connect | Starts Google OAuth and credential storage flow | Identity/credential lifecycle |
| POST | /api/integrations/google/disconnect | Removes local Google credential | Credential lifecycle mutation |
| POST | /api/refresh | Starts mail/Calendar synchronization | Provider operations and load |
| POST | /api/attendance/delegate | Creates event-scoped attendance intent | Authority/delegation state |
| POST | /api/attendance/delegate-email | Creates invitation-derived attendance intent | Authority/delegation state |
| POST | /api/attendance/revoke | Revokes event-scoped intent | Authority/delegation state |

All these routes currently rely on the local HTTP server and its present request validation. None is independently authenticated against a hostile same-UID local process. Revalidate the route set, access levels and side effects before implementation.

## 4. Threat model

### In scope

- An unrelated local executable or script running under the founder's macOS UID.
- Direct GET/POST requests to loopback routes without using the dashboard UI.
- Forged Host/Origin and other caller-controlled HTTP headers.
- Request replay, stale session/capability use and malformed authorization messages.
- A local application or dependency that attempts to read accessible files, invoke the local service or manipulate local Docker resources.
- Cross-boundary access attempts between a web UI, host-native service and containers.

### Explicitly not guaranteed

- Protection against macOS administrator/root compromise, kernel compromise, physical compromise or a fully compromised trusted native application.
- Protection of data that the founder's macOS account can independently read outside the Quantum-AI protected service boundary.
- Correctness of external providers or their own account-security failures.

### Security invariant

An unrelated process must not obtain protected data or invoke protected operations solely because it shares the founder's UID or can connect to 127.0.0.1.

## 5. Candidate macOS architectures — evaluate, do not assume

### Candidate A: signed native XPC broker/helper

- A signed native component owns protected operations and host-only resources.
- An XPC listener enforces a strict code-signing requirement on incoming clients.
- A signed application component acts as the authenticated client; peer identity must be verified at the listener, not supplied in JSON.
- Browser JavaScript in Chrome/Safari is not a signed Quantum-AI process and cannot be trusted as the XPC client. Evaluate an embedded WKWebView/native bridge or another strictly authenticated UI adapter.
- A native bridge must expose a narrow allowlisted operation schema and must not become a generic shell, file-read or arbitrary HTTP proxy.
- Signed packaging, designated requirements, signing identity rotation and update behavior are acceptance requirements.

Apple references:
- https://developer.apple.com/documentation/foundation/nsxpclistener/setconnectioncodesigningrequirement(_:)
- https://developer.apple.com/documentation/foundation/nsxpcconnection/setcodesigningrequirement(_:)
- https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements

### Candidate B: dedicated macOS service identity/account

- Run protected data and provider credential operations under a dedicated OS service identity/account.
- Expose only a narrowly scoped authenticated IPC contract to the founder-facing UI.
- Verify how user-session identity, Keychain access, audio permissions and lifecycle management work before selecting this option.
- Do not assume ordinary owner-only files or a loopback port separate two processes with the same UID.

### Candidate C: hybrid native broker plus Docker worker

- Keep macOS Keychain and host-only device access in a trusted native host component.
- Run only container-compatible, least-privileged, non-secret processing in Docker.
- Keep internal container ports unpublished to LAN/public networks; define exact service-to-service reachability.
- Treat Docker daemon/socket control as a privileged capability. Same-user processes that can access the Docker API may be able to control containers; this must be included in the threat analysis and cannot be waved away as container isolation.
- Never pass macOS Keychain secrets into container environment variables, image layers, shared .env files or logs.

## 6. Design constraints

1. All protected data and side effects must be behind a single trusted authorization boundary.
2. Local web routes must not be independently usable as an authorization boundary if arbitrary same-UID processes can reach them.
3. Caller identity must be derived from an OS-authenticated channel and checked by the trusted service.
4. Authorize each operation according to data sensitivity and side effect; read access and credential/delegation mutations are not equivalent.
5. Validate inputs and bind every operation to an authenticated session, approved identity, exact target, freshness and replay policy as applicable.
6. Keep private reports, mailbox data, audit files and credential references owner-private; preserve no-store and redaction controls.
7. Fail closed on missing, malformed, stale, replayed, revoked or unverifiable caller identity.
8. Preserve all current local data, DBs, Docker volumes, Vexa/Whisper assets and user reports. No broad cleanup, destructive migration or implicit re-provisioning.
9. Retain the browser dashboard as the primary interface. The future phone experience is the same responsive web dashboard, not a separate native app.
10. CAPTURE_ONLY, exact-event founder delegation, explicit participant consent, manual admission, no automated outbound mail/Calendar mutation and no unauthorized inference/speech remain unchanged.

## 6A. Additional candidate — App Group container SIP + private XPC (macOS 15+)

Apple's current macOS documentation describes System Integrity Protection for App Group containers on macOS 15 and later, including apps that do not enable the App Sandbox capability. Apps outside the App Group that attempt to access protected container data trigger a macOS authorization prompt. Apple recommends using the App Group container as the primary local-storage location for apps without App Sandbox where local data needs this protection.

References:
- https://developer.apple.com/documentation/xcode/protecting-local-app-data-using-containers
- https://developer.apple.com/documentation/xcode/accessing-app-group-containers
- https://developer.apple.com/documentation/BundleResources/Entitlements/com.apple.security.application-groups
- https://developer.apple.com/documentation/XPC

Potential topology to prototype:
- A signed native Quantum-AI app owns the dashboard window and embeds the current browser UI in WKWebView.
- A private embedded XPC service is the only trusted entry to protected local operations and validates the caller's code-signing requirement.
- The app and private helper share a narrowly scoped App Group entitlement. Sensitive app state, metadata index, private reports and protected local configuration are migrated into the App Group container, subject to a tested migration/rollback procedure.
- Apple documents two relevant group identifier paths: registered `group.<name>` identifiers require the group in the provisioning profile; macOS also supports `<TEAM_ID>.<group-name>` without registering/provisioning that group, but Apple notes that this unprovisioned identifier form is **not supported as a Keychain Access Group**. If shared Keychain access is required, the design must use a properly registered/provisioned `group.` identifier or keep Keychain access in the owning app/service without sharing it. Do not assume one group identifier satisfies both needs.
- XPC/Mach service names for App Group IPC must use the App Group identifier as the prefix and stay within `BOOTSTRAP_MAX_NAME_LEN`.
- Keychain secrets use a deliberately selected and tested application/keychain access group. Do not migrate token bytes into files or Docker environment variables.
- Docker remains limited to components that do not need direct protected App Group/Keychain access; do not bind-mount the protected App Group container into Linux containers.
- The browser UI can issue only a finite, schema-validated set of named operations through a native WebKit message handler. The native host validates main-frame status, allowed origin/navigation, operation name, request shape, size and authorization; it forwards to the private XPC service. No generic shell, arbitrary file, arbitrary HTTP or reflection method is exposed.
- Remove the existing protected HTTP API surface from direct loopback use before this architecture is considered complete. Keeping the same unauthenticated HTTP routes as a parallel path would leave the bypass open.

Critical caveats:
- This candidate requires an exact macOS 15+ founder-device test and a production signing identity/provisioning setup that can authorize the App Group. The current GitHub-hosted ad-hoc CDHash XPC proof is not an App Group/SIP proof.
- macOS prompts applications outside the group when they attempt to access protected data; this is not a silent hard-deny. Acceptance must verify the prompt is presented and that denying it blocks read/write access, including repeated/background attempts. Do not instruct the founder to authorize unknown applications. A malicious application can still attempt social engineering to persuade the user to approve access.
- An App Group is a group boundary, not a per-operation user-intent mechanism. Any binary legitimately entitled to the App Group can access group data; therefore keep the membership list minimal and the XPC API narrow.
- A code-signing requirement authenticates an executable identity, not a human's intent. Do not expose a generic privileged API that a trusted app or injected page could misuse.
- The WKWebView bridge must bind to the exact trusted local content, reject cross-origin/subframe calls and keep a restrictive Content Security Policy. A content-world bridge must be evaluated carefully: the page world and isolated content world have different reachability semantics; do not treat isolation alone as authorization.
- Existing files currently outside the App Group remain exposed to same-UID processes until moved. A migration must be additive, verified, reversible and must not delete the originals until post-migration Mac acceptance is complete.
- Docker Desktop, bind mounts, Docker socket access, Keychain prompts, LaunchAgent lifecycle, audio permissions and host-device integrations must each be tested. App Group SIP does not automatically sandbox Docker or all same-user processes.

Historical feasibility note (2026-12-21, before ADR-0032): App Group SIP was a candidate at this point. **This candidate was subsequently selected by ADR-0032.** Its code path is now present in the one-bundle build and host migration implementation, but production signing, authorized entitlement, macOS outside-group denial and founder-Mac acceptance remain mandatory before protection can be claimed.

## 7. Future remote control — separate from local caller isolation

Remote phone access is NOT part of the current implementation and must not be enabled until issue #119 and the remote identity gates pass.

Two different topologies must be compared:

### Option 1: Cloudflare Tunnel + Access to the Mac-hosted dashboard

- cloudflared runs on the Mac and connects outward to Cloudflare; no inbound router/firewall port needs to be opened.
- Cloudflare Access authenticates the founder in the phone's browser.
- The origin/trusted edge must validate the Access identity token; do not trust spoofable identity headers or rely solely on perimeter configuration.
- The Mac must stay powered, awake as needed, online and running the local execution agent/tunnel.
- This is remote access to a self-hosted Mac origin, not deployment of the application into Cloudflare Workers/Containers.

Cloudflare references:
- https://developers.cloudflare.com/cloudflare-one/setup/secure-private-apps/private-web-app/
- https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/

### Option 2: Cloudflare-hosted control plane + Mac execution agent

- The browser dashboard and authenticated command plane may be hosted separately from the Mac.
- The Mac-resident agent keeps Keychain and device-specific operations local and initiates an authenticated outbound connection to the control plane.
- The cloud routes commands but does not receive raw provider secrets or bypass local policy.
- Define command IDs, idempotency, replay protection, per-operation authorization, audit, revocation, online/heartbeat state and stale/offline behavior.
- Evaluate Cloudflare Containers/Workers as cloud compute separately; do not assume a container instance is a permanently running Mac substitute. Container lifecycle and persistence must be tested against the product's needs.
- If the Mac is offline or asleep, the control plane must report unavailable; it must not fabricate completion. Safe queueing requires a separately approved command policy.

## 8. Implementation sequence

1. Inventory every protected route, data store, credential, Docker socket/volume and host integration.
2. Write an explicit data-flow/attacker-capability matrix.
3. Prototype the XPC peer code-signing route on a real Mac and a separately signed hostile client. In parallel evaluate whether a dedicated account is more suitable.
4. Select the smallest architecture that meets the invariant; record a new ADR or amend this ADR before production implementation.
5. Build the narrow native authorization broker and signed UI adapter, preserving browser-dashboard experience.
6. Move protected resources/operations behind the trusted broker; remove direct unauthenticated HTTP reachability.
7. Add direct same-UID adversarial tests and macOS integration tests for all route groups.
8. Validate Keychain ACL behavior, crash/restart, signing/update, revocation and failure recovery on the exact Mac release build.
9. Only after local isolation is accepted, design remote user auth and command routing under issue #120.
10. Only after both local and remote auth gates pass, run authenticated phone-browser and real-time status acceptance.

## 9. Acceptance evidence required

- Exact threat model and data-flow review.
- Signed Mac prototype with expected peer accepted and unrelated same-UID peer rejected.
- Direct HTTP attempts to every protected route group denied.
- No secrets or reusable capability written to ordinary files, .env, browser storage, container environment, logs or Git.
- XPC/broker service crash, restart, stale session, replay, revoked identity, malformed request, upgrade and rollback tests.
- Docker socket, port publication, bind mounts, container identity and network exposure explicitly reviewed.
- Real Keychain prompts/ACL, reauthorization, deletion and recovery tests on macOS.
- Dashboard UX regression tests.
- Status/roadmap/ADR/issue updates with exact commit, CI and live-Mac evidence.

## 10. Prototype evidence — macOS CI (2026-12-19)

A deliberately narrow XPC peer-identity proof now passes on GitHub-hosted macOS 15 ARM64:

- PR #122 head: `cd331268a83109998d916f28548d95b23badcfc1`.
- macOS workflow run #13: PASS.
- Foundation workflow run #967 on the same exact head: PASS.
- Test broker is pinned to a trusted caller CDHash. A distinct rogue executable uses the same bundle identifier but a different signed code-directory hash.
- Logs show: trusted caller accepted; rogue same-user process received no XPC response and was rejected (macOS reports a generic `NSCocoaErrorDomain` 4097 transport wrapper); a subsequent trusted caller was accepted, confirming the broker remained available.
- Test uses ad-hoc signatures and CDHash pinning in an ephemeral CI job. This proves only the XPC peer code-identity matching primitive.

**Not proven:** production Developer ID / Team ID identity and update rotation; signed app distribution/notarization; a complete trusted browser UI bridge; protection against a malicious process that launches or automates the legitimate signed client; per-operation human/agent authorization; Keychain access; Docker/container boundaries; every current HTTP route; founder-Mac acceptance. An XPC connection authorizes a code identity, not a human's intent. Production must keep the exported API narrow and independently enforce the authorization policy.

The prototype files live under `macos/CallerIsolationPrototype/`; test harness: `scripts/test-macos-xpc-peer-isolation.sh`; workflow: `.github/workflows/macos-caller-isolation-prototype.yml`. PR #122 is a prototype/evidence contribution only. Issue #119 remains open and blocks Phase 1 exit.

## 11. WKWebView-to-XPC bridge prototype evidence (2026-12-19)

A second narrow prototype demonstrates the native browser bridge layer:

- PR #124 current validated head: `30793decaa86e83eb75c2eade7d3a9f815da38f2`.
- macOS workflow #4: PASS.
- Foundation #978: PASS.
- The test bundles local static page assets in a WKWebView hosted by a native AppKit process.
- A main-frame local-file message using the exact `{operation: "health"}` schema is forwarded over a code-pinned XPC connection and receives the expected response.
- A same-origin subframe message is rejected.
- An unsupported operation (`run-shell`) is rejected.
- An external HTTPS iframe navigation to a reserved `.invalid` target is cancelled by the native navigation delegate before the page leaves the bundled local content.
- File URLs are canonicalized through symlink resolution and constrained to the approved bundled web root.

Historical prototype limitation recorded on 2026-12-19: this synthetic UI did not route Python dashboard API operations through XPC. This is superseded by the later production-facing implementation described in section 12 below. Production Developer ID/Team ID/App Group entitlement acceptance, main-frame XSS and asset integrity review, per-operation user/agent authority, live Keychain, App Group SIP, Docker host boundaries, audio, Vexa and provider integrations remain unaccepted.

The sample host and test page are under `macos/DashboardHostPrototype/`; the harness is `scripts/test-macos-wkwebview-xpc-bridge.sh`; workflow is `.github/workflows/macos-wkwebview-xpc-bridge.yml`. PR #124 is prototype evidence only. Issue #119 remains OPEN and blocks Phase 1.

## 10. Current status — historical snapshot, superseded by section 12

This status snapshot was written before the production route-proof, single-app packaging and Keychain/App Group integration work described in section 12. Do not use it as the current implementation inventory.

- Founder decision: accepted YES.
- At the time of this snapshot, local caller isolation was not implemented; issue #119 remains open today because the production signing, OS boundary and founder-Mac acceptance gates below still have not passed.
- Docker isolation review remains incomplete; no claim that Docker alone is a same-UID security boundary is made.
- Phone-browser remote access: FUTURE / NOT IMPLEMENTED / NOT AUTHORIZED (#120).
- Production release and client pilot: BLOCKED by remaining Phase 1–6 acceptance gates.


## 12. Selected implementation direction and current code evidence — 2026-12-21

ADR-0032 selects a single signed Quantum-AI macOS application bundle hosting the existing dashboard in WKWebView, a narrow XPC broker using OS peer code-signing requirements, and macOS 15+ App Group SIP for sensitive local files. Docker remains a least-privileged worker only. No second user-facing app or duplicate dashboard is permitted.

The current work branch wires `src/quantum_ai/dashboard_auth.py` into the production dashboard GET/POST route dispatch. The XPC broker issues one-use Ed25519 proofs bound to method, raw target/query, body digest, timestamp and nonce; the host WKWebView bridge supplies the proof for the existing dashboard's `quantumFetch` calls. Ordinary browser use without the native bridge is denied. Direct unauthenticated GET/POST integration tests exercise the HTTP boundary. The branch also contains the one-bundle macOS build script/workflow, embedded XPC service package, XPC-owned Keychain get/set/delete API with a signed helper and Python keyring adapter, and App Group copy-and-verify migration. This is implementation and deterministic/CI test evidence, not production release acceptance.

The macOS CI workflows for the earlier synthetic XPC and WKWebView proofs pass, but they use ad-hoc signing and synthetic UI. They are not founder-Mac release acceptance. Issue #119 stays OPEN and Phase 1 stays BLOCKED until the issue's full acceptance checklist passes.


## 12. Production HTTP mediation and native session proof implementation — 2026-12-21

The first production-facing code slice is now integrated into the existing Quantum-AI dashboard. It does not add another user-facing app.

- `src/quantum_ai/dashboard_auth.py` implements a strict Ed25519 proof verifier. Each proof is bound to the exact HTTP method, raw request target including query, SHA-256 of exact body bytes, timestamp and 16-byte nonce. It rejects expired/future proofs, malformed/duplicate-key envelopes, non-canonical base64url, wrong routes/methods, body/query tampering, replay and replay-cache exhaustion.
- `macos/CallerIsolationPrototype/BrokerService.swift` signs proofs inside the code-signing-verified XPC service. The broker exposes a main-frame-approved finite operation API; every dashboard process startup rotates the session signing key, so proofs from a previous host/backend session are not accepted by the new Python verifier.
- `macos/DashboardHostPrototype/DashboardHost.swift` validates the native WebKit message schema, obtains a new XPC session key, starts the existing `quantum-ai dashboard --port 0` backend as a child process, injects only the public verification key via its process environment, reads the server-selected ephemeral loopback port, and terminates the product host if the child exits or fails to become ready. The executable path must be inside the signed application bundle. The broker must be registered by the signed/protected app bundle; a writable temporary LaunchAgent plist is explicitly rejected as unsafe.
- `src/quantum_ai/dashboard.py` now fails closed on every enumerated sensitive GET/POST route before data access or side effects if there is no valid one-use native proof. The dashboard's JavaScript uses only its main-frame native bridge for those API calls; non-native browser access has no direct-fetch fallback. Private report downloads are routed through the same authorization path.
- A real loopback HTTP integration test checks unauthenticated `GET /api/snapshot` and `POST /api/attendance/delegate` return 403, and proves the snapshot/delegation side effects are not executed. A route parity test keeps the Swift signer and Python verifier allowlists identical.

**Still not accepted / blocked:** production signing under the founder's real Apple identity and its authorized App Group entitlement; macOS 15+ outside-group access-denial prompt; real Keychain ACL and host/backend/helper/XPC process-chain acceptance; exhaustive Docker socket/ports/mounts/credential boundary audit; broker/service crash, restart, revocation, update and rollback recovery; exact founder-Mac usability/accessibility and preservation/rollback acceptance. CI ad-hoc signatures/CDHash pinning prove only component test paths, not production identity or App Group SIP. Issue #119 remains OPEN and Phase 1 remains BLOCKED until all eight issue acceptance points are evidenced. No remote endpoint is enabled.
