# ADR-0018: Explicit foreground capture CLI

- Status: ACCEPTED FOR IMPLEMENTATION
- Date: 2026-12-10

## Decision
Provide a foreground CLI requiring operator attestation of AI disclosure, participant consent and local zero-cost STT before creating a one-meeting CAPTURE_ONLY delegation. It joins via loopback-only Vexa, polls synchronously, stops on Ctrl+C/failure, and exports a private founder-review report.

## Consequences
No calendar access, scheduling, invitations, model inference, AI speech, automatic sharing or hidden background task. Lobby admission remains a manual host action. Vexa retention and local STT setup remain operator responsibilities.
