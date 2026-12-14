#!/usr/bin/env python3
"""Human-controlled same-browser Google OIDC provisioning for the pinned Vexa Compose profile."""
from __future__ import annotations

import argparse
import os
import re
import json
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


def set_compose_env_values(path: Path, updates: dict[str, str]) -> None:
    """Atomically update Compose env keys without clobbering unrelated configuration."""
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("Vexa Compose .env must be a regular, non-symlink file.")
    lines = path.read_text(encoding="utf-8").splitlines()
    for key, value in updates.items():
        matches = [index for index, line in enumerate(lines) if line.split("=", 1)[0].strip() == key]
        if len(matches) > 1:
            raise RuntimeError("Vexa Compose .env contains duplicate " + key + " entries; refusing an ambiguous update.")
        entry = key + "=" + value
        if matches:
            lines[matches[0]] = entry
        else:
            lines.append(entry)
    temporary = path.with_name("." + path.name + ".quantum-ai.tmp")
    if temporary.exists() or temporary.is_symlink():
        raise RuntimeError("A temporary Compose env update already exists; inspect it before retrying.")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def set_compose_env_value(path: Path, key: str, value: str) -> None:
    set_compose_env_values(path, {key: value})


def prepare_vexa_patches(repo_root: Path, vexa_dir: Path, env: dict[str, str]) -> None:
    transparent = repo_root / "scripts" / "patch-vexa-transparent-browser.py"
    cleaner = repo_root / "scripts" / "clean-vexa-browser-dependencies.py"
    identity = repo_root / "scripts" / "patch-vexa-google-identity.py"
    extra_network = repo_root / "scripts" / "patch-vexa-docker-extra-network.py"
    module = repo_root / "scripts" / "vexa-identity-provisioning-module.ts"
    test = repo_root / "scripts" / "vexa-identity-smoke-test.ts"
    identity_args = [
        sys.executable, str(identity), "--vexa-dir", str(vexa_dir),
        "--module-file", str(module), "--test-file", str(test),
    ]
    transparent_args = [sys.executable, str(transparent), "--vexa-dir", str(vexa_dir)]
    cleaner_args = [sys.executable, str(cleaner), "--vexa-dir", str(vexa_dir)]
    extra_network_args = [sys.executable, str(extra_network), "--vexa-dir", str(vexa_dir)]

    identity_check = subprocess.run(identity_args + ["--check-only"], cwd=str(repo_root), env=env, check=False)
    transparent_check = subprocess.run(transparent_args + ["--check-only"], cwd=str(repo_root), env=env, check=False)
    extra_network_check = subprocess.run(extra_network_args + ["--check-only"], cwd=str(repo_root), env=env, check=False)
    if identity_check.returncode == 0 and transparent_check.returncode == 0:
        if extra_network_check.returncode != 0:
            print("Applying the isolated DockerBackend extra-network patch to the already-patched pinned checkout...")
            result = subprocess.run(extra_network_args, cwd=str(repo_root), env=env, check=False)
            if result.returncode:
                raise RuntimeError("Pinned Vexa DockerBackend network patch failed; make login was not started.")
            verify = subprocess.run(extra_network_args + ["--check-only"], cwd=str(repo_root), env=env, check=False)
            if verify.returncode:
                raise RuntimeError("Pinned Vexa DockerBackend network patch failed verification.")
        print("Pinned Vexa source has the identity, transparent-browser and extra-network patches.")
        return

    status = subprocess.run(
        ["git", "-C", str(vexa_dir), "status", "--porcelain"],
        text=True, capture_output=True, check=False, timeout=10,
    )
    if status.returncode:
        raise RuntimeError("Could not inspect Vexa checkout state before applying patches.")
    if status.stdout.strip():
        raise RuntimeError(
            "Vexa checkout has unrecognized local modifications. Refusing to overwrite them; "
            "use a fresh clean v0.12.28 checkout and preserve this directory."
        )

    print("Applying the pinned transparent-browser patch before Google profile login...")
    for command in (transparent_args, transparent_args, cleaner_args, identity_args, extra_network_args):
        result = subprocess.run(command, cwd=str(repo_root), env=env, check=False)
        if result.returncode:
            raise RuntimeError("Pinned Vexa source patching failed; make login was not started.")
    for command in (transparent_args + ["--check-only"], identity_args + ["--check-only"], extra_network_args + ["--check-only"]):
        result = subprocess.run(command, cwd=str(repo_root), env=env, check=False)
        if result.returncode:
            raise RuntimeError("Patched Vexa source failed its check-only verification; make login was not started.")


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
        extra_network_name = values.get("DOCKER_EXTRA_NETWORK", "").strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", extra_network_name):
            raise RuntimeError("DOCKER_EXTRA_NETWORK must name an explicitly selected local Docker network.")
        if not 1024 <= host_port <= 65535:
            raise RuntimeError("STORAGE_HOST_PORT is invalid.")

        docker_check = subprocess.run(["docker", "info"], text=True, capture_output=True, check=False, timeout=20)
        if docker_check.returncode:
            raise RuntimeError("Docker Desktop must be running before authenticated Vexa provisioning can continue.")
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
            "DOCKER_EXTRA_NETWORK": extra_network_name,
            "PYTHONPATH": str(repo_root / "src") + os.pathsep + os.environ.get("PYTHONPATH", ""),
        })

        prepare_vexa_patches(repo_root, vexa_dir, env)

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

        bot_image = "quantum-ai/vexa-bot:v0.12.28-authenticated"
        runtime_image = "quantum-ai/vexa-runtime:v0.12.28-stt-network"
        build_env = dict(env)
        build_env["RUNTIME_IMAGE"] = runtime_image
        print("Building the patched Vexa runtime image (fail-closed Docker network attachment)...")
        runtime_build = subprocess.run(
            ["docker", "compose", "build", "runtime"],
            cwd=str(compose_dir), env=build_env, check=False, timeout=1800,
        )
        if runtime_build.returncode:
            raise RuntimeError("Patched Vexa runtime image build failed; Compose image references were not changed.")

        print("Building the patched Vexa join environment and authenticated bot image...")
        bot_build = subprocess.run(
            ["make", "-C", str(compose_dir), "bot", "BOT_IMAGE=" + bot_image],
            cwd=str(vexa_dir), env=build_env, check=False, timeout=1800,
        )
        if bot_build.returncode:
            raise RuntimeError("Patched Vexa bot image build failed; Compose image references were not changed.")

        rendered = subprocess.run(
            ["docker", "compose", "config", "--format", "json"],
            cwd=str(compose_dir), env=build_env, text=True, capture_output=True,
            check=False, timeout=30,
        )
        if rendered.returncode:
            raise RuntimeError("Patched Vexa Compose configuration did not validate; image references were not changed.")
        try:
            runtime_service = json.loads(rendered.stdout)["services"]["runtime"]
            runtime_env = runtime_service.get("environment", {})
            if isinstance(runtime_env, list):
                runtime_env = dict(item.split("=", 1) for item in runtime_env if isinstance(item, str) and "=" in item)
        except (json.JSONDecodeError, KeyError, TypeError):
            raise RuntimeError("Rendered Vexa runtime configuration is invalid; image references were not changed.") from None
        if runtime_service.get("image") != runtime_image or runtime_env.get("DOCKER_EXTRA_NETWORK") != extra_network_name:
            raise RuntimeError("Rendered Compose runtime image/network contract does not match the requested build; image references were not changed.")

        set_compose_env_values(env_file, {
            "BROWSER_IMAGE": bot_image,
            "RUNTIME_IMAGE": runtime_image,
        })
        print("PASS: Compose selects the verified local runtime and authenticated bot images.")
        print("No Vexa Compose service was started or restarted by this provisioning command.")
        return 0
    except (GoogleOAuthError, VexaComposePreflightError, OSError, ValueError, subprocess.SubprocessError, RuntimeError) as exc:
        print("FAIL: authenticated Vexa profile provisioning refused (" + type(exc).__name__ + "): " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
