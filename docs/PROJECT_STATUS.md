# Project Status & Capability Ledger

Last updated: 2026-12-10

PRs #1–#4 were merged to `main` on 2026-12-10 after the deterministic CI suite passed. This merge establishes the local-test foundation only; it does not certify a live meeting runtime.
Overall status: FOUNDATION IN PROGRESS. Meeting runtime is not implemented. Not client-ready.

## Capability ledger
| Capability | Status | Evidence / blocker |
|---|---|---|
| Product requirements and scope | DOCUMENTED | PRODUCT_REQUIREMENTS.md |
| Architecture and trust boundaries | DOCUMENTED | architecture/SYSTEM_ARCHITECTURE.md |
| Durable context/memory rules | DOCUMENTED | knowledge/CONTEXT_AND_MEMORY.md |
| Security/privacy threat model | DOCUMENTED | security/SECURITY_AND_PRIVACY.md |
| Agent/developer operating contract | DOCUMENTED | AGENTS.md |
| Delegation and authority policy | DOCUMENTED | PRD/security docs |
| SIWC OAuth + text reasoning client | IMPLEMENTED / UNIT-TESTED | Local PKCE login, strict callback state/parameter validation, ID-token validation, OS credential-vault storage, refresh validation, local status/logout and model discovery/Responses stream; account entitlement not tested |
| ChatGPT Go plan-usage authorization | BLOCKED / UNVERIFIED | Go eligibility for OSS client unclear; actual account test required |
| SIWC client-meeting terms permission | BLOCKED — WRITTEN CLARIFICATION REQUIRED | Participant speech may trigger inference under founder's plan; SIWC terms restrict third-party-triggered requests; see ADR-0008 |
| Meeting join/leave | ADAPTER IMPLEMENTED / UNVERIFIED | Google Meet-only local Vexa HTTP adapter; Vexa service not installed or tested |
| Lobby admission decision policy | IMPLEMENTED / UNIT-TESTED | Invitee handling, hard blocks, security holds, and unlisted-guest side-vouch rules; no live lobby integration |
| Participant-side confirmation | IMPLEMENTED / UNIT-TESTED | Confirmation must match request ID and come from a previously established participant; vouch is not identity proof |
| Google Meet live lobby UI | BLOCKED / NOT IMPLEMENTED | Meet REST API does not document live waiting-room approval; host-authorized browser adapter and live test required |
| Live audio capture/transcription | BLOCKED / UNVERIFIED | Adapter can request bot and fetch transcript; no running Vexa/STT service or live media test |
| Speaker attribution | NOT IMPLEMENTED | Requires platform/audio tests |
| Go-powered live reasoning loop | ADAPTER IMPLEMENTED / UNVERIFIED | Text-only SIWC OAuth/Responses adapter and model discovery; founder's Go entitlement not tested; audio/video input unsupported |
| Speech output | BLOCKED | Vexa stable open-core does not ship /speak; no full-duplex audio injection path proven |
| Barge-in, echo and turn-taking | NOT IMPLEMENTED | Requires full-duplex tests |
| Founder handover | STATE MACHINE IMPLEMENTED / LIVE DETECTION NOT IMPLEMENTED | Deterministic handover transitions exist; reliable founder identity/presence detection and real-time control are absent |
| Meeting report | MARKDOWN CORE + DOCX/PDF EXPORT IMPLEMENTED / UNIT-TESTED | Strict JSON validation, timezone-aware timestamps, evidence references, private file permissions and no-overwrite export; no live transcript integration |
| Google Meet end-to-end | BLOCKED | Vexa stable candidate captures/transcribes but self-hosted speech path is unverified/absent |
| Client deployment | BLOCKED | Critical quality gates not passed |

## Founder constraints — do not reopen without explicit approval
- ₹0 incremental spending.
- ChatGPT Go is sole intended reasoning brain, subject to official authorization.
- No API billing, other models, local models, Ollama, OMLX, model routers, paid services, VPS or paid meeting minutes.
- Do not alter existing model assets, caches, projects or databases.
- No meeting creation, invitations, scheduling mutations or automatic follow-up email.
- Do not alter the separate **Paragonel $1B Goal** automation.
- Client deployment only after controlled end-to-end validation and founder sign-off.

## Known product context
- Company: Paragonel Technologies Pvt. Ltd.
- Founder: Prabhat Kumar.
- Product: AcquisitionOS, an AI-native client-acquisition operating system.
- Meeting identity: Quantum-AI, AI Representative of Paragonel Technologies, authorized by the founder.
- Existing ChatGPT conversations/memories are not automatically accessible to an external runtime. Use a curated, founder-approved business context package.
- Existing Hostinger Mail connector authorization in ChatGPT does not transfer to an external runtime.

## Environment notes (reverify before action)
Previously reported: Apple M1 MacBook Air, 8 GB RAM, macOS 26.5.2, limited free disk; Docker daemon was not running. Never assume these remain current. Never delete or modify local model files/caches.

## Active sequence
1. Foundation docs, deterministic policy/state machine, audit/report core, context-pack loader, SIWC OAuth/text adapter, and Google Meet Vexa adapter implemented. CI passes on tested revisions; latest PR head CI passed.
2. Implement local SIWC OSS OAuth/PKCE client and test actual Go account eligibility; no inference until explicit scope is granted.
3. Evaluate Vexa v0.12.28 as capture-only; no install until local resource and STT egress review.
4. Implement scoped context-pack loader, source provenance and local credential store.
5. Prove meeting join/transcription, then separately solve speech injection and interruption handling.
6. Run synthetic and founder-controlled consenting test meetings.
7. Client pilot only after all critical tests pass and founder approves.

## Initial repo history
- 2026-12-10: Empty repository initialized; foundation branch created. Initial README commit is on main. Foundation changes are being prepared in feature/project-foundation.
