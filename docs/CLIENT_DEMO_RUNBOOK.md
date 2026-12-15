# Quantum-AI client demo runbook

Date: 2026-12-15

## Demo scope

The current safe demo is an explicitly founder-approved, consented Google Meet capture workflow:
- Read-only mailbox/calendar discovery and exact-event founder approval.
- Authenticated Vexa capture using the local Whisper route.
- Read-only Google Meet participant roster in the founder terminal and local dashboard.
- Explicit founder confirmation for any roster-to-diarization speaker mapping.
- Private evidence-linked DOCX/PDF report generation and dashboard download.

**Not enabled:** autonomous participant-facing speech, time-aware spoken greetings, participant-triggered model inference, or automatic voice-to-person identification. Current runtime is CAPTURE_ONLY. Google Meet's native UI is controlled by Google; Quantum-AI adds its own dashboard roster panel and does not rename participants inside Meet.

## 1. Pull and verify the current code

Run in the existing repository. Do not reset, stash, or overwrite local work.

```bash
cd /Users/prabhatkumar/Downloads/Quantum-AI
git status --short --branch
git fetch origin
git rev-list --count HEAD..origin/main
git pull --ff-only origin main
git log -1 --oneline
```

If the pull refuses because of local changes, stop and inspect the conflict. Do not reset, stash, checkout another branch, or overwrite the existing scripts/start-vexa-self-hosted.sh mode change or report files.

Activate the existing environment:

```bash
source .venv/bin/activate
```

## 2. Preflight the local runtime

```bash
quantum-ai vexa doctor
```

Proceed only if local Vexa API authentication and the local Whisper STT route pass. The authenticated Vexa browser identity and Google OAuth identity must be the same approved account and subject for roster enrichment. If roster authorization is unavailable or mismatched, transcript capture may continue but Quantum-AI must not invent participant names.

## 3. Start the local dashboard

In Terminal 1:

```bash
cd /Users/prabhatkumar/Downloads/Quantum-AI
source .venv/bin/activate
quantum-ai dashboard --port 8765
```

Open http://127.0.0.1:8765 in the browser. Keep this process running during capture.

The Overview tab has a Live Google Meet participants panel. It refreshes every five seconds while a roster snapshot is active. The Reports tab lists private DOCX/PDF files and provides same-origin download links.

## 4. Choose the meeting-start path

**Scheduled, mail-approved path:** use this when demonstrating the product's invitation workflow. In Terminal 2:

```bash
cd /Users/prabhatkumar/Downloads/Quantum-AI
source .venv/bin/activate
quantum-ai meetings sync
quantum-ai meetings list
```

Copy the exact event key for the intended meeting and approve only that event:

```bash
quantum-ai meetings approve "PASTE_EXACT_EVENT_KEY"
quantum-ai meetings watch --poll-seconds 10
```

The watcher polls read-only mail, claims only due founder-approved events, and starts the capture workflow at the scheduled time. The operator must still confirm the disclosure and participant consent interactively. Scheduled reports are saved as private DOCX files.

**Immediate manual capture path:** use the direct capture command in the next section when the meeting is already in progress. This path does not consume the mail/calendar approval record; it requires a canonical Meet URL and its own explicit operator disclosure/consent confirmation before joining.

## 5. Immediate manual capture

Set the canonical HTTPS Meet URL, title and actual meeting start time. The timestamp must be ISO-8601 with an explicit timezone and must be within the supported recent-start window.

```bash
export MEETING_URL="https://meet.google.com/xxx-yyyy-zzz"
export MEETING_TITLE="Client Discovery Demo"
export MEETING_STARTED_AT="2026-12-15T14:00:00+05:30"
```

Replace the timestamp with the meeting's actual start time; do not copy the example blindly.

Run one capture in PDF format:

```bash
quantum-ai meeting capture \
  --meeting-url "$MEETING_URL" \
  --meeting-title "$MEETING_TITLE" \
  --meeting-started-at "$MEETING_STARTED_AT" \
  --duration-minutes 15 \
  --poll-interval-seconds 3 \
  --transcript-startup-timeout-seconds 120 \
  --format pdf
```

The --output argument is optional. When omitted, the report is written to the private dashboard report directory.

Follow the consent prompt. Confirm the Vexa bot is admitted in the Meet host UI. If the roster is available, the founder terminal and dashboard show platform display labels. When a new diarization cluster is detected, the founder may type YES 1, YES 2, etc. only when personally certain of the speaker. Press Enter or provide anything else to leave that speaker unverified.

## 6. Review and retrieve the report

- Watch the live roster panel during capture.
- When capture stops, its ephemeral dashboard roster state is cleared.
- Open the Reports tab and download the generated PDF.
- Verify transcript evidence, participant attribution basis, consent state and unresolved speakers before sharing the report with the client.

The report library exposes metadata separately from report content. Downloads are confined to the configured private report directory and require same-origin browser context.

## 7. Demo acceptance checklist

- [ ] Vexa doctor passes local API authentication and local Whisper route.
- [ ] The exact calendar event is visible and founder-approved.
- [ ] Consent is granted for the test meeting.
- [ ] Vexa bot is admitted by the actual host.
- [ ] Roster appears in the founder terminal and dashboard.
- [ ] A known speaker is explicitly founder-confirmed; unknown speakers remain unverified.
- [ ] Finalized transcript segments arrive.
- [ ] Private PDF is generated and downloadable from the dashboard.
- [ ] Remote bot leave is confirmed.
- [ ] No transcript, roster or report is exposed outside the private local workflow.

## Demo claims that must not be made

Do not describe this build as an autonomous voice agent. It does not yet speak to meeting participants, greet them by name, run participant-triggered inference, or automatically identify voices. Those behaviors require the separately authorized FULL_DELEGATION path and founder acceptance of the audio, provider and consent gates. The current demo demonstrates controlled meeting capture, roster visibility, human-confirmed speaker attribution and evidence-linked reporting.

## Acceptance status correction

This runbook describes a **capture-only** demonstration, not an autonomous voice agent. Vexa diarization clusters do not identify client speakers. The current founder confirmation helper is constrained to the exact authenticated Google account subject; it cannot establish client identity. Keep client speaker labels unverified unless an independently authenticated participant-to-audio correlation source is available.

Participant-facing conversation, greetings and speech are disabled. Do not change this to FULL_DELEGATION without a separately approved provider-use path and updated policy review. Mac audio diagnostics do not prove Meet audibility. Live profile, Meet transcript and hardware gates must be completed on the founder Mac before client delivery.
