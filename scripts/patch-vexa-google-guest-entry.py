#!/usr/bin/env python3
"""Apply Quantum-AI's guarded Google Meet guest-entry fix to Vexa Lite v0.12.28."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

TAG = "v0.12.28"
BASE_IMAGE = "vexaai/vexa-lite@sha256:9eebb534fdab4079baf11af678968ac8d9679e20ce48db206bcf5a62b85eb538"
ROOT: Path


def replace_once(path: Path, old: str, new: str, marker: str) -> bool:
    content = path.read_text(encoding="utf-8")
    if marker in content:
        if new not in content:
            raise RuntimeError(
                "patch marker exists but expected replacement is incomplete in " + str(path)
            )
        print("already patched: " + str(path.relative_to(ROOT)))
        return False
    count = content.count(old)
    if count != 1:
        raise RuntimeError(
            "expected exactly one patch anchor in " + str(path) +
            ", found " + str(count) + "; source drifted, refusing to guess"
        )
    path.write_text(content.replace(old, new, 1), encoding="utf-8")
    print("patched: " + str(path.relative_to(ROOT)))
    return True


GUEST_TEST = r'''import { ElementHandle, Page } from "playwright";
import {
  googleContinueAsGuestSelectors,
  googleNameInputSelectors,
} from "./selectors";
import { waitForGoogleGuestEntry } from "./join";

let passed = 0;
let failed = 0;

function assert(condition: boolean, message: string): void {
  if (condition) {
    passed++;
    console.log("  PASS " + message);
  } else {
    failed++;
    console.log("  FAIL " + message);
  }
}

function mockPage(visibleSelectors: string[]): Page {
  const visible = new Set(visibleSelectors);
  return {
    locator: (selector: string) => ({
      first: () => ({
        isVisible: async () => visible.has(selector),
        elementHandle: async () =>
          visible.has(selector)
            ? ({ selector } as unknown as ElementHandle<Element>)
            : null,
      }),
    }),
    waitForTimeout: async () => undefined,
    screenshot: async () => undefined,
    url: () => "https://meet.google.com/redacted",
    evaluate: async () => ({ lang: "en", nav: "en-US" }),
  } as unknown as Page;
}

async function main(): Promise<void> {
  console.log("\\n=== Google Meet anonymous guest-entry resolution ===");

  const direct = await waitForGoogleGuestEntry(
    mockPage([googleNameInputSelectors[0], googleContinueAsGuestSelectors[0]]),
  );
  assert(
    direct.kind === "name-input" && direct.selector === googleNameInputSelectors[0],
    "an already-visible name field wins; the guest CTA is not clicked unnecessarily",
  );

  const guest = await waitForGoogleGuestEntry(
    mockPage([googleContinueAsGuestSelectors[0]]),
  );
  assert(
    guest.kind === "continue-as-guest" &&
      guest.selector === googleContinueAsGuestSelectors[0],
    "the explicit Continue as guest CTA is selected when no name field exists",
  );

  assert(
    googleContinueAsGuestSelectors.length > 0 &&
      !googleContinueAsGuestSelectors.some((selector) =>
        /sign in with google/i.test(selector),
      ),
    "the guest selector set never targets Sign in with Google",
  );

  let signInRejected = false;
  try {
    await waitForGoogleGuestEntry(
      mockPage(['button:has-text("Sign in with Google")']),
      0,
    );
  } catch (error) {
    signInRejected = String(error).includes(
      "Could not locate guest entry or name input",
    );
  }
  assert(
    signInRejected,
    "a sign-in-only screen is refused; the helper never treats sign-in as guest entry",
  );

  console.log("\\n=== summary: " + passed + " passed, " + failed + " failed ===");
  process.exit(failed > 0 ? 1 : 0);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
'''


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vexa-dir", required=True, type=Path)
    args = parser.parse_args()
    root = args.vexa_dir.expanduser().resolve()
    global ROOT
    ROOT = root

    if not (root / ".git").exists():
        raise RuntimeError("not a Vexa git checkout: " + str(root))

    tag = subprocess.run(
        ["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    if tag != TAG:
        raise RuntimeError("expected Vexa tag " + TAG + ", found " + (tag or "untagged HEAD"))

    root_package = json.loads((root / "package.json").read_text(encoding="utf-8"))
    if root_package.get("version") != "0.12.28":
        raise RuntimeError(
            "expected root package version 0.12.28, found " +
            repr(root_package.get("version"))
        )

    join_dir = root / "core/meetings/modules/join"
    selectors = join_dir / "src/googlemeet/selectors.ts"
    join = join_dir / "src/googlemeet/join.ts"
    package = join_dir / "package.json"
    test = join_dir / "src/googlemeet/guest-entry.test.ts"
    lite_dockerfile = root / "deploy/lite/Dockerfile.lite"
    overlay_dockerfile = root / "deploy/lite/Dockerfile.quantum-ai-guest-entry"

    selector_anchor = '''export const googleNameInputSelectors: string[] = [
  // Locale-agnostic: the single text input in the pre-join lobby form.
  'input[jsname][type="text"]',
  'input[type="text"]:not([aria-hidden="true"])',
  'div[jscontroller] input[type="text"]',
  // English fallbacks.
  'input[type="text"][aria-label="Your name"]',
  'input[placeholder*="name"]',
  'input[placeholder*="Name"]'
];
'''
    selector_replacement = selector_anchor + '''
// The signed-out guest landing page requires one explicit transition before
// Google renders the name form. Keep this list narrow: never click the separate
// "Sign in with Google" control as a substitute for guest entry.
export const googleContinueAsGuestSelectors: string[] = [
  'button:has-text("Continue as guest")',
  '[role="button"]:has-text("Continue as guest")'
];
'''
    replace_once(
        selectors, selector_anchor, selector_replacement,
        "export const googleContinueAsGuestSelectors:"
    )

    import_anchor = '''  googleNameInputSelectors,
  googleJoinButtonSelectors,'''
    import_replacement = '''  googleNameInputSelectors,
  googleContinueAsGuestSelectors,
  googleJoinButtonSelectors,'''
    replace_once(join, import_anchor, import_replacement, "  googleContinueAsGuestSelectors,")

    helper_anchor = '''/**
 * Resolve the Meet lobby's primary admission CTA by the ordered selector list.'''
    helper = '''/**
 * Resolve the anonymous pre-join screen without guessing at unrelated controls.
 * A visible name field means the older/direct form; otherwise only the explicit
 * "Continue as guest" control is accepted. Sign-in and all other buttons are
 * deliberately outside this resolver.
 */
export interface GoogleGuestEntryResolution {
  kind: "name-input" | "continue-as-guest";
  handle: ElementHandle<Element>;
  selector: string;
}

export async function waitForGoogleGuestEntry(
  page: Page,
  timeoutMs = 120000
): Promise<GoogleGuestEntryResolution> {
  const selectors = [...googleNameInputSelectors, ...googleContinueAsGuestSelectors];
  const started = Date.now();
  do {
    const nameInput = await firstVisibleSelector(page, googleNameInputSelectors);
    if (nameInput) return { kind: "name-input", ...nameInput };

    const guestButton = await firstVisibleSelector(page, googleContinueAsGuestSelectors);
    if (guestButton) return { kind: "continue-as-guest", ...guestButton };

    await page.waitForTimeout(SELECTOR_POLL_MS);
  } while (Date.now() - started < timeoutMs);

  throw new Error(
    await describeSelectorMiss(
      page,
      selectors,
      timeoutMs,
      "guest entry or name input",
      null
    )
  );
}

'''
    replace_once(
        join, helper_anchor, helper + helper_anchor,
        "export async function waitForGoogleGuestEntry("
    )

    old_flow = '''    // Anonymous flow: enter bot name and ask to join
    log("Attempting to find name input field...");

    const { handle: nameHandle, selector: nameFieldSelector } = await waitForAnySelector(
      page,
      googleNameInputSelectors,
      120000,
      "name input"
    );
    log("Name input field found.");
'''
    new_flow = '''    // Anonymous flow: some Meet accounts first show a signed-out landing page
    // with "Continue as guest". Resolve that explicit transition before waiting
    // for the name field; older/direct lobby layouts still work unchanged.
    log("Resolving anonymous Google Meet guest-entry screen...");

    const guestEntry = await waitForGoogleGuestEntry(page);
    let nameHandle = guestEntry.handle;
    let nameFieldSelector = guestEntry.selector;

    if (guestEntry.kind === "continue-as-guest") {
      await clickHandle(guestEntry.handle, "continue_as_guest");
      log("Clicked the explicit 'Continue as guest' control.");
      await page.screenshot({
        path: '/app/storage/screenshots/bot-checkpoint-0-after-continue-as-guest.png',
        fullPage: true
      });

      const nameInput = await waitForAnySelector(
        page,
        googleNameInputSelectors,
        30000,
        "name input after Continue as guest"
      );
      nameHandle = nameInput.handle;
      nameFieldSelector = nameInput.selector;
    } else {
      log("Name input is already visible; guest selection is not required.");
    }

    log("Name input field found.");
'''
    replace_once(
        join, old_flow, new_flow,
        "const guestEntry = await waitForGoogleGuestEntry(page);"
    )

    # The Lite Dockerfile's mixed-platform model cache is not used by Google Meet.
    # Skip that optional fetch so this patch does not download another model.
    warm_cache_anchor = (
        'RUN cd /build && node core/meetings/services/bot/warm-hf-cache.mjs '
        '|| echo "[bot-builder] HF cache warm skipped"'
    )
    warm_cache_replacement = (
        "# Quantum-AI CAPTURE_ONLY Google Meet does not use the mixed-lane "
        "diarization cache.\n"
        'RUN echo "[Quantum-AI] Skipping optional non-Google-Meet HF model cache warm."'
    )
    replace_once(
        lite_dockerfile,
        warm_cache_anchor,
        warm_cache_replacement,
        "Skipping optional non-Google-Meet HF model cache warm."
    )

    overlay_content = (
        "# syntax=docker/dockerfile:1\n"
        "# Thin runtime overlay: preserve the exact existing Vexa Lite image and\n"
        "# replace only the compiled @vexa/join package used by the bot.\n"
        f"FROM {BASE_IMAGE} AS base\n"
        "FROM vexa-bot-builder:quantum-ai-guest-entry AS patched\n"
        "FROM base\n"
        "COPY --from=patched /build/core/meetings/modules/join/dist/ "
        "/app/core/meetings/modules/join/dist/\n"
    )
    if overlay_dockerfile.exists():
        if overlay_dockerfile.read_text(encoding="utf-8") != overlay_content:
            raise RuntimeError(
                "overlay Dockerfile already exists with different content: "
                + str(overlay_dockerfile)
            )
        print("already present: " + str(overlay_dockerfile.relative_to(root)))
    else:
        overlay_dockerfile.write_text(overlay_content, encoding="utf-8")
        print("created: " + str(overlay_dockerfile.relative_to(root)))

    package_content = package.read_text(encoding="utf-8")
    old_test_chain = (
        'tsx src/googlemeet/admission.test.ts && '
        'tsx src/googlemeet/join-cta.test.ts'
    )
    new_test_chain = (
        'tsx src/googlemeet/admission.test.ts && '
        'tsx src/googlemeet/guest-entry.test.ts && '
        'tsx src/googlemeet/join-cta.test.ts'
    )
    if new_test_chain in package_content:
        print("already patched: " + str(package.relative_to(root)))
    else:
        if package_content.count(old_test_chain) != 1:
            raise RuntimeError("could not find exact @vexa/join test-script anchor; refusing to guess")
        package.write_text(
            package_content.replace(old_test_chain, new_test_chain, 1),
            encoding="utf-8",
        )
        print("patched: " + str(package.relative_to(root)))

    if test.exists():
        if test.read_text(encoding="utf-8") != GUEST_TEST:
            raise RuntimeError("test file already exists with different content: " + str(test))
        print("already present: " + str(test.relative_to(root)))
    else:
        test.write_text(GUEST_TEST, encoding="utf-8")
        print("created: " + str(test.relative_to(root)))

    print("Vexa guest-entry patch applied for v0.12.28.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
