#!/usr/bin/env python3
"""Apply Quantum-AI's transparent-browser policy to the pinned Vexa v0.12.28 source."""
from __future__ import annotations
import argparse
import re
import subprocess
from pathlib import Path

TAG = "v0.12.28"
TARGETS = {
    "browser": "core/meetings/modules/remote-browser/src/browser.ts",
    "args": "core/meetings/modules/remote-browser/src/args.ts",
    "join_args": "core/meetings/modules/join/src/browser-args.ts",
    "join": "core/meetings/modules/join/src/googlemeet/join.ts",
    "selectors": "core/meetings/modules/join/src/googlemeet/selectors.ts",
    "join_cta_test": "core/meetings/modules/join/src/googlemeet/join-cta.test.ts",
    "auth_test": "core/meetings/modules/remote-browser/src/auth.smoke.test.ts",
    "join_env_dockerfile": "core/meetings/modules/join/Dockerfile.env",
    "bot_dockerfile": "core/meetings/services/bot/Dockerfile",
}
FORBIDDEN = (
    "puppeteer-extra-plugin-stealth", "StealthPlugin()", "AutomationControlled",
    "use-fake-ui-for-media-stream", "use-file-for-fake-video-capture",
    "autoplay-policy=no-user-gesture-required", "HumanizedInteractor",
    "MOCAP_LIBRARY", "humanized click", "navigator.deviceMemory",
    "WebGLRenderingContext", "chrome.runtime", "xdotool", "humanized-X11",
)

class PatchError(RuntimeError):
    pass

def replace_once(text: str, old: str, new: str, label: str) -> str:
    if text.count(old) != 1:
        raise PatchError("Expected one " + label + " block; source differs from pinned release.")
    return text.replace(old, new, 1)

def read(root: Path, key: str) -> str:
    path = root / TARGETS[key]
    if not path.is_file():
        raise PatchError("Missing upstream source: " + TARGETS[key])
    return path.read_text(encoding="utf-8")

def verify_tag(root: Path) -> None:
    p = subprocess.run(["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
                       text=True, capture_output=True, timeout=10)
    if p.returncode or p.stdout.strip() != TAG:
        raise PatchError("Expected an exact Vexa " + TAG + " checkout.")

def apply(root: Path, verify: bool = True) -> None:
    root = root.resolve()
    if not (root / ".git").exists():
        raise PatchError("Vexa directory must be a Git checkout.")
    if verify:
        verify_tag(root)

    browser = read(root, "browser")
    args_current = read(root, "args")
    join_args_current = read(root, "join_args")
    join_current = read(root, "join")
    selectors_current = read(root, "selectors")
    join_cta_test_current = read(root, "join_cta_test")
    join_env_dockerfile = read(root, "join_env_dockerfile")
    bot_dockerfile = read(root, "bot_dockerfile")
    if ("StealthPlugin" not in browser and "const spoof" not in browser
            and "HumanizedInteractor" not in join_current and "MOCAP_LIBRARY" not in join_current
            and "use-fake-ui-for-media-stream" not in args_current + join_args_current
            and "AutomationControlled" not in args_current + join_args_current
            and "Use ordinary Playwright interactions only." in join_current
            and "TRANSPARENT_BROWSER_POLICY_TEST" in read(root, "auth_test")
            and 'button:has-text("Kérvényezés a csatlakozásra")' in read(root, "selectors")
            and 'button:has-text("参加をリクエスト")' in read(root, "selectors")
            and "localized selector resolves the CTA" in read(root, "join_cta_test")
            and "localized visible-text selector resolves the CTA" in read(root, "join_cta_test")
            and "xdotool" not in join_env_dockerfile
            and "humanized-X11" not in bot_dockerfile):
        return  # already patched; safe and idempotent
    browser = replace_once(browser,
        "import { chromium } from 'playwright-extra';\nimport StealthPlugin from 'puppeteer-extra-plugin-stealth';",
        "import { chromium } from 'playwright';", "stealth imports")
    stealth = ("// Anti-detection: register the stealth evasions ONCE at module load — playwright-extra's " + chr(96) + "chromium" + chr(96) + "\n"
        "// then applies them to every launchPersistentContext below. The two launch flags we already set\n"
        "// (--disable-blink-features=AutomationControlled + stripping --enable-automation) only mask\n"
        "// navigator.webdriver; the stealth plugin patches the rest of the fingerprint surface Google Meet's\n"
        "// anti-abuse reads to bucket a bot into \"With potential risks\" — navigator.plugins/languages,\n"
        "// WebGL vendor/renderer, chrome.runtime, permissions, iframe.contentWindow, and more.\n"
        "chromium.use(StealthPlugin());\n")
    browser = replace_once(browser, stealth,
        "// Quantum-AI policy: preserve the unmodified Playwright browser identity.\n", "stealth registration")
    browser = replace_once(browser, "    ignoreDefaultArgs: ['--enable-automation'],\n", "", "automation masking")
    start = "  // Anti-detection the stealth plugin misses under playwright-extra."
    end = "  });\n\n  const pages = context.pages();"
    if browser.count(start) != 1 or end not in browser:
        raise PatchError("Fingerprint spoofing init script differs from pinned release.")
    left, rest = browser.split(start, 1)
    _, right = rest.split(end, 1)
    browser = left + "  // No init scripts mutate browser or device identity.\n\n  const pages = context.pages();" + right

    args = read(root, "args")
    if not ("export function getAuthenticatedBrowserArgs()" in args and
            "export function getBrowserSessionArgs()" in args):
        raise PatchError("Unexpected remote-browser args.ts shape.")
    args = '''/**
 * Transparent browser arguments. No identity masking, fake media, permission bypass,
 * or network-exposed remote debugging.
 */
export const CDP_DEBUG_ARGS: string[] = [];

export function getAuthenticatedBrowserArgs(): string[] {
  return ["--no-sandbox", "--disable-setuid-sandbox", "--disable-infobars", "--disable-gpu", "--password-store=basic"];
}

export function getBrowserSessionArgs(): string[] {
  return ["--no-sandbox", "--disable-setuid-sandbox", "--start-maximized", "--window-size=1920,1080", "--window-position=0,0", "--password-store=basic"];
}
'''

    join_args = read(root, "join_args")
    if "export const JOIN_BROWSER_ARGS" not in join_args or "getJoinBrowserArgs" not in join_args:
        raise PatchError("Unexpected join browser-args.ts shape.")
    join_args = '''/**
 * Transparent Google Meet capture browser arguments. Do not spoof platform/device identity,
 * bypass permission prompts, use fake media, mask automation or bypass autoplay controls.
 */
export function resolveBotUiLocale(): string {
  const value = (process.env.BOT_UI_LOCALE || "").trim();
  return value.length > 0 ? value : "en-US";
}

export function getLocaleBrowserArgs(): string[] {
  const locale = resolveBotUiLocale();
  const primary = locale.split("-")[0];
  const accept = primary && primary !== locale ? locale + "," + primary : locale;
  return ["--lang=" + locale, "--accept-lang=" + accept];
}

export const JOIN_BROWSER_ARGS: readonly string[] = [
  "--no-sandbox",
  "--disable-setuid-sandbox",
];

export function getJoinBrowserArgs(): string[] {
  return [...JOIN_BROWSER_ARGS, ...getLocaleBrowserArgs()];
}
'''

    join = read(root, "join")
    join = replace_once(join, 'import { HumanizedInteractor, MOCAP_LIBRARY } from "./humanized";\n', "", "humanized import")
    resolver = ('// Google Meet now blocks browser-synthetic input (Playwright/CDP clicks have\n'
        '// isTrusted=false and no real pointer movement). "humanized" mode routes join\n'
        '// interactions through real OS-level XTEST input along recorded-style mouse\n'
        '// trajectories. Default it on for Google Meet; allow explicit override/opt-out.\n'
        'export function resolveUiInteractionMode(botConfig: BotConfig): "humanized" | "synthetic" {\n'
        '  if (botConfig.uiInteractionMode) return botConfig.uiInteractionMode;\n'
        '  return botConfig.platform === "google_meet" ? "humanized" : "synthetic";\n'
        '}\n\n')
    join = replace_once(join, resolver, "", "humanized resolver")
    marker = "  // --- Humanized input layer (defeats Google Meet input-authenticity detection) ---"
    next_marker = "  if (botConfig.authenticated) {"
    if join.count(marker) != 1 or next_marker not in join:
        raise PatchError("Humanized interaction block differs from pinned release.")
    before, tail = join.split(marker, 1)
    _, after = tail.split(next_marker, 1)
    standard = '''  // Use ordinary Playwright interactions only. If the platform rejects them,
  // surface the failure; never simulate human input or evade platform controls.
  const clickHandle = async (handle: ElementHandle<Element>, label: string): Promise<void> => {
    try {
      await handle.click({ timeout: 5000 });
    } catch {
      throw new AdmissionError("join_failure", "Standard browser click was rejected for " + label + ".");
    }
  };

  const fillField = async (
    _handle: ElementHandle<Element>,
    selector: string,
    text: string,
    label: string
  ): Promise<void> => {
    try {
      await page.fill(selector, text, { timeout: 5000 });
    } catch {
      throw new AdmissionError("join_failure", "Standard browser input was rejected for " + label + ".");
    }
  };

'''
    join = before + standard + next_marker + after

    # Google Meet may render its admission CTA in the user's selected UI
    # locale. Add exact visible labels before the broad structural fallback;
    # never click by position or infer an unlabeled control.
    selectors = replace_once(
        selectors_current,
        "// Exact text FIRST — correct by construction now the UI locale is pinned (#856).",
        "// Exact visible-text labels FIRST; localized labels precede structural fallbacks.",
        "Google Meet selector ordering comment",
    )
    selectors = replace_once(
        selectors,
        '  \'//button[.//span[text()="Ask to join"]]\',\n'
        '  \'button:has-text("Ask to join")\',\n',
        '  \'//button[.//span[text()="Ask to join"]]\',\n'
        '  \'//button[.//span[text()="Kérvényezés a csatlakozásra"]]\',\n'
        '  \'//button[.//span[text()="参加をリクエスト"]]\',\n'
        '  \'button:has-text("Ask to join")\',\n'
        '  \'button:has-text("Kérvényezés a csatlakozásra")\',\n'
        '  \'button:has-text("参加をリクエスト")\',\n',
        "localized Google Meet join button selectors",
    )
    selectors = replace_once(
        selectors,
        '  \'button:has-text("Switch here")\',\n'
        '  \'button:has-text("Ask to join")\',\n',
        '  \'button:has-text("Switch here")\',\n'
        '  \'button:has-text("Ask to join")\',\n'
        '  \'button:has-text("Kérvényezés a csatlakozásra")\',\n'
        '  \'button:has-text("参加をリクエスト")\',\n',
        "localized authenticated Google Meet join CTAs",
    )

    join_cta_test = replace_once(
        join_cta_test_current,
        "    assert(hu.el === null,\n      'hu lobby, aria-labelled CTA: NO selector in googleJoinButtonSelectors matches (this is the reported failure)');",
        "    assert(isCta(hu.el),\n      'hu lobby, aria-labelled CTA: localized selector resolves the CTA');",
        "Hungarian labelled Google Meet CTA regression expectation",
    )
    join_cta_test = replace_once(
        join_cta_test,
        "    assert(huNoJsname.el === null,\n      'hu lobby, CTA without jsname: NO selector matches either (the other way the structural entry misses)');",
        "    assert(isCta(huNoJsname.el),\n      'hu lobby, CTA without jsname: localized visible-text selector resolves the CTA');",
        "Hungarian CTA without jsname regression expectation",
    )

    join_env_dockerfile = replace_once(
        join_env_dockerfile,
        "#   - humanized X11 input: xvfb + xdotool + xclip  (without these the brick\n#     silently degrades to synthetic input and gets bot-blocked)\n",
        "#   - X11 display and clipboard support: xvfb + xclip\n",
        "remove humanized X11 description",
    )
    join_env_dockerfile = replace_once(
        join_env_dockerfile,
        "      xvfb x11vnc websockify novnc xdotool xclip \\\n",
        "      xvfb x11vnc websockify novnc xclip \\\n",
        "remove xdotool from the join environment image",
    )
    bot_dockerfile = replace_once(
        bot_dockerfile,
        "# humanized-X11 env, node 22 + corepack, chromium prebaked in /ms-playwright):",
        "# X11 display env, node 22 + corepack, chromium prebaked in /ms-playwright):",
        "bot image base comment",
    )
    bot_dockerfile = replace_once(
        bot_dockerfile,
        "# at session-restore. The Playwright + humanized-X11 stack (xvfb·xdotool·xclip·",
        "# at session-restore. The Playwright + X11 display stack (xvfb·xclip·",
        "bot image runtime comment",
    )

    auth_test = read(root, "auth_test")
    auth_test_new = '''/* TRANSPARENT_BROWSER_POLICY_TEST: no stealth, fake media, permission bypass or exposed CDP. */
import { getAuthenticatedBrowserArgs, getBrowserSessionArgs, CDP_DEBUG_ARGS } from './args';
import { validateLoggedIn, AUTH_COOKIES, AUTH_LOGIN_URLS } from './validate';
import type { AuthPlatform } from './types';

const failures: string[] = [];
const check = (condition: boolean, message: string) => { if (!condition) failures.push(message); };
const prohibited = [
  '--disable-' + 'web-security',
  '--ignore-' + 'certificate-errors',
  '--disable-blink-features=' + 'Automation' + 'Controlled',
  '--use-fake-' + 'ui-for-media-stream',
  '--use-file-for-fake-' + 'video-capture=/dev/null',
  '--autoplay-' + 'policy=no-user-gesture-required',
  '--disable-' + 'site-isolation-trials',
  '--disable-features=' + 'IsolateOrigins,site-per-process',
  '--remote-debugging-' + 'address=0.0.0.0',
  '--remote-allow-' + 'origins=*',
];
const authArgs = getAuthenticatedBrowserArgs();
const sessionArgs = getBrowserSessionArgs();
for (const flag of prohibited) {
  check(!authArgs.some((arg) => arg.includes(flag)), 'authenticated args contain prohibited flag: ' + flag);
  check(!sessionArgs.some((arg) => arg.includes(flag)), 'session args contain prohibited flag: ' + flag);
}
check(!authArgs.includes('--incognito'), 'authenticated profile must not use incognito');
check(authArgs.includes('--no-sandbox'), 'container browser must include --no-sandbox');
check(CDP_DEBUG_ARGS.length === 0, 'remote debugging exposure must be disabled');
check(!sessionArgs.some((arg) => arg.startsWith('--remote-debugging-')), 'session browser must not expose CDP on the network');

type Cookie = { name: string; value: string };
function makePage(finalUrl: string, cookies: Cookie[]) {
  return {
    async goto(_url: string, _opts?: unknown) {},
    async waitForTimeout(_ms: number) {},
    url() { return finalUrl; },
    context() { return { async cookies() { return cookies; } }; },
  } as any;
}

async function main() {
  const google: AuthPlatform = 'google';
  const goodCookie = AUTH_COOKIES[google][0];
  const accountUrl = 'https://myaccount.google.com/';
  const signinUrl = 'https://accounts.google.com/signin';
  let result = await validateLoggedIn(makePage(accountUrl, [{ name: goodCookie, value: 'x' }]), google);
  check(result.loggedIn === true, 'account URL plus auth cookie must be logged in');
  result = await validateLoggedIn(makePage(signinUrl, [{ name: goodCookie, value: 'x' }]), google);
  check(result.loggedIn === false, 'sign-in URL must fail even when cookie exists');
  result = await validateLoggedIn(makePage(accountUrl, [{ name: 'irrelevant', value: 'x' }]), google);
  check(result.loggedIn === false, 'missing auth cookie must fail');
  result = await validateLoggedIn(makePage(accountUrl, [{ name: goodCookie, value: '' }]), google);
  check(result.loggedIn === false, 'empty auth cookie must fail');
  for (const platform of ['zoom', 'google', 'teams'] as AuthPlatform[]) {
    check(!!AUTH_LOGIN_URLS[platform], 'missing login URL for ' + platform);
    check((AUTH_COOKIES[platform] || []).length > 0, 'missing auth cookie list for ' + platform);
  }
  if (failures.length) {
    console.error('FAIL: ' + failures.join('; '));
    process.exit(1);
  }
  console.log('PASS: transparent browser flags and authenticated-cookie decision matrix.');
}
main().catch((error) => { console.error('FAIL: ' + String(error)); process.exit(1); });
'''
    if "TRANSPARENT_BROWSER_POLICY_TEST" not in auth_test:
        auth_test = auth_test_new

    updated = {
        "browser": browser, "args": args, "join_args": join_args, "join": join,
        "selectors": selectors, "auth_test": auth_test, "join_cta_test": join_cta_test,
        "join_env_dockerfile": join_env_dockerfile, "bot_dockerfile": bot_dockerfile,
    }
    for key, content in updated.items():
        if key in {"selectors", "join_cta_test"}:
            continue  # selector/test comments may discuss rejected historical input modes
        found = [term for term in FORBIDDEN if term in content]
        if found:
            raise PatchError("Forbidden browser behavior remains in " + TARGETS[key] + ": " + ", ".join(found))
    for key, content in updated.items():
        (root / TARGETS[key]).write_text(content, encoding="utf-8")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vexa-dir", required=True, type=Path)
    parser.add_argument("--check-only", action="store_true")
    ns = parser.parse_args()
    try:
        if ns.check_only:
            root = ns.vexa_dir.resolve()
            verify_tag(root)
            for key in TARGETS:
                content = read(root, key)
                if key == "selectors":
                    if 'button:has-text("Kérvényezés a csatlakozásra")' not in content or 'button:has-text("参加をリクエスト")' not in content:
                        raise PatchError("Localized Google Meet admission selectors are missing.")
                    continue  # selector comments may discuss rejected historical input modes
                if key == "join_cta_test":
                    if "localized selector resolves the CTA" not in content or "localized visible-text selector resolves the CTA" not in content:
                        raise PatchError("Hungarian Google Meet CTA regression tests are missing.")
                    continue
                found = [term for term in FORBIDDEN if term in content]
                if found:
                    raise PatchError("Forbidden browser behavior remains in " + TARGETS[key])
            print("PASS: transparent browser policy is present.")
        else:
            apply(ns.vexa_dir)
            print("PASS: patch applied; platform admission is not thereby proven.")
        return 0
    except (PatchError, OSError, subprocess.SubprocessError) as exc:
        print("FAIL: " + str(exc))
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
