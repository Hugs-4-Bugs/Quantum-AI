# Quantum-AI

Founder-delegated AI meeting representative for Paragonel Technologies Pvt. Ltd.

> **Status: foundation only. Not ready for autonomous or client meetings.** Joining, listening, reasoning, speaking, interruption handling, and reporting are separate capabilities requiring end-to-end evidence.

## Non-negotiable principles
- Explicit founder delegation for one existing meeting only; no calendar-wide auto-join.
- Transparent AI identity; never impersonate the founder or a human.
- Obtain required AI/recording disclosure and consent before capture or participation.
- Truthful business representation; no fabricated traction, capabilities, staffing, pricing, or commitments.
- Deterministic approval gates for commercial, legal, financial, hiring, and other consequential actions.
- ₹0 incremental spend. No paid APIs, subscriptions, VPS, paid bot minutes, paid speech/transcription, paid trials, or auto-charge risks.
- ChatGPT Go is the only intended reasoning model, and only through an official, authorized plan-usage integration. No API billing, other models, local models, unofficial endpoints, or browser-cookie workarounds.
- No meeting creation, scheduling, rescheduling, cancellation, invitations, or automatic follow-up emails.

## Mandatory reading
1. `AGENTS.md` — operating contract for every agent/developer.
2. `docs/PROJECT_STATUS.md` — capability ledger and blockers.
3. `docs/PRODUCT_REQUIREMENTS.md` — use cases and acceptance criteria.
4. `docs/architecture/SYSTEM_ARCHITECTURE.md` — architecture and trust boundaries.
5. `docs/knowledge/CONTEXT_AND_MEMORY.md` — durable context and memory policy.
6. `docs/security/SECURITY_AND_PRIVACY.md` — threat model and privacy controls.
7. `docs/testing/QUALITY_GATES.md` — verification and release criteria.
8. `docs/adr/README.md` — accepted architecture decisions.

## Lifecycle
`Founder delegation → resolve one existing meeting → prepare scoped context → disclose AI / obtain consent → join → listen/transcribe → authorized reasoning → speak/respond → founder handover → leave → private report`

Every stage is separately testable. Critical failures fail closed.

## Local SIWC authorization prototype\n\nThe repository includes an experimental local OAuth client and text-only Responses adapter. After installing the project, use `quantum-ai auth login` to start OpenAI's official Sign in with ChatGPT OSS flow. This has not yet been tested with the founder's Go account. Do not run it until reviewing `docs/integrations/CHATGPT_PLAN_USAGE.md`. It requests explicit plan-use permission and stores credentials in the OS credential store.\n\n## Release rule
No client deployment until all critical quality gates pass on the exact deployed configuration and the founder explicitly approves the pilot.
