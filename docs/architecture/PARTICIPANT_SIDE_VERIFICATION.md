# Participant-Side Verification for Lobby Requests

## Goal
Do not reject a legitimate person merely because their name/email is absent from the invite list. Do not blindly admit an unknown person either.

## Flow for every unlisted request
1. Read waiting-room request metadata and deduplicate by the platform's stable request ID.
2. Keep the request on hold. Do not infer company, affiliation, or side from a display name, email domain, accent, or self-assertion.
3. Ask an already-established participant to confirm whether the requester belongs to the founder/Paragonel side, the client side, or a third party. Ask for the requester's name and reason for joining.
4. Accept a vouch only from a participant whose meeting-side role was established by founder delegation or explicit recorded confirmation before this request. A newly-arrived unknown guest cannot vouch for another unknown guest.
5. If a known participant confirms the side and the request is not blocked or security-flagged, admit and record the vouch. The report must say “participant-vouched”, not “identity verified”.
6. If nobody recognizes the person, participants disagree, the confirmer is not established, or a security flag exists, keep the request on hold and ask the founder. Never convert uncertainty into automatic denial.
7. Re-read the lobby queue after every action and verify the platform actually admitted the person.

## Important distinctions
- Invite list membership is a useful signal, not a complete allowlist.
- A side-vouch is contextual assurance only. It does not prove legal identity or employment.
- Open-admission mode does not bypass side confirmation for unlisted people. A truly public-meeting policy is a distinct explicit risk decision and is not enabled by a participant.
- Explicit host blocks and security flags override any vouch.
- Admission is not consent to AI disclosure, recording, or transcription. Those checks remain separate.
- Ask one established participant from the likely side first; if the likely side is unknown, ask the founder/host.

## Integration status
This is deterministic policy and test coverage only. The browser adapter must still expose lobby requests, send the question to the correct established participant, execute the host's admit action, and verify the result. No live Google Meet browser test has been performed.
