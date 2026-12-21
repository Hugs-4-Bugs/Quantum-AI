# Legacy local-session importer — superseded, not the Quantum-AI runtime

**Status: OPTIONAL LEGACY EXPERIMENT ONLY. NOT A PRODUCT DEPENDENCY. NOT AN ACCEPTANCE PATH.**

This page is retained only to explain the old local-session importer code and its data boundary. It is superseded by [ADR-0031](../adr/ADR-0031-no-vexa-desktop-as-meeting-runtime.md) and the founder's mandatory single-application rule (FR-73).

## What this means

- Do **not** build, download, install, configure or launch Vexa Desktop to use Quantum-AI.
- Do **not** treat an external recorder, transcript importer or post-meeting workflow as the Quantum-AI Meeting Representative.
- The existing Quantum-AI application and its primary dashboard remain the only founder-facing product.
- The current product does not yet have an accepted live Google Meet media/join path. This remains a real Phase 3 blocker; no recorder is substituted to make the requirement appear complete.
- Existing Vexa-related code, local folders, settings, database files, audio recordings and transcripts are preserved. This PR does not uninstall, delete, migrate, overwrite, inspect or modify those assets.

## Historical importer boundary

The repository still contains an optional read-only SQLite importer for a legacy Vexa Desktop session database. It is isolated experiment code, not part of the product start-up path, not required for the packaged app and not evidence of live meeting attendance.

The importer, when deliberately invoked for a pre-existing session by a founder, is designed to:
- open the selected SQLite database read-only with query-only mode;
- accept only a completed bounded session and supported transcript source fields;
- preserve source files and never copy audio;
- keep diarization labels unverified rather than deriving participant identity;
- require a separately verified exact Calendar delegation and explicit consent flag before producing a private founder-review artifact.

The importer is not a live capture mechanism and does not provide lobby admission, bot identity, platform participant identity, conversational speech, inference, handover or external action execution. No current workflow asks the founder to use it.

## Current product status

Quantum-AI's meeting runtime remains **CAPTURE_ONLY / NOT END-TO-END-VERIFIED**. The authenticated live meeting route and provider-authorized participant-facing reasoning path remain blocked by their respective platform/authorization constraints. The next product implementation must happen inside the existing Quantum-AI application; it must not add a second user-facing recorder or meeting client.

The CI workflow for this legacy adapter tests only the SQLite importer contract. It does not clone, build, sign, install or launch a separate recorder application and it does not count toward Phase 3 or Phase 6 acceptance.
