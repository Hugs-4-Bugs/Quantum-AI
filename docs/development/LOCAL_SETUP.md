# Local Development and Founder Test Setup

## Safety before setup
This repository currently contains a prototype core and adapters, not a complete meeting agent. Do not use it in a client meeting. The Vexa service is not installed, no local transcription service is configured, speech output is blocked, and the founder's ChatGPT Go entitlement has not been verified.

The repository does not install Docker, download model weights, modify other projects, or touch existing local model files. Review available disk and RAM before installing anything.

## Requirements
- Python 3.11 or newer.
- macOS Keychain (or another supported OS credential vault); plaintext keyring backends are rejected.
- Network access only for the explicit OpenAI sign-in and Responses calls, and later for a separately configured local meeting platform bot.
- No OpenAI API key.

## Install the project
From the repository root:

    python3 --version
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e .

## Run deterministic tests

    PYTHONPATH=src python -m unittest discover -s tests -v

These tests cover policy gates, lifecycle transitions, context-pack filtering, SIWC URL construction, report rendering and meeting-link parsing. They do not prove account authorization, real meeting join, audio capture, speech or full-duplex behavior.

## Authorize the founder's ChatGPT plan

    quantum-ai auth login

This opens the official Sign in with ChatGPT flow. Review the permissions carefully. The app asks for plan-use permission, not just identity sign-in. The current OSS developer docs and Help Center do not clearly settle Go eligibility for this exact client type; the app must verify the actual granted scope and complete a real Responses request. If Go is ineligible or the plan-use scope is not granted, stop. No API key or alternate model fallback exists.

Tokens are stored in the OS credential vault. Do not paste, print, upload, or commit them. The app does not gain access to ChatGPT conversations or memories.

## Vexa adapter configuration

The adapter accepts only local Vexa endpoints and Google Meet URLs. Do not use Vexa hosted services or hosted transcription under the zero-cost/local-data policy.

Only after a separately approved local Vexa installation is ready, configure its generated local key:

    quantum-ai vexa configure-key

This stores the key in the OS credential vault. The current Vexa adapter can request a bot and fetch/stop a transcript session, but the self-hosted stable release's speech endpoint is not available. Do not claim that Quantum-AI can speak into the meeting.

## Current safe test sequence
1. Run unit tests.
2. Verify ChatGPT Go plan authorization and a text-only Responses request.
3. Verify local Vexa service/resource requirements before installation.
4. Use a synthetic test meeting with informed consenting participants.
5. Validate disclosure, join, transcript, stop, and report.
6. Treat speech/interruptions/handover as blocked until a separate working implementation and E2E tests exist.

Never connect a client meeting until all critical release gates pass and the founder approves the pilot.
