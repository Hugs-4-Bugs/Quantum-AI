#!/usr/bin/env python3
"""Create a signed identity receipt inside the exact Vexa provisioning browser profile."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import keyring

from quantum_ai.google_oauth import EXPECTED_GOOGLE_EMAIL, GoogleTokenProvider
from quantum_ai.siwc import _assert_secure_keyring

KEYRING_SERVICE = "quantum-ai-vexa-profile"
KEYRING_ACCOUNT = "founder-receipt-hmac-key"


def _signing_key() -> bytes:
    _assert_secure_keyring()
    value = keyring.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
    if not value:
        value = secrets.token_urlsafe(48)
        _assert_secure_keyring()
        keyring.set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, value)
    return value.encode("utf-8")


def _canonical(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _write_receipt(profile_dir: Path, email: str, subject: str) -> dict:
    profile_dir = profile_dir.expanduser().resolve(strict=True)
    if not profile_dir.is_dir():
        raise RuntimeError("Provisioned browser profile directory is invalid.")
    email = email.strip().casefold()
    if email != EXPECTED_GOOGLE_EMAIL:
        raise RuntimeError("Provisioned browser identity is not the approved Google account.")
    if not subject or len(subject) > 512 or any(ch.isspace() for ch in subject):
        raise RuntimeError("Google OIDC stable subject is invalid.")

    provider = GoogleTokenProvider.from_vault()
    verified = provider.verify_identity()
    if verified["email"].casefold() != email or verified["sub"] != subject:
        raise RuntimeError("Same-browser OIDC identity does not match the existing verified Google account.")

    payload = {
        "version": 1,
        "issuer": "https://accounts.google.com",
        "email": email,
        "email_verified": True,
        "sub": subject,
        "profile_generation": str(uuid.uuid4()),
        "issued_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    signature = hmac.new(_signing_key(), _canonical(payload), hashlib.sha256).hexdigest()
    receipt = {**payload, "signature": signature}

    identity_dir = profile_dir / "QuantumAI"
    identity_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(identity_dir, 0o700)
    target = identity_dir / "identity.json"
    fd, temp_name = tempfile.mkstemp(prefix=".identity-", suffix=".tmp", dir=identity_dir)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(receipt, handle, sort_keys=True, separators=(",", ":"))
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, target)
        os.chmod(target, 0o600)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
    return receipt


def _update_compose_env(compose_dir: str | None, email: str, subject: str, profile_generation: str) -> None:
    if not compose_dir:
        return
    env_path = Path(compose_dir).expanduser().resolve() / "deploy" / "compose" / ".env"
    if not env_path.is_file():
        raise RuntimeError("Pinned Vexa Compose .env is missing; identity receipt was not synced.")
    lines = env_path.read_text(encoding="utf-8").splitlines()
    updates = {
        "QUANTUM_GOOGLE_EXPECTED_EMAIL": email,
        "QUANTUM_GOOGLE_EXPECTED_SUB": subject,
        "QUANTUM_GOOGLE_EXPECTED_PROFILE_GENERATION": profile_generation,
    }
    found = set()
    result = []
    for line in lines:
        stripped = line.strip()
        key = stripped.split("=", 1)[0].strip() if "=" in stripped else ""
        if key in updates:
            result.append(key + "=" + updates[key])
            found.add(key)
        else:
            result.append(line)
    for key, value in updates.items():
        if key not in found:
            result.append(key + "=" + value)
    fd, temp_name = tempfile.mkstemp(prefix=".quantum-env-", dir=env_path.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("\n".join(result) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, env_path)
        os.chmod(env_path, 0o600)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        profile_dir = payload.get("profile_dir")
        email = payload.get("email")
        subject = payload.get("sub")
        if not all(isinstance(x, str) and x for x in (profile_dir, email, subject)):
            raise RuntimeError("Provisioning identity payload is incomplete.")
        receipt = _write_receipt(Path(profile_dir), email, subject)
        _update_compose_env(
            os.environ.get("QUANTUM_VEXA_COMPOSE_DIR"), receipt["email"], receipt["sub"],
            receipt["profile_generation"],
        )
        print("PASS: same-browser Google identity receipt signed in macOS Keychain and stored in the provisioned profile.")
        return 0
    except Exception as exc:
        print("FAIL: Vexa identity attestation refused (" + type(exc).__name__ + ").", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
