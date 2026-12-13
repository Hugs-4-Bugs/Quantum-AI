#!/usr/bin/env python3
"""Human-controlled same-browser Google OIDC provisioning for the pinned Vexa Compose profile."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from quantum_ai.google_oauth import EXPECTED_GOOGLE_EMAIL, GoogleOAuthError, GoogleTokenProvider
from quantum_ai.vexa_compose_preflight import (
    VexaComposePreflightError,
    validate_authenticated_env,
    verify_compose_storage_ready,
    verify_s3_identity_receipt,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vexa-dir", default=str(Path.home() / ".local/share/quantum-ai/vexa-compose-v0.12.28"))
    parser.add_argument(
        "--profile-dir",
        default=str(Path.home() / "Library/Application Support/Quantum-AI/VexaAuthenticatedProfile"),
    )
    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parents[1]
    vexa_dir = Path(args.vexa_dir).expanduser().resolve()
    compose_dir = vexa_dir / "deploy" / "compose"
    env_file = compose_dir / ".env"

    try:
        tag = subprocess.run(
            ["git", "-C", str(vexa_dir), "describe", "--tags", "--exact-match", "HEAD"],
            text=True, capture_output=True, check=False, timeout=10,
        )
        if tag.returncode or tag.stdout.strip() != "v0.12.28":
            raise RuntimeError("Vexa source must be pinned exactly to v0.12.28.")
        if not env_file.is_file():
            raise RuntimeError("Vexa Compose .env is missing; prepare and configure the Compose deployment first.")
        os.chmod(env_file, 0o600)
        from quantum_ai.vexa_compose_preflight import parse_env_file
        values = parse_env_file(env_file)
        validate_authenticated_env(values)
        verify_compose_storage_ready(vexa_dir)
        host_port = int(values.get("STORAGE_HOST_PORT", "18900"))
        if not 1024 <= host_port <= 65535:
            raise RuntimeError("STORAGE_HOST_PORT is invalid.")

        provider = GoogleTokenProvider.from_vault()
        identity = provider.verify_identity()
        if identity["email"].casefold() != EXPECTED_GOOGLE_EMAIL:
            raise RuntimeError("Existing Keychain Google OAuth identity does not match the approved founder account.")

        profile_dir = Path(args.profile_dir).expanduser()
        profile_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if profile_dir.is_symlink() or not profile_dir.is_dir():
            raise RuntimeError("Vexa browser profile path is not a safe directory.")
        os.chmod(profile_dir, 0o700)

        env = dict(os.environ)
        env.update({
            "AUTH_PLATFORM": "google",
            "LOGIN_PROFILE_DIR": str(profile_dir.resolve()),
            "BOT_AUTHENTICATED": "true",
            "BOT_USERDATA_S3_PATH": values["BOT_USERDATA_S3_PATH"],
            "BOT_S3_ENDPOINT": f"http://127.0.0.1:{host_port}",
            "BOT_S3_BUCKET": values["BOT_S3_BUCKET"],
            "BOT_S3_ACCESS_KEY": values["BOT_S3_ACCESS_KEY"],
            "BOT_S3_SECRET_KEY": values["BOT_S3_SECRET_KEY"],
            "QUANTUM_GOOGLE_CLIENT_ID": provider.client_id,
            "QUANTUM_GOOGLE_CLIENT_SECRET": provider.client_secret,
            "QUANTUM_GOOGLE_EXPECTED_EMAIL": identity["email"],
            "QUANTUM_AI_ATTEST_SCRIPT": str(repo_root / "scripts" / "attest-vexa-google-profile.py"),
            "QUANTUM_AI_PYTHON": sys.executable,
            "QUANTUM_AI_ROOT": str(repo_root),
            "QUANTUM_VEXA_COMPOSE_DIR": str(vexa_dir),
            "PYTHONPATH": str(repo_root / "src") + os.pathsep + os.environ.get("PYTHONPATH", ""),
        })

        print("Installing the pinned Vexa remote-browser provisioning dependencies...")
        install = subprocess.run(
            ["pnpm", "install", "--filter", "@vexa/remote-browser...", "--no-frozen-lockfile"],
            cwd=str(vexa_dir), env=env, check=False,
        )
        if install.returncode:
            raise RuntimeError("Vexa remote-browser dependency installation failed.")

        print("Opening the dedicated Vexa browser. Sign in and select the approved Google account when prompted.")
        print("A second Google OIDC check will run in that same browser context before the profile is uploaded.")
        login = subprocess.run(["make", "login"], cwd=str(vexa_dir), env=env, check=False)
        if login.returncode:
            raise RuntimeError("Human-controlled Vexa Google profile provisioning did not complete.")

        stored = verify_s3_identity_receipt(vexa_dir)
        if stored.subject != identity["sub"] or stored.email != identity["email"]:
            raise RuntimeError("Uploaded Vexa identity receipt does not match the existing Keychain Google identity.")
        print("PASS: same-browser Google OIDC identity receipt is signed, stored in the profile and verified from the scoped userdata bucket.")
        print("No Vexa Compose service was started or restarted by this provisioning command.")
        return 0
    except (GoogleOAuthError, VexaComposePreflightError, OSError, ValueError, subprocess.SubprocessError, RuntimeError) as exc:
        print("FAIL: authenticated Vexa profile provisioning refused (" + type(exc).__name__ + "): " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
