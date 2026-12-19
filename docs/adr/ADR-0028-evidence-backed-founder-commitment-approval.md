# ADR-0028: Evidence-backed founder approval for consequential commitments

- **Status:** Accepted security policy; production approval integration remains blocked/unimplemented.
- **Date:** 2026-12-18
- **Phase:** 1 — Architecture and security
- **Related requirements:** FR-13; FR-09/FR-72 remain separately gated by official inference authorization and CAPTURE_ONLY restrictions.
- **Related code:** `src/quantum_ai/policy.py`, `src/quantum_ai/meeting_runtime.py`.
- **Related tests:** `tests/test_policy.py`, `tests/test_meeting_runtime.py`.

## Context

The previous commitment policy used a negative list: listed high-impact categories required approval, but every unlisted string was implicitly allowed. It also accepted a boolean `explicit_founder_approval=True`. A caller-supplied boolean cannot prove who approved what, for which meeting, or when. That is insufficient for pricing, discounts, scope, delivery dates, SLAs, legal terms, refunds, hiring decisions, offers, spending or resource allocation.

## Decision

1. **This is a commitment gate, not a conversation/action gate.** Only registered consequential commitment types can reach the approval-evidence path. Unknown types and non-binding conversation labels (questions, summaries, status updates) are blocked here; future conversational turns require a separate Phase 4 authorization policy and cannot inherit this permission.
2. **Consequential commitments require an evidence receipt.** The receipt is bound to one exact meeting ID, one exact commitment type, one opaque approval ID and a timezone-aware approval timestamp.
3. **A trusted verifier is mandatory.** The policy allows the restricted action only when an injected verifier authenticates the receipt and returns the literal boolean `True`. Verifier errors, missing verifier, mismatch, invalid/naive time, stale receipt (older than five minutes) or excessive future skew all block.
4. **Runtime mode and state are part of the gate.** A commitment request is denied unless the runtime mode is FULL_DELEGATION or LATE_ARRIVAL_COVER, the meeting runtime is active, participant consent is still granted and Quantum-AI currently has control. CAPTURE_ONLY and NOTES_ONLY always block before approval verification, even if a verifier would accept the receipt. Requests after stop or during founder handover fail closed.
5. **No production verifier means no approval.** The current application does not yet implement an authenticated founder approval UI/record-verification service. Restricted commitments therefore remain blocked in production. Unit tests may inject a fake verifier to test the policy contract; that does not confer real authorization.
6. **No authority expansion.** This ADR does not enable participant-facing speech, meeting negotiation, model inference, outbound communication, Calendar mutation or any action forbidden by CAPTURE_ONLY, the operating contract or other ADRs.

## Alternatives considered

- **Keep the boolean:** rejected because it is caller assertion and can be passed accidentally or maliciously.
- **Allow unknown action strings:** rejected because new categories silently inherit authority.
- **Allow all consequential categories after a UI click without a durable receipt:** rejected because it is not auditable or bound to the exact meeting/action.
- **Implement a paid external approval service:** rejected; violates the ₹0 incremental-spend boundary and is unnecessary for this local-first system.

## Consequences

- Some existing callers must migrate from the boolean parameter to typed approval evidence.
- Restricted actions are unavailable until a trusted verifier backed by an authenticated founder control path exists.
- The verifier must validate founder principal/session, approval ID, exact meeting/action, freshness, revocation/consumption semantics and audit provenance. Merely checking the dataclass type is not enough.
- No non-binding action is authorized by this commitment API. A future conversational policy must be independently scoped to the runtime mode, consent, delegation, provider entitlement and turn-taking rules.

## Acceptance evidence

The code-level policy tests cover missing/false/true injected verifier, wrong meeting/action, stale/naive timestamp, unknown action type, replay rejection through a single-use test verifier and refusal to authorize conversation labels. Runtime tests cover caller-asserted boolean rejection, no-consent/stopped-state denial, verifier integration and unconditional CAPTURE_ONLY/NOTES_ONLY denial. Exact-head Foundation/CodeQL runs remain the merge gate for this implementation slice. Live founder approval and production verifier acceptance are still **PENDING**.

## Rollback

Do not restore the previous caller-supplied boolean or unknown-action default-allow behavior. If the new integration has defects, keep consequential commitments blocked while fixing or removing the incomplete verifier path.



## Runtime delegation-binding amendment — 2026-12-19

PR #114 binds runtime authority to the exact event delegation:

- `MeetingRuntime` now requires a `Delegation` object and derives meeting ID and mode from that immutable object. A separate caller-supplied mode argument is no longer accepted.
- `MeetingCaptureSupervisor.start` rejects any delegation that differs from the runtime-bound delegation before invoking the remote join adapter.
- Consequential commitment authorization additionally requires the delegation to remain ACTIVE, have valid timezone-aware issue/expiry times, be unexpired, and pass a trusted injected verifier that returns literal `True`.
- Missing, false, throwing, expired or revoked delegation verification fails closed.
- Regression tests: `test_runtime_mode_cannot_be_overridden_independently_of_delegation`, `test_full_delegation_commitment_requires_trusted_delegation_verifier`, `test_expired_or_revoked_delegation_blocks_even_when_verifier_accepts`, and `test_runtime_rejects_a_different_delegation_mode_before_join`.

Foundation #939 passed on exact PR head `8534f03a4becd8a2bf70316d721d5804181a4443`: 498 tests; traceability validator passed with 69 normative FR IDs, 72 crosswalk rows and 221 cited test names. CodeQL Advanced #58 passed on the same head for Python, JavaScript/TypeScript and Actions.

This closes the constructor-mode divergence finding for the current runtime/supervisor seam. It does **not** implement a production authenticated delegation verifier or founder approval UI. No production FULL_DELEGATION commitment path is enabled; consequential commitments remain blocked without those trusted integrations. Live Mac/Vexa/Meet acceptance remains pending.



Runtime identity is now immutable at the object boundary as well: `delegation` and `meeting_id` are read-only properties backed by the frozen Delegation. The mutable runtime cannot independently replace its authority object or meeting identity. Regression: `test_runtime_delegation_and_meeting_identity_are_read_only`.