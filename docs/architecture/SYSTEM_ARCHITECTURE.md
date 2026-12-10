# System Architecture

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
