# ADR-0031: Do not treat local recorder capture as the Quantum-AI meeting representative

- Status: ACCEPTED (founder direction, 2026-12-21)
- Date: 2026-12-21
- Builds on: PRD, ADR-0025, ADR-0026, ADR-0029, ADR-0030
- Supersedes: ADR-0030 as the primary Google Meet product path. ADR-0030 remains optional internal experiment code only.

## Context

The founder's required product is a founder-controlled AI business representative that prepares for an exact delegated meeting, joins through a supported authenticated platform path, discloses its AI identity, obtains consent, listens, speaks conversationally within delegated authority, hands over to the founder and creates a private evidence-backed report.

The separate Vexa Desktop application launched on the founder's Mac, but its visible workflow is a local microphone/system-audio recorder. It does not join Google Meet, enter a lobby, admit participants, speak into the meeting, answer questions, negotiate or perform founder handover. The founder explicitly rejected this as the requested product solution. Building or installing that recorder is not a product acceptance criterion.

Two external platform/authorization constraints also need to be treated as first-class blockers rather than hidden behind another recorder:

1. Google Workspace announced on 2026-10-28 that Meet Media API Developer Preview is discontinued, new sign-ups are closed, and its endpoints will be permanently disabled on 2027-01-15. The generally available Meet REST API supports meeting spaces, conference/participant metadata, lifecycle events and post-meeting artifacts. It does not provide the live conference audio/media transport and AI bot join path required by FR-05/FR-06/FR-09/FR-10. Official sources: https://developers.google.com/workspace/release-notes and https://developers.google.com/workspace/meet/api/guides/overview.
2. OpenAI's current SIWC Quickstart lists eligible ChatGPT Plus and Pro users; Go is not listed in that eligibility statement. The SIWC Terms effective 2026-11-04 say another user's activity must not trigger requests to the authenticated user's account. Therefore participant speech cannot be used as an autonomous trigger for the founder's Go-plan inference under the present design. Official sources: https://developers.openai.com/siwc/quickstart and https://openai.com/policies/sign-in-with-chatgpt-terms/.

## Decision

1. **Reject Vexa Desktop as the primary Quantum-AI runtime.** It is not a product dependency or acceptance target. Do not ask the founder to install, build, configure or use it to make progress on the AI Meeting Representative.
2. Preserve PR #129's code and any existing Vexa Desktop source, settings, database, recordings and local installation. Do not delete, uninstall, reset, migrate or modify them as part of this ADR. The founder did not request data cleanup.
3. PR #129 and ADR-0030 may remain as optional internal recorder/capture experiments. They must not be described as satisfying authenticated join, host admission, live media, conversational speech, adaptive discovery or founder handover.
4. Keep the current runtime in CAPTURE_ONLY. Do not enable participant-triggered inference or speech via unofficial endpoints, API-key billing, another model, proxying, browser automation as an API, cookie reuse, guest fallback or evasion.
5. Continue repository engineering from the first incomplete canonical dependency: Phase 1 / issue #119 (production same-user caller isolation). Do not mark later phases complete from mocks, CI or recorder functionality.
6. Treat the autonomous Google Meet representative as **BLOCKED / NOT END-TO-END-VERIFIED** until both requirements exist: (a) a supported, available live meeting join/media path that exposes the required audio and platform identity/consent controls, and (b) a provider-authorized inference path whose terms permit the exact participant-facing workflow. Reassess platform and model choices only through an explicit ADR and founder authorization; do not silently alter the ₹0 / Go-only constraints.

## Consequences

- The founder's Vexa Desktop installation is not required to run the Quantum-AI product and should remain unused unless the founder explicitly chooses the optional recorder experiment later.
- The existing Google Calendar, mailbox, delegation, consent, evidence, report, audit and local dashboard foundations remain in the repository; this ADR does not imply they have passed live acceptance.
- Greeting helpers, turn managers, TTS primitives and transcript pipelines remain implementation components only. They do not prove that Quantum-AI can speak to a live Google Meet.
- Client pilot remains blocked. No change authorizes outbound email, Calendar mutations, report sharing, financial/legal commitments or automatic attendance beyond the exact existing delegation policy.

## Acceptance / follow-up

- Update project status and decision log so Vexa Desktop is not proposed as the product solution.
- Keep issue #119 open until its production route-mediation and founder-Mac security acceptance criteria pass.
- Record a supported live-media integration and an explicitly authorized inference-use decision before implementing participant-facing autonomous speech.
- Do not close founder-side live acceptance issue #27 until real meeting lifecycle, consent, transcript, report, privacy and audio evidence exists.
