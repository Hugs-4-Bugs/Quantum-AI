# Founder Mac local setup

This procedure applies to the existing checkout at `$HOME/Downloads/Quantum-AI`.
It does not replace the checkout, delete caches/reports, install Docker, or touch
existing Vexa containers, volumes, databases, browser profiles or model assets.

## Why the previous commands failed

- `python` is not a guaranteed macOS shell command. Use the virtualenv's
  `.venv/bin/python` explicitly or `python3`.
- `quantum-ai` is a console script generated only after installing this project.
  Pulling source code does not install it.
- The LaunchAgent installer now finds the current checkout's
  `.venv/bin/quantum-ai` even when `.venv` is not activated.

## 1. Verify checkout and local disk

```bash
cd "$HOME/Downloads/Quantum-AI"
git status --short --branch
git log -1 --oneline
df -h .
command -v python3 || true
python3 --version
```

Do not delete the generated `meeting-report.docx`, `meeting-report.pdf`,
`scripts/__pycache__`, `src/quantum_ai/__pycache__`, or
`src/quantum_ai.egg-info` to fix PATH. They do not provide the missing CLI,
but they are not a reason to risk local data. Keep the modified
`scripts/start-vexa-self-hosted.sh` untouched.

## 2. Bootstrap the Python environment

```bash
bash scripts/bootstrap-macos.sh
source .venv/bin/activate
python --version
command -v quantum-ai
quantum-ai --help
```

The bootstrap requires Python 3.11+ and at least 1 GiB free disk for the
Python environment. It creates `.venv` only when absent, refuses to replace an
incomplete existing virtualenv, and installs only the project plus its declared
`reports` and `mail` extras. It does not provision Docker, Vexa, Whisper, audio
drivers, model assets or paid services; the 1 GiB check is not a Docker/storage
capacity check and does not establish Vexa readiness.

The explicit non-activation alternative is:

```bash
.venv/bin/python -m quantum_ai.cli --help
.venv/bin/quantum-ai --help
```

## 3. Run local validation

```bash
.venv/bin/python -m unittest discover -s tests -v
git diff --check
```

Use the command exit codes as the result. Do not proceed to account setup if
the test suite fails.

## 4. Hostinger Keychain setup

Only after tests pass:

```bash
quantum-ai mail auth-save
quantum-ai mail status
quantum-ai mail test --limit 1
```

The password is entered through the hidden prompt and stored in macOS Keychain.
Do not paste it in a command line, persistent environment file, chat or GitHub.

## 5. Google Calendar

If the approved OAuth Desktop client is not already stored, export its values
in the current terminal just for the one-time login:

```bash
export QUANTUM_GOOGLE_CLIENT_ID="YOUR_DESKTOP_CLIENT_ID"
export QUANTUM_GOOGLE_CLIENT_SECRET="YOUR_DESKTOP_CLIENT_SECRET"
quantum-ai google auth-login
unset QUANTUM_GOOGLE_CLIENT_ID QUANTUM_GOOGLE_CLIENT_SECRET
quantum-ai google calendar-sync
```

Calendar sync is read-only. Do not create or invite a test meeting as a shortcut.
The approved Google identity must match the identity recorded in the project
requirements. If the OAuth account is not that exact identity, stop.

All-day events whose date-only event data omits a timezone are not classified
for scheduling or attendance by default. To classify those dates, set
`QUANTUM_CALENDAR_TIMEZONE` to the exact IANA timezone configured on the
primary Google Calendar (for example, `Asia/Kolkata`) in the process environment
before starting Quantum-AI. The application does not guess UTC or widen OAuth
scopes to infer this setting. Without an event timezone or this explicit setting,
the event remains `timezone_unknown` and is not offered for delegation.

## 6. First mailbox/calendar reconciliation

```bash
quantum-ai monitor once
quantum-ai dashboard
```

Open `http://127.0.0.1:8765`. Verify Inbox, Sent, Google Calendar freshness,
backlog, source provenance, timezone and event matching. Mail does not authorize
meeting attendance. The dashboard is local/loopback only.

Stop the dashboard with Ctrl-C.

## 7. Install hourly monitoring only after the manual check succeeds

```bash
sh scripts/install-quantum-ai-monitor-launch-agent.sh
launchctl list | grep com.paragonel.quantum-ai
```

The installer will refuse to overwrite an existing Quantum-AI plist. Review
existing LaunchAgents rather than deleting/replacing them blindly. Monitor runs
at login and every 60 minutes while awake; the dashboard service binds loopback.

To inspect service logs:

```bash
tail -n 100 "$HOME/Library/Logs/Quantum-AI/monitor.err.log"
tail -n 100 "$HOME/Library/Logs/Quantum-AI/dashboard.err.log"
```

## 8. Meeting acceptance boundary

Do not run the old Vexa authenticated profile provisioner or attempt Google
browser workarounds. Google's automated-browser rejection is a hard stop.
Phase 3/4 meeting acceptance requires a supported, non-evasive authenticated
identity path, an exact existing founder-delegated Calendar occurrence,
platform permission, explicit disclosure and every participant's consent.

ChatGPT Go is not an inference entitlement by itself. Participant-triggered
reasoning and speech remain blocked under the accepted project policy. Current
release stays CAPTURE_ONLY and silent.

The post-meeting Google Meet transcript artifact importer is a separate
organizer-scoped read-only route. It can be used only when the authorized account
is an organizer, the exact delegated Calendar event is freshly revalidated, the
required consent exists and Google has generated an artifact. Invitee-only
conference discovery is not guaranteed.

## 9. Release decision

A successful local unit suite and working mailbox/dashboard are not a client
pilot approval. Keep the pilot blocked until all live delegation, consent,
transcript, leave, audio, privacy, deletion, cost and founder-signoff gates pass.
