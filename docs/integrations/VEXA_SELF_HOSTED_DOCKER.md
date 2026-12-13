# Vexa self-hosted Docker setup (Quantum-AI)

## Cost boundary — read before starting

Vexa's open-source code is Apache-2.0 and has no Vexa licence/subscription fee when self-hosted. Running it on this Mac also avoids renting a VPS. It does **not** make compute free: electricity, storage, bandwidth, and any separately hosted machine are your responsibility.

The Vexa Docker quickstart can use Vexa's hosted transcription when a hosted transcription token is configured. That is not acceptable under this project's ₹0 policy. For zero vendor usage charges:
- Do not create/use a hosted Vexa transcription token.
- Configure `TRANSCRIPTION_SERVICE_URL` to a transcription service you operate yourself.
- Do not enable paid cloud STT, paid GPU instances, hosted model endpoints, or automatic top-ups.
- If local STT is not available or cannot keep up, stop and report the blocker; do not silently fall back to hosted transcription.

Official references:
- [Vexa self-host overview and Docker Compose quickstart](https://vexa.ai/self-host)
- [Vexa source and current deployment notes](https://github.com/Vexa-ai/vexa)
- [Vexa API documentation](https://docs.vexa.ai/)

## Mac setup

The script below clones Vexa into `~/.local/share/quantum-ai/vexa` (outside this repository) and runs the upstream `make all` command. It does not delete existing data, pull updates into an existing checkout, or configure hosted credentials.

1. Install Docker Desktop for Mac and start it: https://www.docker.com/products/docker-desktop/
2. Ensure Git and Make are available (on macOS, `xcode-select --install` provides the command-line tools).
3. From the Quantum-AI repository root:

```bash
chmod +x scripts/start-vexa-self-hosted.sh
./scripts/start-vexa-self-hosted.sh
```

4. The upstream script prints the API gateway URL and a one-time API key. The expected local gateway is normally `http://127.0.0.1:18056`. Keep the key private.
5. In another terminal, from the Quantum-AI repository:

```bash
source .venv/bin/activate
quantum-ai vexa configure-key
```

Paste the key into the hidden prompt. It is saved in the macOS credential vault, not in a file or shell history.

If your gateway is published on a non-default loopback port, set the exact local URL in the shell that will run Quantum-AI. For example, when Docker maps the gateway to host port 8056:

```bash
export QUANTUM_VEXA_BASE_URL="http://127.0.0.1:8056"
```

Before a meeting, run the read-only STT route preflight:

```bash
quantum-ai vexa verify-local-stt
```

It verifies the effective Vexa transcription URL, common Docker network, DNS resolution to the configured STT container and HTTP 200 from its local health endpoint. The capture command repeats this check and fails closed if any check fails. It does not prove that a live Vexa bot produces transcript segments in Google Meet; that remains a separate internal acceptance test.

6. Verify the local API is reachable before trying a meeting:

```bash
curl --fail --silent --show-error http://127.0.0.1:18056/health
```

The exact health route can vary by Vexa release; if this returns 404, use the endpoint/health check documented by the checked-out Vexa version. Do not paste the API key into a shared terminal recording or chat.

## Transcription is a separate deployment step

The bot/API stack and speech-to-text (STT) are separate components. Vexa's current self-host documentation explicitly says the quickstart may send audio to Vexa-hosted transcription unless you point `TRANSCRIPTION_SERVICE_URL` at your own transcription unit. Therefore:
- Keep transcription disabled until a self-hosted STT endpoint is configured and verified.
- Configure the Vexa `.env` using the variable names documented by the exact Vexa revision you checked out. The documented variable is `TRANSCRIPTION_SERVICE_URL`; any token must belong only to your own STT service.
- Confirm the STT service is running on infrastructure you control, and that Vexa's container can reach it.
- Test with a consenting, non-client meeting first. Verify transcript segments arrive and inspect logs/network egress to ensure no hosted STT is used.

The MacBook Air previously reported for this project has 8 GB RAM and limited free disk. Do not assume it can run the full Vexa stack plus real-time STT reliably. Start with the upstream prebuilt images (`make all`); do not use the contributor build target (`make dev`) on this machine. Check Docker Desktop memory/disk usage before enabling a local STT model. A CPU transcription service may be slow; performance must be measured, not assumed.

## Google Meet guest-entry compatibility patch (Vexa v0.12.28)

The pinned Lite image can reach the Google Meet pre-join page but the
anonymous join flow waits for the guest name field before clicking **Continue
as guest**. On this signed-out landing page, that field does not exist until
the guest option is selected. Quantum-AI carries a small, version-pinned
overlay that adds this transition without changing the Vexa API or capture
pipeline.

The overlay selects only the explicit **Continue as guest** control; it never
substitutes **Sign in with Google**. It preserves the older layout where the
name field is already visible, uses the existing humanized click path, captures
a diagnostic screenshot after the guest transition, and adds deterministic
tests for direct-name, guest-selection, and sign-in-only layouts. CI applies
the overlay to Vexa v0.12.28 and runs the join test suite plus TypeScript build.

Build the patched image in an isolated Vexa checkout:

    ./scripts/build-vexa-lite-guest-entry.sh

The helper creates a separate checkout under
~/.local/share/quantum-ai/vexa-guest-entry-v0.12.28 by default. It does not
edit the existing Vexa checkout, replace the running vexa-lite container, or
remove/modify database and storage volumes. When it finds the existing Vexa
checkout's .env (default ~/.local/share/quantum-ai/vexa/.env), it copies it
with owner-only permissions into the isolated build checkout. Set
QUANTUM_VEXA_SOURCE_DIR if your current Vexa checkout is elsewhere.

The build creates the local image **vexa-lite:quantum-ai-guest-entry**; it does
not activate it automatically. After reviewing the copied .env and confirming
that the existing sidecars use the default names vexa-lite-postgres and
vexa-lite-storage, activate from the isolated checkout with:

    TAG=quantum-ai-guest-entry make -C "$HOME/.local/share/quantum-ai/vexa-guest-entry-v0.12.28/deploy/lite" up

Activation replaces the vexa-lite application container but is designed to
reuse the existing named Postgres and storage sidecars/volumes. Do not run
make down, docker volume prune, or delete any Vexa volumes as part of this
change. If your install uses custom container names, ports, or volumes,
reconcile those settings before activation rather than using the default
command blindly.

## Connect Quantum-AI

Quantum-AI's capture adapter intentionally accepts only loopback HTTP endpoints. This is suitable for the local Docker gateway and prevents API keys being sent to arbitrary remote hosts. Default:

```bash
export QUANTUM_VEXA_BASE_URL="http://127.0.0.1:18056"
```

Then configure the key with `quantum-ai vexa configure-key`. The capture workflow remains **CAPTURE_ONLY**: it does not speak, invoke an LLM, or answer participants. It also requires the operator to disclose the AI and obtain participant consent.

Do not run `quantum-ai meeting capture` until all of the following are verified:
- Vexa Docker services are healthy.
- A self-hosted STT service is configured (or capture is explicitly run with transcription disabled for a bot-only smoke test; no transcript/report should be claimed).
- No hosted Vexa/STT token is configured.
- The meeting is founder-authorized and every required participant has consented.
- Host admits the bot manually where required.

## Lifecycle commands

Run these from the upstream Vexa checkout:

```bash
docker compose ps
docker compose logs --tail=100
make down
```

Use `make down` only to stop the stack. Do not run volume-pruning or destructive cleanup commands: Postgres, Redis, and recording data may be in Docker volumes.

## Known limitations

- Starting Docker locally has not been executed by this repository automation; it must be run on the Mac where Docker Desktop is installed.
- A running API does not prove Meet bot admission, STT quality, speaker identity, or real-time performance.
- Self-hosting removes Vexa's subscription fee, not the cost of hardware/compute.
