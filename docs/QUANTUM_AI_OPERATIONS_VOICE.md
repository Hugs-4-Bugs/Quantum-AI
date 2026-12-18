# Quantum-AI Operations, Meeting Lifecycle and Voice Controls

## Status and scope

This implementation is a stacked feature branch based on the Google Meet transcript artifact importer. It does not merge or modify `main`.

### Phase A — dashboard synchronization

The loopback dashboard now has:
- A **Refresh all** action and scoped Inbox, Sent, Calendar and pipeline refresh actions.
- A background read-only synchronization worker while the dashboard process remains running.
- A default five-minute sync interval, configurable with `QUANTUM_DASHBOARD_SYNC_INTERVAL_SECONDS` (clamped to 60–3600 seconds).
- A 15-second local snapshot refresh so newly indexed records appear without a page reload.
- Per-source refresh results. Missing credentials are shown as blockers; a successful local snapshot refresh is not represented as a successful upstream sync.
- A non-overlapping synchronization lock to prevent simultaneous manual/background scans from racing.
- Calendar history with Upcoming, Ongoing, Past and Cancelled lifecycle groups and urgency labels.

The worker is process-local. It runs only while `quantum-ai dashboard` is running. It does not install a launch agent or silently configure a 24/7 system service. macOS sleep, network outages and missing credentials can interrupt synchronization.

Required upstream configuration:
- Google: approved Desktop OAuth client ID and secret in `QUANTUM_GOOGLE_CLIENT_ID` and `QUANTUM_GOOGLE_CLIENT_SECRET`, plus the existing founder identity in the OS credential vault.
- Hostinger: read-only IMAP credentials in the environment variables documented in `docs/FOUNDER_SETUP_RUNBOOK.md`.

Calendar and mail refresh remain read-only. They do not send, reply, delete, move, flag or mutate Calendar events.

### Phase B — meeting lifecycle and reports

The dashboard separates Calendar events into:
- **Upcoming** — start is in the future.
- **Ongoing** — start has passed but end has not.
- **Past** — end has passed.
- **Cancelled** — Calendar status is cancelled.

Urgency priority is based only on time, not inferred client value:
- P0: ongoing.
- P1: upcoming within 24 hours.
- P2: upcoming within seven days.
- P3: later upcoming.
- P4: past.

Email-derived invitations remain proposals until exact Calendar occurrence matching succeeds. Existing report metadata listing and private DOCX/PDF download remain available. Transcript artifact retrieval continues through `scripts/import-google-meet-transcript-artifact.py` and requires the exact delegated Calendar event, founder consent confirmation, supported Google Meet artifact access and an available transcript. No transcript content is automatically emailed or shared.

### Phase C — voice and meeting participation

The dashboard includes browser voice recognition and local speech synthesis for dashboard commands such as:
- "Refresh all"
- "Refresh calendar"
- "Refresh inbox"
- "Open reports"
- "Show meetings"

Browser support and microphone permission are required. This is a dashboard voice interface, not a meeting participant voice agent.

**Live meeting admission and participant-facing speech remain gated.** The runtime remains `CAPTURE_ONLY`. Existing capture workflow requires authenticated Vexa identity, local Whisper route, disclosure, explicit participant consent and founder-operated confirmation. Google's automated Chromium sign-in rejection is not to be bypassed. Do not add stealth/fingerprint spoofing, guest fallback, identity impersonation, unapproved OAuth scopes, autonomous speech, participant-triggered inference or commitments.

The dashboard voice command "join meeting" reports the current blocker; it does not attempt to join a call. Live end-to-end acceptance must be performed by the founder in a real, consented test meeting after a supported authenticated Vexa admission path is available.

## Local validation

From the feature checkout:

```bash
python -m pip install -e '.[reports]'
PYTHONPATH=src python -m unittest discover -s tests -v
quantum-ai --help
```

For local OAuth setup and mailbox configuration, follow `docs/FOUNDER_SETUP_RUNBOOK.md`. Never paste credentials, tokens or transcript contents into issue comments.

## Acceptance checklist

- [ ] Run the full deterministic test suite on the final branch head.
- [ ] Configure Google Desktop OAuth and verify a manual Calendar refresh from the dashboard.
- [ ] Configure read-only Hostinger IMAP and verify Inbox/Sent refresh and cursor progression.
- [ ] Leave the dashboard process running through at least two background sync intervals and verify new events/messages appear without reload.
- [ ] Verify past, ongoing, upcoming and cancelled Calendar records with known test fixtures.
- [ ] Verify exact event delegation remains required and can be revoked.
- [ ] Verify private report metadata and download permissions.
- [ ] Test browser voice commands with explicit microphone permission.
- [ ] Do not claim live meeting join or voice conversation until a supported Vexa identity/admission route passes founder-side end-to-end acceptance.
