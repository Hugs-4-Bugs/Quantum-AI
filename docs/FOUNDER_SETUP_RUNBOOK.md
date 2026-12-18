# Founder setup and live acceptance runbook

> **2026-12-17 release correction — authenticated Vexa provisioning and live bot joining are BLOCKED.** Google's sign-in rejected the automated Chromium browser as insecure. Do not run the profile provisioner, continue the old Compose live-join sequence, or attempt browser/security workarounds. The Meet REST post-meeting transcript-artifact importer is IMPLEMENTED and has passed Foundation validation #747 (397 tests) and Vexa validation #311 on exact PR #103 head `2090d1d7a7a7cfc10e46f5893cc496e723471246`. It remains pending live Google API / founder-Mac acceptance and is not live capture. See docs/integrations/GOOGLE_MEET_TRANSCRIPT_ARTIFACT_IMPORT.md. Google conference-record discovery is organizer-limited. This runbook's Vexa provisioning and live-meeting sections below are historical acceptance context only until a supported, non-evasive route is independently approved and tested.

This is the manual configuration checklist for Quantum-AI. It deliberately keeps
all secret values on the Mac and does not install drivers, containers or models
without the founder's explicit action.

## 0. Safe baseline

From a fresh checkout:

```bash
git clone https://github.com/Hugs-4-Bugs/Quantum-AI.git
cd Quantum-AI
git switch main
git pull --ff-only
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[reports,audio,mail]'
PYTHONPATH=src python -m unittest discover -s tests -v
quantum-ai --help
```

Use the repository PR branch after it is merged or checked out by exact branch
name. Do not run a client meeting until all local tests pass.

## 1. Hostinger Mail — read-only

Official Hostinger settings:
https://www.hostinger.com/support/1575756-how-to-get-email-account-configuration-details-for-hostinger-email/

1. Open https://hpanel.hostinger.com/.
2. Select **Emails → Manage** for `prabhat.online`.
3. Open **Connect Apps & Devices** and confirm IMAP host `imap.hostinger.com`,
   SSL/TLS, port `993`.
4. Use mailbox username `contact@prabhat.online` and that mailbox's password.
   This is the mailbox credential, not the Hostinger hPanel login.
5. In the Mac terminal, store the mailbox-specific password in Keychain using the hidden prompt. Do not put it in shell history, a persistent environment file, chat or GitHub:

```bash
export QUANTUM_MAIL_ADDRESS="contact@prabhat.online"
export QUANTUM_MAIL_IMAP_USERNAME="contact@prabhat.online"
quantum-ai mail auth-save
quantum-ai mail status
quantum-ai mail test --limit 1
quantum-ai monitor once
```

The one-process environment-variable diagnostic remains available only when necessary; unset it immediately after use:

```bash
read -s QUANTUM_MAIL_IMAP_PASSWORD
export QUANTUM_MAIL_IMAP_PASSWORD
quantum-ai mail test --limit 1
unset QUANTUM_MAIL_IMAP_PASSWORD
```

The adapter uses IMAP EXAMINE and BODY.PEEK. It has no send/reply/delete/move/
flag API. The brief prints sender, subject, date, attachment names and extraction
status, not message bodies. PDF/DOCX extraction is local and optional.

## 2. Google OAuth Desktop client and dashboard vault

Google Cloud Console:
https://console.cloud.google.com/

Meet API:
https://console.cloud.google.com/apis/library/meet.googleapis.com

Credentials:
https://console.cloud.google.com/apis/credentials

1. Create/select the dedicated Google Cloud project, enable Google Meet REST API and Google Calendar API, configure the OAuth consent screen and add `mailtoprabhat72@gmail.com` as a test user if the application is in Testing.
2. Create **OAuth client ID → Desktop app**.
3. In the same terminal where Quantum-AI is installed, export the Desktop client values and complete the approved login:

```bash
export QUANTUM_GOOGLE_CLIENT_ID="YOUR_DESKTOP_CLIENT_ID"
export QUANTUM_GOOGLE_CLIENT_SECRET="YOUR_DESKTOP_CLIENT_SECRET"
quantum-ai google auth-login
quantum-ai google calendar-sync
unset QUANTUM_GOOGLE_CLIENT_ID QUANTUM_GOOGLE_CLIENT_SECRET
```

4. Complete the browser consent flow signed in as `mailtoprabhat72@gmail.com`. Grant the requested read-only identity, Calendar and Meet permissions. The application verifies the stable Google identity and exact approved email before storing credentials in macOS Keychain.
5. Start/restart the dashboard from the same installed Quantum-AI environment. It reads the stored Keychain authorization; it does not need the Desktop client ID/secret in every dashboard shell. If the vault is empty or the stored identity is invalid/mismatched, Calendar refresh remains blocked until the approved account is reconnected.

OAuth client ID/secret are only for the initial authorized desktop flow and are not API keys. Never paste them into GitHub, chat, source code or screenshots. Gmail monitoring is not enabled in this phase.

Google Meet API documentation:
https://developers.google.com/workspace/meet/api/guides/overview

## 3. Meeting admission — host must remain in control

Google waiting-room help:
https://support.google.com/meet/answer/16523457?hl=en

1. The meeting organizer creates/opens the existing meeting in Google Calendar.
2. Configure the waiting room/meeting access option if available to the account.
3. Join as the actual organizer/host.
4. Keep the waiting-room queue visible and manually admit or deny each participant.
5. Do not let Quantum-AI claim it admitted anyone; the current Meet adapter does
   not expose a supported lobby Admit API.
6. Admission is not recording consent. Quantum-AI must disclose its AI identity
   and obtain separate consent before capture.

Host access guide:
https://support.google.com/a/users/answer/11989526?hl=en

## 4. Authenticated Vexa Compose — BLOCKED by Google browser rejection; historical notes only

**Do not use the old Lite/guest instructions for authenticated joining.** Vexa v0.12.28 documents authenticated browser profiles on the Compose surface, not Lite. PR #62 merged the Compose storage gate, same-browser Google identity provisioner, transparent-browser patch and authenticated-only Quantum-AI bot request path into `main` as `8b47f76f3a8cb364c0f5b29126ac143b83e048e6`. Post-merge Foundation and Vexa CI passed on that exact commit. The live Google Meet flow remains unverified.

Blueprint: docs/blueprints/AUTHENTICATED_VEXA_RUNTIME.md.
GitHub work: #58 (Compose storage/provisioning), #59 (transparent browser), #60 (Google identity binding), #61 (Quantum-AI integration). Founder acceptance remains #27.

The only safe preparation command is:

```bash
chmod +x scripts/prepare-vexa-authenticated-compose.sh
./scripts/prepare-vexa-authenticated-compose.sh
```

It prepares a separate pinned v0.12.28 checkout at ~/.local/share/quantum-ai/vexa-compose-v0.12.28. It does not start Docker, create .env, generate credentials, modify the existing Lite stack, touch the existing Whisper container or migrate volumes.

Do not run upstream make all or make login until the founder has configured the separate Compose .env with BOT_AUTHENTICATED=true, a dedicated userdata prefix, distinct BOT_S3 credentials and strong root/admin secrets. Start only the storage service and storage-init first; then run the read-only storage preflight. Do not reuse Lite credentials or migrate/delete existing Lite volumes.

**BLOCKED — DO NOT RUN:** `scripts/provision-vexa-authenticated-profile.py`. The founder's actual Google sign-in attempt in automated Chromium was rejected as insecure. Storage preflight passing does not override this platform rejection. The following provisioner description is historical implementation context only. It runs only after the storage-only preflight passes. It performs Google OIDC in the exact Vexa provisioning browser context, verifies email + stable subject against the existing Keychain OAuth identity, signs an identity receipt with a Keychain-held HMAC key, and uploads the receipt alongside the browser profile. Vexa's patched bot startup then checks the restored receipt and the visible Google account email before joining. The S3 receipt is independently revalidated by the Quantum-AI authenticated preflight. The implementation has passing upstream patch/build CI but still requires a live Mac identity test; a separate OAuth login, display name or Vexa /auth/me alone is not sufficient.


The pinned Vexa browser contains stealth/fingerprint spoofing, fake-media and humanized-input behavior. Issue #59 removes those behaviors and uses ordinary Playwright interactions only. If Google rejects ordinary automation, stop; do not restore evasion.

The read-only command is `quantum-ai vexa compose-stt-preflight --vexa-dir "$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"`. It verifies the pinned source, local Whisper endpoint, patched runtime image selection, explicit `DOCKER_EXTRA_NETWORK` setting and Whisper membership in that network. It does not itself prove live bot connectivity. The patched runtime preserves `DOCKER_NETWORK` as the primary Vexa control-plane network and attaches each new bot to `DOCKER_EXTRA_NETWORK` before start. After the authenticated runtime image has been built and the existing Whisper container is attached to the dedicated STT network, run `bash scripts/test-vexa-docker-backend-live-network.sh` to launch a uniquely named, temporary workload through that actual DockerBackend and request the existing Whisper `/health` endpoint. The script removes only its own temporary workload; it does not restart/recreate Compose services or alter existing volumes or networks. This proves spawned-container DNS/network/HTTP health reachability, not transcription quality, meeting audio delivery or Google Meet acceptance.

The current Whisper container remains attached to its original `vexa-lite-net` network. Do not attach it to the Vexa control-plane network and do not use `vexa-lite-net` as the production bot STT network. Configure `DOCKER_EXTRA_NETWORK=quantum-ai-stt` in the Vexa Compose `.env`; create that dedicated bridge explicitly with `docker network create quantum-ai-stt`; then attach only the existing Whisper container to it using the reversible helper below. The helper verifies that the original `vexa-lite-net` attachment remains and refuses non-dedicated network names. It never creates networks, restarts/recreates Whisper or touches volumes.

After `DOCKER_EXTRA_NETWORK` is set in the Compose `.env` and the authenticated Compose runtime is provisioned, run:

```bash
docker network create quantum-ai-stt
QUANTUM_APPROVE_STT_NETWORK_CONNECT=YES bash scripts/manage-vexa-whisper-network.sh
quantum-ai vexa compose-stt-preflight --vexa-dir "$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"
bash scripts/test-vexa-docker-backend-live-network.sh
```

The final command creates one disposable Python workload via the built runtime image, verifies that it retains both Docker networks, requests the real `vexa-lite-whisper:8000/health` endpoint and deletes only that uniquely named test workload. It does not run model transcription or start/restart Vexa services. A successful result closes the founder-side spawned-container network/health gate; live meeting audio/transcript acceptance remains separate.

Rollback is explicit and reversible:

```bash
QUANTUM_APPROVE_STT_NETWORK_DISCONNECT=YES bash scripts/manage-vexa-whisper-network.sh --rollback
```

The actual attachment and spawned-bot health proof still require the founder's Mac. Do not run the helper until the dedicated network exists and the Compose `.env` points to it.

Historical only — do not execute this live-capture sequence under the current Google rejection. After a supported route is independently approved and the profile is legitimately provisioned, the following would apply:

```bash
quantum-ai vexa authenticated-preflight --vexa-dir "$HOME/.local/share/quantum-ai/vexa-compose-v0.12.28"
```

This checks Compose configuration, successful storage-init prefix proof, required running services, and the signed S3 identity receipt against the current Keychain Google OAuth identity. It does not prove that Google admits the bot or that a live transcript arrives.

The old quantum-ai vexa doctor command verifies the current local Vexa API key and existing Lite-to-Whisper route only. It is not evidence of authenticated Google joining. The capture runner now sends POST /bots only after the authenticated Compose, signed identity receipt, API-key, local Whisper, delegation, disclosure and consent gates pass. No live meeting test is authorized until the founder completes local Compose, storage, identity and Whisper acceptance; then run one short, pre-existing internal meeting with AI disclosure, explicit participant consent and manual host admission.

## 5. Virtual audio loopback — optional driver, manual installation

BlackHole official project:
https://github.com/ExistentialAudio/BlackHole

Official installation page:
https://existential.audio/blackhole/

1. Review the project's license and install instructions.
2. Install the 2-channel build only if you accept the driver and its permissions.
3. Restart macOS if the installer requests it.
4. Open **Audio MIDI Setup** and confirm BlackHole 2ch appears as an input/output
   device.
5. Run `quantum-ai audio devices` and note the device indexes.
6. Set Quantum-AI's playback output to BlackHole 2ch and Google Meet's microphone
   input to BlackHole 2ch. Keep your physical microphone selected as Quantum-AI's
   input if the duplex host is used.
7. Validate the candidate pair:

```bash
quantum-ai audio route-check --output-device OUTPUT_INDEX --meet-input-device INPUT_INDEX
```

8. This check proves only that a device is exposed in both directions. It does
   not prove the Meet tab is receiving audio. Test with a consenting second
   participant and confirm audibility, no echo, interruption and stop behavior.
9. Do not install third-party audio drivers from unofficial mirrors.

## 6. Speaker attribution

1. Vexa may return speaker cluster IDs. Those are not verified human identities.
2. In a real consenting test meeting, confirm which speaker cluster belongs to
   which authenticated Google participant using a separate live confirmation.
3. Only then use the speaker attribution registry to create an explicit mapping.
4. If the source is mixed audio, speaker mapping is ambiguous, or no confirmation
   exists, leave the speaker as **Unverified speaker**.
5. Never map from display name, email text, voice similarity or guessed employer.

## 7. Conversational AI — currently blocked

OpenAI SIWC Terms:
https://openai.com/policies/sign-in-with-chatgpt-terms/

Official developer guide:
https://developers.openai.com/siwc/quickstart

The terms state that requests to the authenticated user's plan must originate
from that user's activity/expressly authorized automation and that another
user's activity must not trigger requests to the authenticated user's account.
A participant speaking in a client meeting is another user's activity.
Therefore Quantum-AI must not call the founder's Go plan in response to a client
participant's utterance. Do not try batching, proxying, relabeling, another model
or API billing as a workaround. The meeting runtime stays capture-only and
speech-disabled until a separately compliant provider/authorization path exists.

The founder may review the transcript and manually invoke their own assistant
workflow outside the participant-triggered meeting runtime. That does not
authorize autonomous meeting responses.

## 8. Real meeting acceptance — schedule by founder

Use a short internal test with consenting participants, not a client meeting:

- Google OAuth and active conference discovery succeed.
- Manual host admission is exercised.
- AI disclosure is delivered before capture.
- Every participant explicitly consents; one refusal/withdrawal stops capture.
- Vexa joins only the delegated meeting and transcript segments are finalized,
  deduplicated and attributed as unknown unless explicitly confirmed.
- Audio is audible only through the configured route; check echo and interruption.
- Founder arrival stops AI speech and transfers control; AI does not resume until
  founder explicitly returns control.
- Meeting termination stops Vexa, clears in-memory evidence on withdrawal and
  creates a private founder-reviewed report.
- Verify CPU, memory, disk, network egress, audit integrity and cleanup.
- Do not send emails, schedule follow-ups or make commitments automatically.

## 9. Evidence to capture for sign-off

Record the exact commit, test command/output, macOS version, device names,
Vexa release, Google account used, consent test outcomes, latency/echo results,
resource use, report path/permissions and any failure. Redact email content,
tokens, meeting IDs and participant personal data before sharing logs.


## 7. Hostinger Inbox/Sent monitor and local dashboard

The current monitor uses Hostinger IMAPS for `contact@prabhat.online`.
It discovers the Sent folder using IMAP special-use metadata where provided,
and otherwise uses conservative folder-name fallback. It never mutates mail.

1. Complete the existing Hostinger IMAP configuration above.
2. Activate the Quantum-AI virtual environment and save the mailbox password in macOS Keychain:

```bash
quantum-ai mail auth-save
quantum-ai mail status
```

3. Ensure the selected Google account is connected using `quantum-ai google auth-login` while signed in as `mailtoprabhat72@gmail.com`. Reconnect if the prior Keychain record does not contain the verified identity/client configuration fields.
4. Run one initial scan:

```bash
quantum-ai monitor once
```

5. Open the dashboard:

```bash
quantum-ai dashboard
```

Open `http://127.0.0.1:8765` on the Mac. The dashboard is loopback-only; the Attendance Queue only records/revokes local intent and does not start a bot. Stop it with Ctrl-C.
6. After confirming both mailbox folders are discovered and Google Calendar sync succeeds, install the hourly LaunchAgent:

```bash
sh scripts/install-quantum-ai-monitor-launch-agent.sh
```

The LaunchAgent runs once at login and every 60 minutes while the Mac is awake.
Logs are written to `~/Library/Logs/Quantum-AI/`. First-run backfill can take
multiple batches; the dashboard shows whether a backlog remains. If the Mac
sleeps or is shut down, monitoring pauses and catches up at the next run.
7. The dashboard's Attendance Queue can record a local, per-event instruction using one of the two modes:
`WITH_FOUNDER` and `ON_BEHALF`. The founder may select a confirmed Calendar
meeting or explicitly select a complete mail-only invitation with a timezone-aware
start/end and canonical Meet URL. Mail-only selection records intent but always
remains `queued_blocked_access`: ICS/header attendee names cannot prove Meet access.
If the exact iCalUID and occurrence match Calendar, select that Calendar entry,
where organizer ownership or `responseStatus=accepted` proves access. Otherwise
separately verified supported meeting-space membership is required. No invite is
sent automatically. These controls do not start a Vexa bot. Actual automatic attendance is not enabled until the
authenticated Vexa profile, account binding, host access, disclosure, consent and
live capture gates are verified. Both modes remain CAPTURE_ONLY with speech off.


## Client demo runbook
See CLIENT_DEMO_RUNBOOK.md for the current safe capture-only demo sequence, exact CLI commands, roster confirmation flow, report download and explicit feature boundaries.


### Audio device capability diagnostics

Run the enumeration-only diagnostics before a consenting hardware test:

```bash
quantum-ai audio devices
quantum-ai audio devices --json
quantum-ai audio route-check --output-device OUTPUT_INDEX --meet-input-device INPUT_INDEX --json
```

These commands inspect PortAudio device metadata only; they do not open the microphone, play sound, change system routing, or prove that Google Meet receives audio. The actual audibility, echo, latency and interruption test with a second consenting participant remains mandatory.


## 10. Release-gate honesty — do not skip

The repository provides implementation and deterministic tests, not proof of live account/device acceptance. The remaining gates are not completed by pulling code.

- **Voice identity:** Vexa's speaker field is a diarization cluster. The terminal can request founder confirmation only for an authenticated signed-in identity that matches the exact approved Google subject. This is not recognition of client speakers. Leave all client voices unverified unless an independently authenticated correlation source is available and has been acceptance-tested.
- **Conversation:** CAPTURE_ONLY cannot speak or call the model. Do not change delegation to FULL_DELEGATION or build participant-triggered model calls under the current Go plan-use restriction. No fallback provider/model, proxy or paid API is allowed under the existing operating contract.
- **Authenticated Google profile:** complete the storage-init and prefix isolation proof, same-context profile login, signed OIDC receipt, generation pin, restore/write-back and per-join revalidation on this Mac. Never upload credentials, tokens, profile or browser files as evidence.
- **Live meeting:** use only a short pre-existing internal meeting. All participants must hear the AI/transcription disclosure and explicitly consent; the actual host must admit manually. Require finalized transcript evidence, confirmed remote bot leave and a private non-empty report.
- **Audio:** device enumeration and route-check only inspect metadata. With a consenting second participant, confirm remote audibility, no unacceptable echo, measured latency, barge-in/stop behavior and device-loss handling. Do not activate meeting speech; the audio test is a local routing diagnostic only.

The client demo remains a controlled CAPTURE_ONLY transcript/report workflow. Do not describe it as an autonomous voice representative.


### Local loopback round-trip test (diagnostic only)

Once BlackHole is already installed and manually selected, use:

```bash
quantum-ai audio devices --json
quantum-ai audio route-check --output-device OUTPUT_INDEX --meet-input-device INPUT_INDEX
quantum-ai audio loopback-test --output-device OUTPUT_INDEX --input-device INPUT_INDEX --seconds 2
```

This opens the selected virtual input/output, emits a low-amplitude local test tone and checks that samples return with a measurable signal. It does not alter macOS or Meet routing, does not install the driver, and does not prove Google Meet or a remote participant receives audio. Confirm Meet audibility separately with a consenting second participant.

 
## CI evidence — Docker runtime image and spawned STT network path (2026-12-15)
The implementation is validated in GitHub Actions on PR #96 exact head `52dcfbfb86950886586b2657fd03560644c9e525`:
- Foundation run #686 passed 367 deterministic tests.
- Dedicated Vexa authenticated Compose run #239 passed. It built and inspected the patched bot worker and runtime images, then exercised the patched DockerBackend with a disposable spawned workload. The workload retained the primary Vexa network, joined the extra STT network before start, and received HTTP success from a disposable local-STT health endpoint.
- This is not proof of the founder Mac's actual `vexa-lite-whisper` attachment, Whisper model transcription, Google Meet admission or live audio. Run the founder-side command sequence above only after the dedicated network and Compose configuration are explicitly set up. Preserve the existing `vexa-lite-net`, containers and volumes.

## One-command local acceptance report

After installing the current code and activating `.venv`, run:

```bash
quantum-ai acceptance preflight
```

This read-only command checks authenticated Compose/Google identity, the configured Whisper network and local audio-device enumeration. It separately reports the live gates that remain unproven: spawned-bot-to-Whisper connectivity, live Meet admission, finalized transcript and private report, and two-person Meet audio acceptance. It does not print credentials, start containers, change networks or open audio streams. A non-zero exit means at least one required gate is still blocked or pending; it does not attempt automatic repair.

The command's exit code 0 means local CAPTURE_ONLY preflight checks are configured and the operator may proceed to the separately governed internal acceptance attempt. It does not mark production/client release ready; JSON always reports `release_ready=false` and `release_status=PENDING_LIVE_ACCEPTANCE` until manual live evidence and founder sign-off are recorded.


## Dashboard-first integration setup (2026-12-18)

Run quantum-ai dashboard on the founder Mac and open the Integrations tab. Add the selected Hostinger mailbox and its dedicated IMAP password; the dashboard stores it in macOS Keychain and performs a read-only Inbox/Sent connection test and bounded backfill. Enter the approved Google OAuth Desktop Client ID/secret to launch the PKCE browser consent flow; verify the displayed account is mailtoprabhat72@gmail.com, then confirm that Calendar read-only sync succeeds.

Do not paste passwords, client secrets or OAuth tokens into .env, source files, shell command arguments or GitHub. The app's connection status API returns only non-secret metadata. A successful form submission means the credential was stored and a test was started; it does not mean a provider is connected until the live connector test finishes successfully. Disconnect removes only the local Keychain credential and does not revoke Google's remote consent.
