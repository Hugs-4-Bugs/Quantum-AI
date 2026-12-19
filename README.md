# Quantum-AI

Founder-delegated AI meeting representative for Paragonel Technologies Pvt. Ltd.

> **Status: deterministic capture/report foundation implemented; not ready for autonomous or client meetings.** Local macOS audio/TTS and a consented Vexa capture path have code and automated tests, but live platform, hardware, inference-policy and end-to-end acceptance gates remain.

## Non-negotiable principles
- Continuous local monitoring of the selected Google Calendar and explicitly connected mailboxes; every join still requires founder delegation for one exact event occurrence.
- Transparent AI identity; never impersonate the founder or a human.
- Obtain required AI/recording disclosure and consent before capture or participation.
- Truthful business representation; no fabricated traction, capabilities, staffing, pricing, or commitments.
- Deterministic approval gates for commercial, legal, financial, hiring, and other consequential actions.
- ₹0 incremental spend. No paid APIs, subscriptions, VPS, paid bot minutes, paid speech/transcription, paid trials, or auto-charge risks.
- ChatGPT Go is the only intended reasoning model, and only through an official, authorized plan-usage integration. No API billing, other models, local models, unofficial endpoints, or browser-cookie workarounds.
- No Calendar mutations or meeting invitations. Outbound email remains disabled pending a separate explicit authorization decision.

## Mandatory reading
1. `AGENTS.md` — operating contract for every agent/developer.
2. `docs/PROJECT_STATUS.md` — capability ledger and blockers.
3. `docs/PRODUCT_REQUIREMENTS.md` — use cases and acceptance criteria.
4. `docs/architecture/SYSTEM_ARCHITECTURE.md` — architecture and trust boundaries.
5. `docs/knowledge/CONTEXT_AND_MEMORY.md` — durable context and memory policy.
6. `docs/security/SECURITY_AND_PRIVACY.md` — threat model and privacy controls.
7. `docs/testing/QUALITY_GATES.md` — verification and release criteria.
8. `docs/adr/README.md` — accepted architecture decisions.

## Lifecycle
`Founder delegation → resolve one existing meeting → prepare scoped context → disclose AI / obtain consent → join → listen/transcribe → authorized reasoning → speak/respond → founder handover → leave → private report`

Every stage is separately testable. Critical failures fail closed.

## Local SIWC authorization prototype

The repository includes an experimental local OAuth client and text-only Responses adapter. After installing the project, use `quantum-ai auth login` to start OpenAI's official Sign in with ChatGPT OSS flow. Use `quantum-ai auth status` to inspect local connection metadata and `quantum-ai auth logout` to remove this app's local credentials. Logout does not remotely revoke the grant; manage that in ChatGPT settings. This has not yet been tested with the founder's Go account. Do not run it until reviewing `docs/integrations/CHATGPT_PLAN_USAGE.md`. It requests explicit plan-use permission and stores credentials in the OS credential store.


## Local foundation test (no meeting connection)

Requirements: Python 3.11 or newer. These commands install only the project's declared Python dependencies; they do not install Docker, Vexa, a speech engine, a model, or any paid service.

```bash
git clone https://github.com/Hugs-4-Bugs/Quantum-AI.git
cd Quantum-AI
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[reports]"
PYTHONPATH=src python -m unittest discover -s tests -v
quantum-ai --help
```

Optional report export usage is documented in `docs/REPORT_EXPORT.md`.

```bash
quantum-ai report export --input examples/meeting-report.example.json --format pdf --output ./meeting-report.pdf
```

The example is synthetic. DOCX/PDF export is local-only and never overwrites an existing file.

### Founder review of transcript evidence

Raw transcript text is conservatively stored as `participant_assertion`; Quantum-AI does not promote spoken wording into a fact, decision or commitment automatically. To correct one evidence row, use the exact `source_ref` shown in the private report JSON:

```bash
umask 077
mkdir -p "$HOME/.local/share/quantum-ai/reports/reviewed"
chmod 700 "$HOME/.local/share/quantum-ai/reports/reviewed"

quantum-ai report correct \
  --input "/path/to/private-source-report.json" \
  --output "$HOME/.local/share/quantum-ai/reports/reviewed/client-review.json" \
  --source-ref "transcript:REPLACE_WITH_EXACT_REFERENCE" \
  --kind request \
  --founder-note "Confirmed against the meeting notes." \
  --replacement "The client requested a proposal review."
```

The source JSON is not modified. The new JSON is created with owner-only permissions in an owner-only directory; an existing output is refused. Review the correction and report before any manual external sharing. Quantum-AI does not send or share the report.

For the local Vexa installation, set the actual loopback host port when it differs
from the upstream default, then run the full readiness check:

```bash
export QUANTUM_VEXA_BASE_URL="http://127.0.0.1:8056"
quantum-ai vexa doctor
```

The doctor authenticates against the local Vexa API and verifies the Vexa-to-local
STT Docker route. It does not join a meeting; the first finalized transcript is
verified only during a consented internal capture test.

The deterministic suite validates code contracts and mocked integrations. It does not prove a live Google Meet session, physical audio hardware, Meet loopback injection, speaker diarization, or authorized ChatGPT Go inference. The foreground `quantum-ai meeting capture` workflow is CAPTURE_ONLY: before the disclosure prompt, it verifies the local Vexa API authentication and the local Docker STT route; after the operator attests disclosure and consent, it requests one bot, waits for the first finalized transcript segment, stops capture and exports a private founder-review report. If no finalized segment arrives within the bounded startup timeout, it stops the bot and refuses to export an empty report. It does not speak, call a model, or respond to participants.

Optional macOS audio/TTS support is installed separately with `python -m pip install -e '.[audio]'`. Inspect devices with `quantum-ai audio devices`; local offline speech playback is available through `quantum-ai audio speak --text "I am Quantum-AI."`. This is local playback only, not Google Meet injection. See `docs/integrations/MACOS_AUDIO_AND_LOCAL_TTS.md`.

The capture CLI writes a local, hash-chained metadata-only audit ledger. See `docs/security/SECURITY_AND_PRIVACY.md`. Do not run `quantum-ai auth login` for client-meeting inference until the SIWC terms and Go-plan eligibility blockers in `docs/integrations/CHATGPT_PLAN_USAGE.md` are resolved in writing.

## Read-only Hostinger Mail and local audio route checks

The optional mail integration reads `contact@prabhat.online` through Hostinger
IMAPS using read-only `EXAMINE` and `BODY.PEEK`. It cannot send, reply, move,
delete or flag mail. Configure the mailbox and username (non-secret settings),
then store the password through the hidden prompt into the macOS Keychain:

```bash
export QUANTUM_MAIL_ADDRESS="contact@prabhat.online"
export QUANTUM_MAIL_IMAP_USERNAME="contact@prabhat.online"
quantum-ai mail auth-save
quantum-ai mail status
quantum-ai mail test --limit 1
quantum-ai mail brief --since 01-Dec-2026 --limit 25 --meeting-title "Client discovery"
unset QUANTUM_MAIL_ADDRESS QUANTUM_MAIL_IMAP_USERNAME
```

Do not export the password for normal operation or place it in `.env`. The
`QUANTUM_MAIL_IMAP_PASSWORD` process-environment override exists only for a
deliberate one-process diagnostic; read it with a hidden prompt and unset it
immediately afterward. The normal credential path reads the password from the
OS credential vault. Install `.[mail]` to enable optional local PDF/DOCX
extraction. No email body or attachment text is sent to a model or written to the
audit ledger. See `docs/integrations/HOSTINGER_MAIL_READ_ONLY.md`.

A virtual audio route candidate can be checked after the founder installs a
trusted loopback device:

```bash
quantum-ai audio devices
quantum-ai audio route-check --output-device OUTPUT_INDEX --meet-input-device INPUT_INDEX
quantum-ai audio speak --device OUTPUT_INDEX --text "Quantum-AI audio routing test."
```

This does not establish real Meet audibility; the second participant must confirm
audio in a consented test. Speaker IDs remain unknown unless explicitly mapped
through the speaker attribution registry. See
`docs/FOUNDER_SETUP_RUNBOOK.md` for Google, Hostinger, audio, Vexa and live-test
configuration.

## Release rule
No client deployment until all critical quality gates pass on the exact deployed configuration and the founder explicitly approves the pilot.


## Self-host Vexa with Docker (no Vexa subscription)

Vexa is Apache-2.0 licensed; running it yourself avoids Vexa hosted-service subscription charges. It does not remove your own compute, storage, bandwidth or electricity costs. **Do not configure Vexa-hosted transcription** if the requirement is ₹0 vendor usage: point `TRANSCRIPTION_SERVICE_URL` at a transcription service you operate and verify it before enabling transcription. See [`docs/integrations/VEXA_SELF_HOSTED_DOCKER.md`](docs/integrations/VEXA_SELF_HOSTED_DOCKER.md).

From the Quantum-AI repository root on your Mac, with Docker Desktop running:

```bash
chmod +x scripts/start-vexa-self-hosted.sh
./scripts/start-vexa-self-hosted.sh
```

The script clones the upstream Vexa repository outside this checkout and starts its prebuilt Docker Compose stack. It will not overwrite or update an existing Vexa checkout. The Vexa API key is shown once by Vexa; store it with `quantum-ai vexa configure-key` in the macOS credential vault. Keep the local gateway at `http://127.0.0.1:18056`.

Before any capture, run the read-only local transcription preflight:

```bash
quantum-ai vexa verify-local-stt
```

It checks the effective Vexa transcription URL, shared Docker network, DNS target and local STT `/health` response. The capture command repeats the check and fails closed if the route is not proven local and healthy. This does not prove that a live Meet bot receives/transcribes audio; run the upstream `make stt-smoke` test and a short, consented internal meeting.


## Email-driven dynamic meeting scheduling

Quantum-AI can discover per-client Google Meet invitations from the read-only Hostinger mailbox, store each calendar event separately, and require explicit founder approval before the local watcher starts capture. It does not use a fixed meeting URL. See [the meeting scheduler runbook](docs/integrations/EMAIL_DRIVEN_MEETING_SCHEDULER.md).

Quick commands:

```bash
quantum-ai meetings sync
quantum-ai meetings list
quantum-ai meetings approve <full-event-key>
quantum-ai meetings watch
```


## Local Calendar and dual-mailbox monitoring

The selected Google account is `mailtoprabhat72@gmail.com`; its Google Calendar is
the canonical meeting schedule and its Google Meet identity must be verified
before authenticated joining. Hostinger `contact@prabhat.online` remains the
primary client correspondence mailbox. Gmail on the selected Google account is
optional read-only context enrichment. Mail arrival never authorizes attendance. The founder may explicitly select one
complete mail-only invitation from Inbox/Sent (full timezone-aware start/end and
canonical Meet URL) or a Calendar occurrence in the Mac-local Attendance Queue.
The selected Google identity must be an organizer/attendee or have separately
verified meeting-space membership; otherwise the queue remains blocked. This is
a local intent record only and does not start Vexa.
Phone/cloud operation is deferred. See
[`docs/integrations/GOOGLE_CALENDAR_AND_DUAL_MAILBOX_MONITORING.md`](docs/integrations/GOOGLE_CALENDAR_AND_DUAL_MAILBOX_MONITORING.md)
and ADR-0023.


## Hourly Inbox/Sent monitoring and local dashboard

Quantum-AI can incrementally scan both Inbox and the server-identified Sent folder
of `contact@prabhat.online` in read-only mode, while Google Calendar for
`mailtoprabhat72@gmail.com` remains the canonical schedule. The first run
backfills existing UIDs in bounded batches; later runs process newer messages
using per-folder UIDVALIDITY cursors. Only message/attachment metadata is stored
in the mailbox index. Raw bodies and extracted attachment text remain transient.

Store the Hostinger IMAP credential in macOS Keychain:

```bash
quantum-ai mail auth-save
quantum-ai mail status
quantum-ai monitor once
quantum-ai dashboard
```

Install the Mac LaunchAgent for login + hourly monitoring after Google OAuth is
connected and the Hostinger password is stored:

```bash
sh scripts/install-quantum-ai-monitor-launch-agent.sh
```

The dashboard listens only on `127.0.0.1:8765`. Mail-only attendance choices create local intent records but always stay blocked: e-mail/ICS attendee or organizer fields cannot prove Google Meet admission. If the exact invitation is present in Calendar by iCalUID and occurrence time, use its Calendar queue entry where organizer ownership or `responseStatus=accepted` proves access; otherwise separately verified supported meeting-space membership is required. It displays Inbox/Sent
metadata and source messages on demand, mail-derived meeting proposals, Google
Calendar events, mailbox backlog and system readiness. It can record or revoke
an explicit attendance intent for one Calendar occurrence or one complete
mail-only invitation; it never starts a bot from this action. The current
meeting runtime is CAPTURE_ONLY; no participant-facing speech or automatic
email sending is enabled. See
[`docs/integrations/HOURLY_MAIL_MONITORING_AND_MEETING_DASHBOARD.md`](docs/integrations/HOURLY_MAIL_MONITORING_AND_MEETING_DASHBOARD.md)
and ADR-0024.


Authenticated Vexa joining is still a release blocker. Vexa v0.12.28 requires
a provisioned browser session and S3-backed userdata settings in its authenticated
capture path. Its current browser source also contains anti-detection/fingerprint
spoofing behavior, which must be removed before company use. See
[`ADR-0025`](docs/adr/ADR-0025-authenticated-vexa-join-compliance-gate.md).
Do not enable authenticated join or use the client pilot until this gate passes.


## Dashboard integration setup

Open the local dashboard and select **Integrations**. Enter the Hostinger mailbox address, IMAP username and mailbox-specific password to save the credential in macOS Keychain and immediately test read-only Inbox/Sent synchronization. Enter the approved Google OAuth Desktop Client ID/secret to start the browser consent flow; after verifying mailtoprabhat72@gmail.com and the required read-only scopes, the app stores OAuth credentials in Keychain and performs Calendar sync.

Secrets are never written to .env, echoed to the browser or logged. Use environment variables only for non-secret runtime overrides (or one-process diagnostics). The UI reports connection/authentication/sync status separately; a saved credential is not considered a successful integration until the actual connector test passes. Gmail message-content sync remains disabled in this phase. Disconnect removes the local app credential but does not revoke Google's remote grant.
