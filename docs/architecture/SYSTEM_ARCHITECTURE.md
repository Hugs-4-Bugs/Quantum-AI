# 2026-12-22 implementation reconciliation — local-first/XPC boundary

This addendum supersedes the older "Target requirement, not implemented" and same-UID dashboard statements below. The local single-app architecture is now implemented in source: the existing dashboard runs inside the Quantum-AI native WKWebView host; protected HTTP routes require one-use XPC-signed request proofs; approval/request and Keychain capabilities are split into distinct embedded XPC services; and the Docker Compose boundary has rendered-config and worker-create regression gates in PR #134. This is implemented in source / CI under exact-head validation, not release-accepted. Production Developer ID signing, App Group/SIP, real Keychain ACL/process chain, live Docker daemon review, VoiceOver and founder-Mac adversarial acceptance remain open. Phone-browser remote access remains future and unauthorized. CAPTURE_ONLY remains the permitted runtime; no participant-facing inference or speech is enabled.

---

# System Architecture

## Single application boundary (FR-73)

Quantum-AI is one product and one founder-facing application. The existing responsive Quantum-AI dashboard is the primary control surface for integrations, meeting preparation, delegation, consent, runtime status, reports and governance. Do not create or require a second recorder, meeting client, companion application or replacement UI to satisfy a requirement. Internal macOS-native host/XPC broker and container workers are permitted only as implementation components of the same Quantum-AI package/runtime, with one setup and lifecycle. The local recorder experiment in ADR-0030 is not the product runtime and is not an acceptance substitute.

## Architectural direction
Start with a modular monolith and strict ports/adapters for a single-founder prototype. Avoid premature microservices, Kubernetes, queues and multi-tenant SaaS. External media and all third-party content are separate trust zones. Runtime coding is gated by proof of official Go inference entitlement and a compliant meeting/media path.

## Components
1. Delegation Gateway — authenticated one-meeting delegation, expiry, authority profile and revocation.
2. Meeting Resolver — separately authorized calendar read; exact event, timezone, attendees, platform and URL.
3. Context Orchestrator — least-privilege retrieval from approved sources.
4. Knowledge Pack — versioned founder-approved facts with provenance, validity and audience labels.
5. Policy Engine — identity, consent, authority, privacy, injection and action authorization.
6. Meeting Adapter — platform-specific join/lobby/participant/leave/reconnect.
7. Media Gateway — audio capture/output; explicit routing inventory.
8. Transcription Adapter — streaming segments with timestamps, speaker and confidence metadata.
9. Reasoning Port — only officially authorized ChatGPT Go plan usage.
10. Conversation Controller — turn-taking, discovery, uncertainty, interruption cancellation and echo protection.
11. Handover Controller — founder-arrival detection and transfer of floor/authority.
12. Report Service — source-linked report and structured action register.
13. Audit Ledger — append-only, privacy-minimized, hash-chained local events with integrity verification and owner-only permissions.
14. Runtime Supervisor — health, resource budget, reconnect, watchdog and shutdown.

## Data flow
Founder → Delegation Gateway → Meeting Resolver → Context Orchestrator → Policy Engine → Meeting Adapter.
Meeting media ↔ Media Gateway ↔ Transcription → Conversation Controller ↔ Reasoning Port.
Conversation Controller → Policy Engine → Speech Output.
State transitions → Audit Ledger. Transcript + approved context + audit → Report Service → founder-only storage.

## Critical invariant
No microphone capture, recording, transcription, model submission, speech output or external action until:
- explicit delegation identifies one meeting;
- platform/host rules permit participation;
- AI disclosure is delivered;
- required consent is obtained;
- data destinations/retention are approved;
- Go inference entitlement is verified;
- action is within delegated authority.
If any gate fails: no capture/speech; leave safely if already joined; notify founder.

## Runtime state machine
IDLE → DELEGATED → RESOLVED → PREPARED → CONSENT_PENDING → AUTHORIZED → JOINING → IN_MEETING → HANDOVER_PENDING or SAFE_MODE → ENDING → REPORTING → COMPLETE.
Failure states: REJECTED, BLOCKED, ABORTING, FAILED. Every transition carries delegation_id, meeting_id, correlation_id, actor, timestamp, reason and evidence reference. Reconnect must not duplicate speech or side effects.

## Data classification
- PUBLIC: approved public company/product facts.
- CLIENT_SHARED: facts explicitly approved for this client/meeting.
- FOUNDER_PRIVATE: internal strategy, personal data, financial position, private notes and risk assessments.
- RESTRICTED_SECRET: tokens, passwords, keys.
Only PUBLIC and scoped CLIENT_SHARED enter participant-facing context. FOUNDER_PRIVATE guides private preparation only. Secrets never enter model context, logs, reports or transcripts.

## Reasoning integration
Target is official ChatGPT Go plan-usage integration if the application is eligible and approved for intended use. Verify client authorization, inference grant, terms for delegated/background meeting use, quotas, retention and revocation. Identity-only OAuth is not inference access. Browser session reuse, cookies, private endpoints, UI automation as API, proxies and OpenAI API billing are prohibited. ChatGPT conversations/memories are not automatically accessible. If official inference is unavailable, mark BLOCKED; do not substitute another model.

## Meeting/media integration
Evaluate pinned open-source releases only after checking supported platforms, actual join/leave/lobby, media capture, consent, transcription destination, speech endpoint implementation, egress, resource cost and license. A bot that joins/transcribes cannot be assumed to speak. A docs endpoint is not proof that a specific release implements it.

## Deployment
Local Mac is for controlled testing only after resource validation. Prior report: M1, 8 GB RAM, limited free disk; Docker daemon not running. Recheck before install. No 24/7 availability promise. No paid VPS/cloud. No public endpoint accepting arbitrary meeting URLs. No tunnel without explicit approval, authentication and short lifetime.

## Resilience
Use idempotent delegation/join IDs, bounded retries, transcript dedupe, reconnect gap markers, safe mode on model limit/auth failure, no alternate model, and explicit shutdown/leave. If speech delivery state is uncertain after reconnect, do not repeat automatically; require reconciliation.


## Local-first deployment and remote dashboard direction (2026-12-19)

**Target requirement, not implemented:** Quantum-AI should run locally on the founder's Mac, with a persistent Docker runtime for components that are container-compatible. The dashboard remains the single browser-based control surface, including eventual access from a phone browser; no separate mobile app is required.

The existing OS credential vault and host-device integrations must not be moved into a Linux container by copying secrets into environment variables or shared files. A host-native trusted broker/agent must mediate macOS Keychain and any host-only resources. Container-to-host communication must use a narrowly scoped, authenticated interface and be covered by hostile-caller tests.

ADR-0029 is ACCEPTED with same-user processes in scope. The current loopback HTTP dashboard is not yet a security boundary against malicious same-UID processes. Keep it loopback-only and do not expose it over LAN or a tunnel until the OS-backed local caller boundary and remote access controls have passed acceptance.

Future phone-browser access may use Cloudflare Access + Tunnel to a still-running Mac agent, or a separately hosted Cloudflare control plane connected to the Mac agent. These are different deployment topologies and are not implemented or selected yet. If the Mac is the execution host, it must remain powered, awake as needed, connected and running the agent/tunnel for remote work. Cloudflare hosting does not remove the need to protect local Keychain and device access.
