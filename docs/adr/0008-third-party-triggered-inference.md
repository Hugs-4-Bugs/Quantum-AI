# ADR-0008: Third-Party-Triggered Meeting Inference Is a Compliance Blocker

- Status: BLOCKED — requires written OpenAI clarification
- Date: 2026-12-10

## Context
Quantum-AI is intended to participate in meetings on behalf of the founder. Client/participant speech would normally trigger transcript processing and Responses API requests under the founder's ChatGPT plan.

The Sign in with ChatGPT Terms require requests to arise from the authenticated user's activity or expressly authorized automation/background process, and also state that another user's activity must not trigger requests to the authenticated user's account. This wording creates a material uncertainty for real-time client meetings where a participant's utterance triggers inference.

## Decision
Do not use the founder's ChatGPT Go plan for client-facing live meeting inference until OpenAI confirms in writing that this exact founder-delegated, consented meeting-representative use case is permitted under the applicable SIWC terms.

OAuth consent and a successful test request do not by themselves settle this terms question. Do not attempt to evade the restriction by batching, relabeling, proxying, or claiming the client utterance is founder activity.

## Consequences
- SIWC implementation remains useful for local technical verification and permitted founder-originated tasks, but client-meeting runtime is blocked.
- Obtain written clarification from OpenAI before enabling live transcript-triggered Responses calls.
- If OpenAI does not permit the use case, the product is blocked under the current single-model constraint. Do not substitute another model/API/service without explicit founder approval.
- Client pilot remains prohibited until this decision is resolved and all other quality gates pass.
