#!/usr/bin/env python3
"""Patch Vexa v0.12.28 with same-context Google OIDC provisioning and restored-profile identity gates."""
from __future__ import annotations
import argparse
import json
import re
import subprocess
from pathlib import Path

TAG = "v0.12.28"
TARGETS = {
    "login": "core/meetings/modules/remote-browser/src/login.ts",
    "provision": "core/meetings/modules/remote-browser/src/provision-cli.ts",
    "session_store": "core/meetings/modules/remote-browser/src/session-store.ts",
    "validate": "core/meetings/modules/remote-browser/src/validate.ts",
    "capture_bridge": "core/meetings/services/bot/src/capture-bridge.ts",
    "join_index": "core/meetings/modules/join/src/index.ts",
    "join_google": "core/meetings/modules/join/src/googlemeet/join.ts",
    "join_session_test": "core/meetings/modules/join/src/googlemeet/session.test.ts",
    "join_driver": "core/meetings/services/bot/src/join-driver.ts",
    "bot_index": "core/meetings/services/bot/src/index.ts",
    "meeting_service": "core/meetings/services/meeting-api/src/meeting_api/bot_spawn/service.py",
    "compose": "deploy/compose/docker-compose.yml",
    "remote_package": "core/meetings/modules/remote-browser/package.json",
}
IDENTITY_MODULE = "core/meetings/modules/remote-browser/src/quantum-ai-identity.ts"
IDENTITY_TEST = "core/meetings/modules/remote-browser/src/identity.smoke.test.ts"

class PatchError(RuntimeError):
    pass

def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise PatchError("Expected exactly one " + label + " block; found " + str(count) + ". Refusing unknown upstream source.")
    return text.replace(old, new, 1)

def read(root: Path, key: str) -> str:
    path = root / TARGETS[key]
    if not path.is_file():
        raise PatchError("Missing upstream Vexa source: " + TARGETS[key])
    return path.read_text(encoding="utf-8")

def verify_tag(root: Path) -> None:
    result = subprocess.run(
        ["git", "-C", str(root), "describe", "--tags", "--exact-match", "HEAD"],
        text=True, capture_output=True, check=False, timeout=10,
    )
    if result.returncode or result.stdout.strip() != TAG:
        raise PatchError("Vexa checkout must be exactly tagged " + TAG + ".")

def apply(root: Path, module_source: Path, test_source: Path) -> None:
    root = root.resolve()
    if not (root / ".git").exists():
        raise PatchError("Vexa source directory must be a Git checkout.")
    verify_tag(root)

    login = read(root, "login")
    provision = read(root, "provision")
    store = read(root, "session_store")
    validate = read(root, "validate")
    bridge = read(root, "capture_bridge")
    join_index = read(root, "join_index")
    join_google = read(root, "join_google")
    join_session_test = read(root, "join_session_test")
    join_driver = read(root, "join_driver")
    bot_index = read(root, "bot_index")
    service = read(root, "meeting_service")
    compose = read(root, "compose")
    package = json.loads(read(root, "remote_package"))

    if ((root / IDENTITY_MODULE).is_file()
            and "onAuthenticated?: (page: Page)" in login
            and "verifyGoogleIdentityInProvisioningContext" in provision
            and "QuantumAI/identity.json" in store
            and "expectedIdentity?: { email: string; sub: string; profile_generation?: string }" in validate
            and "dataDir: string;" in bridge
            and "onGooglePageReady?: (page: Page)" in join_index
            and "await botConfig.onGooglePageReady(page)" in join_google
            and "onGooglePageReady: async () => {}" in join_session_test
            and "validateLoggedIn(googlePage, 'google', dataDir" in join_driver
            and "createBrowserJoinDriver(session.page, inv, Date.now, session.dataDir)" in bot_index
            and "QUANTUM_GOOGLE_EXPECTED_SUB" in service
            and "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION" in service
            and "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION" in compose):
        return

    if "validateLoggedIn(page, 'google', dataDir" in bridge:
        raise PatchError("Legacy pre-navigation identity gate detected. Refusing to layer the corrected patch over a modified Vexa checkout; prepare a fresh pinned v0.12.28 checkout.")

    login = replace_once(
        login,
        "import { AuthPlatform, LoginStatus } from './types';\n",
        "import { AuthPlatform, LoginStatus } from './types';\nimport type { Page } from 'playwright';\n",
        "login Page import",
    )
    login = replace_once(
        login,
        "  keepOpenMs?: number;\n",
        "  keepOpenMs?: number;\n  /** Same-context Google OIDC proof, persisted before the profile is uploaded. */\n  onAuthenticated?: (page: Page) => Promise<{ email: string; sub: string; profile_generation: string }>;\n",
        "login identity callback option",
    )
    login = replace_once(
        login,
        "  console.log('[remote-browser] login: confirmed logged in.');\n  if (opts.backupDir) saveSessionLocal(opts.backupDir, opts.profileDir);\n",
        "  console.log('[remote-browser] login: confirmed logged in.');\n"
        "  if (opts.onAuthenticated) {\n"
        "    try {\n"
        "      const identity = await opts.onAuthenticated(page);\n"
        "      const identityStatus = await validateLoggedIn(page, opts.platform, opts.profileDir, identity);\n"
        "      if (!identityStatus.loggedIn) throw new Error('same-browser Google identity verification failed: ' + identityStatus.detail);\n"
        "    } catch (error) {\n"
        "      await context.close().catch(() => {});\n"
        "      throw error;\n"
        "    }\n"
        "  }\n"
        "  if (opts.backupDir) saveSessionLocal(opts.backupDir, opts.profileDir);\n",
        "login same-context identity callback",
    )

    provision = replace_once(
        provision,
        "import { provisionLogin } from './login';\n",
        "import { spawnSync } from 'node:child_process';\n"
        "import { readFileSync } from 'node:fs';\n"
        "import { join } from 'node:path';\n"
        "import { provisionLogin } from './login';\n"
        "import { verifyGoogleIdentityInProvisioningContext } from './quantum-ai-identity';\n",
        "provisioner identity imports",
    )
    provision = replace_once(
        provision,
        "  const s3Configured = !!(s3.userdataS3Path && s3.s3Endpoint && s3.s3Bucket);\n",
        "  const s3Configured = !!(s3.userdataS3Path && s3.s3Endpoint && s3.s3Bucket);\n"
        "  const expectedEmail = (process.env.QUANTUM_GOOGLE_EXPECTED_EMAIL || 'mailtoprabhat72@gmail.com').trim().toLowerCase();\n"
        "  if (platform === 'google') {\n"
        "    if (!s3Configured || !s3.s3AccessKey || !s3.s3SecretKey) {\n"
        "      console.error('[provision-login] Google authenticated provisioning requires the scoped userdata S3 store.');\n"
        "      return 1;\n"
        "    }\n"
        "    if (!process.env.QUANTUM_GOOGLE_CLIENT_ID || !process.env.QUANTUM_GOOGLE_CLIENT_SECRET || !process.env.QUANTUM_AI_ATTEST_SCRIPT) {\n"
        "      console.error('[provision-login] Same-context Google OIDC client and Quantum-AI Keychain attestation helper are required.');\n"
        "      return 1;\n"
        "    }\n"
        "  }\n",
        "provisioner authenticated identity prerequisites",
    )
    provision = replace_once(
        provision,
        "  const status = await provisionLogin({ platform, profileDir, timeoutMs, keepOpenMs: 2000 });\n",
        "  const status = await provisionLogin({\n"
        "    platform, profileDir, timeoutMs, keepOpenMs: 2000,\n"
        "    onAuthenticated: platform === 'google' ? async (page) => {\n"
        "      const identity = await verifyGoogleIdentityInProvisioningContext(page, expectedEmail);\n"
        "      const python = process.env.QUANTUM_AI_PYTHON || 'python3';\n"
        "      const helper = process.env.QUANTUM_AI_ATTEST_SCRIPT as string;\n"
        "      const attestation = spawnSync(python, [helper], {\n"
        "        input: JSON.stringify({ profile_dir: profileDir, email: identity.email, sub: identity.sub }),\n"
        "        encoding: 'utf8', env: process.env, timeout: 30_000,\n"
        "      });\n"
        "      if (attestation.error || attestation.status !== 0) {\n"
        "        throw new Error('Quantum-AI could not create the protected Google identity receipt in macOS Keychain.');\n"
        "      }\n"
        "      const receipt = JSON.parse(readFileSync(join(profileDir, 'QuantumAI', 'identity.json'), 'utf8'));\n"
        "      if (typeof receipt.profile_generation !== 'string' || !receipt.profile_generation) {\n"
        "        throw new Error('Quantum-AI identity receipt is missing its profile generation.');\n"
        "      }\n"
        "      return { ...identity, profile_generation: receipt.profile_generation };\n"
        "    } : undefined,\n"
        "  });\n",
        "provisioner same-context OAuth flow",
    )

    store = replace_once(
        store,
        "  'Default/Web Data',\n",
        "  'Default/Web Data',\n  'QuantumAI/identity.json',\n",
        "auth-essential Google identity receipt",
    )

    validate = replace_once(
        validate,
        "import type { Page } from 'playwright';\n",
        "import type { Page } from 'playwright';\nimport { readFileSync } from 'node:fs';\nimport { join } from 'node:path';\n",
        "identity validation imports",
    )
    validate = replace_once(
        validate,
        "export async function validateLoggedIn(page: Page, platform: AuthPlatform): Promise<LoginStatus> {\n",
        "export async function validateLoggedIn(\n"
        "  page: Page,\n"
        "  platform: AuthPlatform,\n"
        "  profileDir?: string,\n"
        "  expectedIdentity?: { email: string; sub: string; profile_generation?: string },\n"
        "): Promise<LoginStatus> {\n",
        "identity validation signature",
    )
    validate = replace_once(
        validate,
        "  const hasAuthCookie = AUTH_COOKIES[platform].some((n) => cookies.some((c) => c.name === n && !!c.value));\n\n  const loggedIn = !signedOut && hasAuthCookie;\n",
        "  const hasAuthCookie = AUTH_COOKIES[platform].some((n) => cookies.some((c) => c.name === n && !!c.value));\n"
        "  let identityOk = true;\n"
        "  if (platform === 'google' && expectedIdentity) {\n"
        "    try {\n"
        "      const dir = profileDir || process.env.BROWSER_DATA_DIR || '/tmp/browser-data';\n"
        "      const receipt = JSON.parse(readFileSync(join(dir, 'QuantumAI', 'identity.json'), 'utf8'));\n"
        "      const expectedEmail = expectedIdentity.email.trim().toLowerCase();\n"
        "      identityOk = receipt.version === 1 && receipt.issuer === 'https://accounts.google.com' &&\n"
        "        receipt.email_verified === true && String(receipt.email || '').toLowerCase() === expectedEmail &&\n"
        "        receipt.sub === expectedIdentity.sub && typeof receipt.profile_generation === 'string' && !!receipt.profile_generation &&\n        (!expectedIdentity.profile_generation || receipt.profile_generation === expectedIdentity.profile_generation);\n"
        "      const bodyText = await page.locator('body').innerText({ timeout: 5000 });\n"
        "      const visibleEmails = Array.from(new Set((bodyText.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,}/gi) || []).map((value) => value.toLowerCase())));\n"
        "      identityOk = identityOk && visibleEmails.length === 1 && visibleEmails[0] === expectedEmail;\n"
        "    } catch { identityOk = false; }\n"
        "  }\n\n"
        "  const loggedIn = !signedOut && hasAuthCookie && identityOk;\n",
        "identity validation decision gate",
    )

    # Keep the ephemeral profile path with the browser session. Identity is
    # checked only after @vexa/join navigates to Google Meet and verifies Google
    # Account in this same persistent context.
    bridge = replace_once(
        bridge,
        "export interface BrowserSession {\n  context: BrowserContext;\n  page: Page;\n",
        "export interface BrowserSession {\n  context: BrowserContext;\n  page: Page;\n  dataDir: string;\n",
        "browser session profile path",
    )
    bridge = replace_once(
        bridge,
        "  return {\n    context,\n    page,\n    async close() {\n",
        "  return {\n    context,\n    page,\n    dataDir,\n    async close() {\n",
        "browser session profile path return",
    )

    join_index = replace_once(
        join_index,
        "  authenticated?: boolean;\n",
        "  authenticated?: boolean;\n  /** Runs after Google Meet navigation and before any join interaction. */\n  onGooglePageReady?: (page: Page) => Promise<void>;\n",
        "Google post-navigation identity callback option",
    )
    join_index = replace_once(
        join_index,
        "    authenticated: opts.authenticated,\n",
        "    authenticated: opts.authenticated,\n    onGooglePageReady: opts.onGooglePageReady,\n",
        "Google post-navigation identity callback propagation",
    )
    join_google = replace_once(
        join_google,
        "  await page.goto(navUrl, { waitUntil: \"domcontentloaded\" });\n  await page.bringToFront();\n",
        "  await page.goto(navUrl, { waitUntil: \"domcontentloaded\" });\n  await page.bringToFront();\n"
        "  if (botConfig.authenticated) {\n"
        "    if (typeof botConfig.onGooglePageReady !== 'function') {\n"
        "      throw new Error('Authenticated Google Meet join requires a post-navigation identity check.');\n"
        "    }\n"
        "    await botConfig.onGooglePageReady(page);\n"
        "  }\n",
        "Google post-navigation identity gate",
    )
    join_session_test = replace_once(
        join_session_test,
        "  uiInteractionMode: 'synthetic', // no XTEST layer in the fabricated page\n",
        "  uiInteractionMode: 'synthetic', // no XTEST layer in the fabricated page\n"
        "  // This suite tests the lobby guard after the separate authenticated identity gate succeeds.\n"
        "  onGooglePageReady: async () => {},\n",
        "authenticated identity gate test fixture",
    )
    join_driver = replace_once(
        join_driver,
        "import type { Page } from '@vexa/remote-browser';\n",
        "import type { Page } from '@vexa/remote-browser';\nimport { validateLoggedIn } from '@vexa/remote-browser';\n",
        "join driver identity validator import",
    )
    join_driver = replace_once(
        join_driver,
        "  page: Page, inv: Invocation, now: () => number = Date.now,\n): JoinDriver {\n",
        "  page: Page, inv: Invocation, now: () => number = Date.now, dataDir?: string,\n): JoinDriver {\n",
        "join driver profile path parameter",
    )
    join_driver = replace_once(
        join_driver,
        "          authenticated: inv.authenticated,            // join as a signed-in user (persistent context)\n",
        "          authenticated: inv.authenticated,            // join as a signed-in user (persistent context)\n"
        "          onGooglePageReady: async (googlePage: Page) => {\n"
        "            if (!inv.authenticated) return;\n"
        "            const expectedEmail = (process.env.QUANTUM_GOOGLE_EXPECTED_EMAIL || '').trim().toLowerCase();\n"
        "            const expectedSub = (process.env.QUANTUM_GOOGLE_EXPECTED_SUB || '').trim();\n"
        "            const expectedGeneration = (process.env.QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION || '').trim();\n"
        "            if (expectedEmail !== 'mailtoprabhat72@gmail.com' || !expectedSub || !expectedGeneration || !dataDir) {\n"
        "              throw new Error('Authenticated Google identity configuration or restored profile path is missing; refusing to join.');\n"
        "            }\n"
        "            const meetingUrl = googlePage.url();\n"
        "            await googlePage.goto('https://myaccount.google.com/', { waitUntil: 'domcontentloaded', timeout: 60000 });\n"
        "            const identityStatus = await validateLoggedIn(googlePage, 'google', dataDir, { email: expectedEmail, sub: expectedSub, profile_generation: expectedGeneration });\n"
        "            if (!identityStatus.loggedIn) {\n"
        "              throw new Error('Restored Vexa browser profile identity could not be verified after Google navigation; refusing to join. ' + identityStatus.detail);\n"
        "            }\n"
        "            await googlePage.goto(meetingUrl, { waitUntil: 'domcontentloaded', timeout: 60000 });\n"
        "            await googlePage.bringToFront();\n"
        "          },\n",
        "join driver same-context post-navigation identity callback",
    )
    bot_index = replace_once(
        bot_index,
        "    join = createBrowserJoinDriver(session.page, inv);\n",
        "    join = createBrowserJoinDriver(session.page, inv, Date.now, session.dataDir);\n",
        "join driver profile path wiring",
    )

    service = replace_once(
        service,
        '    authenticated = env_flag("BOT_AUTHENTICATED", False)\n',
        '    authenticated = env_flag("BOT_AUTHENTICATED", False)\n    auth_identity_env: dict[str, str] = {}\n',
        "authenticated identity env init",
    )
    marker = "    # 2c. continue_meeting (P3c): reuse a TERMINAL prior meeting row if asked."
    identity_gate = (
        '    if authenticated:\n'
        '        expected_email = (os.getenv("QUANTUM_GOOGLE_EXPECTED_EMAIL") or "").strip().lower()\n'
        '        expected_sub = (os.getenv("QUANTUM_GOOGLE_EXPECTED_SUB") or "").strip()\n'
        '        expected_generation = (os.getenv("QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION") or "").strip()\n'
        '        if expected_email != "mailtoprabhat72@gmail.com" or not expected_sub or not expected_generation:\n'
        '            raise AuthSessionNotConfigured(\n'
        '                "Authenticated Google mode requires a verified same-browser OIDC identity receipt."\n'
        '            )\n'
        '        auth_identity_env = {\n'
        '            "QUANTUM_GOOGLE_EXPECTED_EMAIL": expected_email,\n'
        '            "QUANTUM_GOOGLE_EXPECTED_SUB": expected_sub,\n'
        '            "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION": expected_generation,\n'
        '        }\n\n'
    )
    if service.count(marker) != 1:
        raise PatchError("Expected one bot-spawn identity gate insertion point.")
    service = service.replace(marker, identity_gate + marker, 1)
    service = replace_once(
        service,
        '        callback_url=f"{meeting_api_url}/runtime/callback",\n',
        '        callback_url=f"{meeting_api_url}/runtime/callback",\n        extra_env=auth_identity_env,\n',
        "bot workload identity environment",
    )

    # The upstream Compose file repeats BOT_S3_* in storage-init and meeting-api.
    # Only meeting-api needs the expected identity; storage-init must not receive it.
    meeting_start = compose.find("\n  meeting-api:\n")
    if meeting_start < 0:
        raise PatchError("Could not locate the meeting-api Compose service.")
    section_start = meeting_start + len("\n  meeting-api:\n")
    next_match = re.search(r"\n  [A-Za-z0-9_.-]+:\n", compose[section_start:])
    next_service = section_start + next_match.start() if next_match else len(compose)
    meeting_section = compose[meeting_start:next_service]
    secret_line = "      - BOT_S3_SECRET_KEY=" + chr(36) + "{BOT_S3_SECRET_KEY:-}\n"
    meeting_section = replace_once(
        meeting_section,
        secret_line,
        secret_line
        + "      - QUANTUM_GOOGLE_EXPECTED_EMAIL=" + chr(36) + "{QUANTUM_GOOGLE_EXPECTED_EMAIL:-}\n"
        + "      - QUANTUM_GOOGLE_EXPECTED_SUB=" + chr(36) + "{QUANTUM_GOOGLE_EXPECTED_SUB:-}\n"
        + "      - QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION=" + chr(36) + "{QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION:-}\n",
        "meeting-api expected Google identity environment",
    )
    compose = compose[:meeting_start] + meeting_section + compose[next_service:]

    module_path = root / IDENTITY_MODULE
    module_path.parent.mkdir(parents=True, exist_ok=True)
    module_path.write_text(module_source.read_text(encoding="utf-8"), encoding="utf-8")
    test_path = root / IDENTITY_TEST
    test_path.write_text(test_source.read_text(encoding="utf-8"), encoding="utf-8")
    package["scripts"]["test"] = package.get("scripts", {}).get("test", "")
    if "identity.smoke.test.ts" not in package["scripts"]["test"]:
        package["scripts"]["test"] += " && tsx src/identity.smoke.test.ts"
    (root / TARGETS["remote_package"]).write_text(json.dumps(package, indent=2) + "\n", encoding="utf-8")

    updates = {
        "login": login, "provision": provision, "session_store": store,
        "validate": validate, "capture_bridge": bridge,
        "join_index": join_index, "join_google": join_google,
        "join_session_test": join_session_test,
        "join_driver": join_driver, "bot_index": bot_index,
        "meeting_service": service, "compose": compose,
    }
    for key, content in updates.items():
        (root / TARGETS[key]).write_text(content, encoding="utf-8")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vexa-dir", required=True, type=Path)
    parser.add_argument("--module-file", required=True, type=Path)
    parser.add_argument("--test-file", required=True, type=Path)
    parser.add_argument("--check-only", action="store_true")
    ns = parser.parse_args()
    try:
        root = ns.vexa_dir.resolve()
        verify_tag(root)
        if ns.check_only:
            checks = [
                (root / IDENTITY_MODULE).is_file(),
                (root / IDENTITY_TEST).is_file(),
                "onAuthenticated?: (page: Page)" in read(root, "login"),
                "verifyGoogleIdentityInProvisioningContext" in read(root, "provision"),
                "QuantumAI/identity.json" in read(root, "session_store"),
                "expectedIdentity?: { email: string; sub: string; profile_generation?: string }" in read(root, "validate"),
                "dataDir: string;" in read(root, "capture_bridge"),
                "onGooglePageReady?: (page: Page)" in read(root, "join_index"),
                "await botConfig.onGooglePageReady(page)" in read(root, "join_google"),
                "onGooglePageReady: async () => {}" in read(root, "join_session_test"),
                "validateLoggedIn(googlePage, 'google', dataDir" in read(root, "join_driver"),
                "createBrowserJoinDriver(session.page, inv, Date.now, session.dataDir)" in read(root, "bot_index"),
                "validateLoggedIn(page, 'google', dataDir" not in read(root, "capture_bridge"),
                "QUANTUM_GOOGLE_EXPECTED_SUB" in read(root, "meeting_service"),
                "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION" in read(root, "meeting_service"),
                "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION" in read(root, "compose"),
            ]
            join_google_text = read(root, "join_google")
            join_driver_text = read(root, "join_driver")
            navigation_order_ok = (
                join_google_text.index("await page.goto(navUrl") <
                join_google_text.index("await botConfig.onGooglePageReady(page)") <
                join_google_text.index("await callJoiningCallback(botConfig)")
            )
            account_verification_order_ok = (
                join_driver_text.index("await googlePage.goto('https://myaccount.google.com/'") <
                join_driver_text.index("validateLoggedIn(googlePage, 'google', dataDir") <
                join_driver_text.index("await googlePage.goto(meetingUrl")
            )
            if not all(checks) or not navigation_order_ok or not account_verification_order_ok:
                raise PatchError("Same-browser Google identity patch is incomplete or runs before Google navigation.")
        else:
            apply(root, ns.module_file, ns.test_file)
        print("PASS: same-context Google OIDC provisioning and restored-profile identity gates are installed.")
        return 0
    except (PatchError, OSError, ValueError, subprocess.SubprocessError) as exc:
        print("FAIL: " + str(exc))
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
