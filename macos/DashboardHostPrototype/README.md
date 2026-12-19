# WKWebView-to-XPC dashboard bridge prototype

**Status:** isolated macOS proof-of-concept only; not wired into the production Quantum-AI dashboard.

## Purpose

Prove that a native macOS dashboard host can render bundled local web UI in WKWebView, accept a narrowly allowlisted main-frame JavaScript message, and route that message to an XPC service whose code identity is pinned by the native host.

## Prototype behavior

- Loads only bundled local files from `Web/`.
- Rejects navigation to non-file URLs, paths outside the bundled web root and new-window targets.
- Accepts only main-frame messages originating from a local file under the trusted web root.
- Accepts only the exact message schema `{ operation: "health" }`.
- Routes that named operation through an NSXPCConnection pinned to the broker CDHash.
- Rejects subframe messages and unsupported operations, including `run-shell`.
- Test broker itself requires the host's exact code-directory hash; service and host are ad-hoc signed in CI.
- The macOS acceptance test also asserts that the external-navigation policy rejects a reserved `.invalid` HTTPS target.
- No HTTP server, network listener, shell invocation, arbitrary file read, arbitrary URL fetch or generic RPC method exists in this prototype.

## Run on macOS

```bash
bash scripts/test-macos-wkwebview-xpc-bridge.sh
```

The script compiles the native XPC broker and dashboard host, ad-hoc signs them, registers a temporary launchd Mach service, starts WKWebView with the bundled test page, and validates the message results. It times out rather than hanging indefinitely and removes only its temporary launchd service and working directory.

## Critical limitations

- The page is synthetic test UI, not the production dashboard HTML/CSS/JS.
- No current Python dashboard endpoint or data/resource operation is mediated by the bridge.
- The existing Python HTTP dashboard APIs remain a direct same-user bypass and are not secured by this prototype.
- Ad-hoc CDHash pinning is not a production Developer ID, Team ID or App Group signing strategy.
- A trusted app's code identity does not prove human intent. Production operations need named schemas, authorization policy, event/action binding, replay protections and audit.
- Main-frame script injection/XSS remains a meaningful risk; production requires signed bundled assets, strict CSP, output encoding, no remote active content and a minimal native API.
- No Keychain/App Group SIP, Docker, LaunchAgent, audio, Vexa, provider or phone/Cloudflare integration is implemented or accepted here.
- Actual founder-Mac signed release, Keychain and adversarial same-UID acceptance remain mandatory.

Issue #119 remains open and blocks Phase 1 exit.