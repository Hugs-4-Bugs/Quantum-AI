# Product Requirements Document

## Product summary
Quantum-AI is a founder-delegated AI business representative for Paragonel Technologies Pvt. Ltd. It prepares for, joins, participates in, and reports on a specifically delegated meeting when the founder is busy, unavailable or joining late. It must disclose its AI identity, use approved context, ask adaptive questions, speak within delegated authority, hand over to the founder, and create a private evidence-based report.

## Actors
- Founder/principal: delegates one meeting, grants bounded authority, reviews reports and approves consequential actions.
- Quantum-AI: transparent AI representative, not a human, legal officer, employee or autonomous signatory.
- Participants: clients, candidates, investors, partners, vendors or colleagues; receive required disclosure/consent notice.
- Operator: configures runtime, secrets, retention, observability and deployment.

## Use cases
1. **Full delegation:** “Attend the 4 PM ABC client meeting.” Resolve one existing event; prepare; disclose AI identity; obtain consent; join; conduct bounded discussion; leave; produce report.
2. **Late arrival:** “I am 5–10 minutes late; start the discussion.” State only founder-provided estimate, begin discovery, and hand over after verified founder arrival.
3. **Founder unavailable:** handle one named meeting within explicit authority; do not imply founder will join.
4. **Client discovery:** understand business, problem, process, users, volume, integrations, security, desired outcomes, decision process, budget (ask; never infer), urgency, procurement, success criteria and alternatives. Summarize for correction.
5. **Candidate interview:** use approved job description, stage, duration and job-related rubric. Ask consistent follow-ups and produce evidence-based scorecard. No protected/irrelevant personal questions or final hiring decisions.
6. **Investor/partner/vendor/project/escalation:** adapt question strategy and escalation boundaries to meeting type.
7. **Post-meeting report:** metadata, consent, participants, summary, evidence, decisions, commitments, owners/dates, risks, unknowns, opportunity/candidate assessment, technical questions and approvals needed. DOCX/PDF only if supported.

## Functional requirements
- FR-01 One explicitly delegated, existing meeting; delegation is scoped, expires and can be revoked.
- FR-02 Resolve platform, event, time zone, attendees and URL unambiguously.
- FR-03 Prepare using least-privilege approved business context.
- FR-04 AI identity and consent gate before capture/active participation.
- FR-05 Platform adapter supports join, lobby, participants, leave and reconnect.
- FR-06 Live audio capture/output with verified media routing.
- FR-07 Streaming transcription with timestamps, speaker identity and confidence where available.
- FR-08 Only officially authorized ChatGPT Go plan usage; no alternative model.
- FR-09 Conversational response policy, turn-taking and grounded answers.
- FR-10 Barge-in stops current speech; echo protection and duplicate prevention.
- FR-11 Distinguish facts, hypotheses, requests, commitments and open questions.
- FR-12 Founder joins → concise handover, then defer to founder.
- FR-13 Deterministic guardrails for commercial/legal/financial/hiring commitments.
- FR-14 Consent withdrawal, network failure, model limit or uncertain transcript triggers safe stop/fallback.
- FR-15 Leave meeting and create private report.
- FR-16 Append-only audit events for delegation, consent, join, speech, approvals and report access.
- FR-17 Founder-approved, versioned business context with provenance.
- FR-18 Redact and separate founder-only vs client-safe information.
- FR-19 Founder can inspect/correct extracted decisions before external use.
- FR-20 Never create/schedule/reschedule/cancel meetings, send invitations or auto-send follow-ups.

## Non-functional requirements
Reliability: fail closed on missing permission/consent/authority/entitlement. Privacy: least privilege, minimal retention, deletion. Security: tenant isolation, secrets hygiene, injection resistance. Observability: redacted logs, trace IDs, audit events. Maintainability: adapter ports, typed contracts, pinned dependencies, ADRs. Cost: zero incremental monetary spend. Accessibility: multilingual support only after actual tests.

## Product truth
Never fabricate clients, logos, testimonials, revenue, funding, staffing, credentials, certifications, product readiness, security claims, price, delivery dates or guarantees. Classify every AcquisitionOS/company capability as verified production, implemented unvalidated, prototype, planned or unavailable.

## Out of scope
Calendar-wide auto-attendance; meeting creation or invites; auto-sent follow-up; contract signing; accepting offers; refunds; changing legal terms; final hiring decisions; covert recording; human impersonation; general-purpose model serving; any second/local model or paid service.

## Acceptance
All critical quality gates must pass on the exact deployment configuration. No severity-1/2 security/privacy issue may remain. Founder must explicitly approve client pilot.
