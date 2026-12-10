# Meeting Runtime Evaluation

Last reviewed: 2026-12-10.

## Candidate: Vexa open-source

References:
- https://github.com/Vexa-ai/vexa
- https://github.com/Vexa-ai/vexa/releases
- https://vexa.ai/self-host
- https://docs.vexa.ai/

### Findings
- Stable Vexa release visible in repository releases: v0.12.28. It supports meeting bots and live speaker-attributed transcripts for Google Meet, Teams and Zoom, subject to platform-specific admission restrictions.
- Its open-core README explicitly states that interactive /speak, /chat and live bot-control endpoints are not wired in the open-core stack and return 404. Separate hosted interactive-bot documentation is not evidence that the self-hosted release implements them.
- Vexa v0.13.1 is marked pre-release/alpha, not production-witnessed, and release notes state the bot image is amd64-only. It also lacks deletion/retention controls and runtime-editable prompts; the shipped MCP does not verify delegation tokens. Do not adopt this alpha for founder meetings.
- Self-hosting requires Docker and multiple services/storage components. Transcription needs a configured transcription service/unit. Default hosted transcription must not be used under current zero-cost/private-data constraints.
- Hosted bot service is not an accepted production route under the ₹0/no-paid-service constraint, even if a temporary free credit is advertised.

### Decision
Vexa v0.12.28 is a possible capture/transcript adapter candidate only, not an accepted full-duplex meeting solution. Do not install yet. Do not claim it can speak. It requires actual M1 8 GB resource review, local STT route review, egress audit, licensing/dependency review and join test.

### Blocking gaps
1. No verified self-hosted speak endpoint in stable release.
2. No proven full-duplex TTS-to-meeting audio path.
3. No measured CPU/RAM/disk feasibility on the user's Mac.
4. No consent UX integration and no proven data-retention controls for intended configuration.
5. No actual Google Meet test in founder environment.

### Next experiment
Inspect pinned v0.12.28 code paths and container architecture, then estimate resource usage and determine whether a no-download contract/mock test is possible. Any installation requires separate explicit approval after disk/resource check.
