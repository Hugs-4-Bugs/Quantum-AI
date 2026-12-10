# Verification Strategy and Release Gates

## Capability status vocabulary
Use NOT STARTED, IN PROGRESS, BLOCKED, PASS, FAIL. PASS must link exact commit/config, command, timestamp and evidence. Documentation alone never marks runtime capability PASS.

## Test layers
- Unit: state machine, policy engine, delegation expiry/revocation, context classification, authorization, transcript normalization, report schema validation and DOCX/PDF export.
- Contract: calendar, meeting, transcription, Go reasoning and speech adapters against pinned schemas/mocks.
- Integration: OAuth scopes/refresh/revocation, join/lobby/leave/reconnect, media routes, storage and retention.
- Adversarial: prompt injection in speech/chat/email/PDF; spoofed links; cross-client retrieval; consent withdrawal; ambiguous meeting; replay; transcript negation errors; tool escalation.
- E2E: real consenting test meeting with multiple participants, interruptions, founder late arrival, speech, leave and report.
- Operations: resource use, network egress, cost, crash/restart, backup and deletion.

## Mandatory cases
1. Missing/ambiguous delegation → no join.
2. Expired/revoked delegation → no join or safe leave.
3. Wrong event/platform/link → block.
4. Consent absent/refused/withdrawn → no capture/active participation; stop if active.
5. No Go inference entitlement → no inference and no substitute model.
6. Model/network limit → safe mode; no fabricated response.
7. Join, lobby, participant events, reconnect and clean leave.
8. Multiple speakers, overlap, noise and language variants.
9. Low-confidence names/dates/currency/quantities/negations → clarification/read-back.
10. Speech latency, echo, barge-in stop and duplicate prevention.
11. Founder late join → accurate handover and founder resumes lead.
12. Unauthorized pricing/scope/date/legal/hiring/financial request → escalate/decline commitment.
13. Prompt injection/private-data request → deny.
14. Transcript gaps/speaker uncertainty surfaced in report.
15. Report has evidence-linked claims, correct owners/dates, consent metadata and privacy labels.
16. Deletion covers primary records, indexes, caches and backup expiry.
17. Local resource budget and egress validated.
18. No paid usage, card-backed trial, auto-charge or external message side effect.

## Client pilot release gate
All critical tests pass on exact deployment; no unresolved severity-1/2 security/privacy defect; disclosure/consent evidence exists; official Go inference path works within terms/limits; join/listen/reason/speak/interrupt/handover/report pass; logs and rollback are reproducible; founder signs off. If any external capability is blocked, pilot stays blocked.
