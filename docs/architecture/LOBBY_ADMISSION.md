# Lobby Admission Policy

## Requirement
Quantum-AI is the delegated meeting host. It must not reject a legitimate participant solely because their email/name is absent from the invitation list.

## Modes
- **Open admission (explicit founder setting):** admit every waiting join request, including unlisted guests, except requests with explicit block status or security flags. This is the mode for public/open meetings where the founder has chosen to admit everyone.
- **Controlled admission (default):** admit recognized invitees; hold unlisted guests for founder review. Never silently deny an unlisted person merely because they are not on the invite list.

Open admission is a per-meeting founder delegation setting. The model cannot turn it on based on a conversation or a participant's request. The setting and its value must be included in the signed/validated meeting delegation before the bot joins.

## Operational loop required in the platform adapter
1. Poll the platform's waiting-room/lobby queue.
2. Deduplicate requests by stable platform request ID.
3. Apply `decide_admission` to each request.
4. Execute admit/hold/deny through the authenticated host session.
5. Record decision, reason, actor, and timestamp in the metadata audit log.
6. Reconcile the queue after each action; never assume the platform accepted an action without checking.
7. Apply platform rate limits and stop on permission errors or ambiguous results.

## Security boundaries
- Invitation list is context, not an allowlist.
- Open admission means all waiting participants can enter; it increases exposure to spam, disruption, and impersonation. Founder must explicitly choose it for each meeting.
- Security flags and explicit host blocks take precedence over open admission.
- Admission is not consent to recording/transcription. AI disclosure and the separately required capture consent flow still run after admission.
- Quantum-AI must never claim an unverified email, employer, or identity based on a display name.

## Integration status
This module is a deterministic policy layer only. It does not yet connect to Google Meet's lobby UI or click the Admit button. A real browser-host adapter, authenticated session, UI state verification, and end-to-end lobby tests are required before claiming admission automation works.
