# ADR-0029: Local dashboard same-user trust boundary

- **Status:** PROPOSED — founder/security-owner decision required; not accepted.
- **Date:** 2026-12-18
- **Phase:** 1 — Architecture and security
- **Related:** ADR-0027, `docs/security/SECURITY_AND_PRIVACY.md`, `docs/phase1/PHASE1_ARCHITECTURE_SECURITY_REVIEW.md`.

## Context

The dashboard is intended to run on the founder's Mac and bind to IPv4 loopback (`127.0.0.1`). It validates Host and Origin, requires JSON for POST, bounds request bodies, applies browser security headers and restricts report downloads to private files under the configured report directory.

These controls defend against remote-network access and ordinary cross-origin browser/CSRF requests. They do not authenticate a process running as the same macOS user. A same-user process can construct the accepted Host/Origin headers and call loopback endpoints. This includes endpoints that expose local mailbox/context snapshots or perform local integration/delegation setup.

## Proposed trust boundary

For the current single-founder local-only deployment, treat the macOS user account as the host security principal. Do not claim the app protects local data from malicious code already executing as that same user. Protect the account, keep the dashboard bound to loopback, keep private files owner-only, keep credentials in Keychain, avoid public tunnels, and keep outbound side effects disabled.

This is a scope proposal, not proof that same-user malware is harmless and not an acceptance of that risk by the founder. Any shared-host, multi-user or remote deployment is out of scope.

## Alternative if same-user process attacks are in scope

The dashboard must not be used as an authorization boundary until a supported OS-backed mechanism can authenticate the calling local principal or the UI/API moves behind a dedicated OS process/account boundary. A random token in a world-readable/owner-readable file or a browser Origin check is insufficient against a hostile same-user process. No paid service or security bypass is permitted.

## Decision required

The founder/security owner must explicitly choose whether same-user local processes are within the threat model. Until then, the item remains OPEN and Phase 1 cannot be marked complete. No code change in this ADR claims otherwise.
