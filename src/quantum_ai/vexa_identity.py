"""Verify the Keychain-signed identity receipt provisioned in the Vexa browser context."""
from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import keyring

from .google_oauth import EXPECTED_GOOGLE_EMAIL, GoogleOAuthError, GoogleTokenProvider

KEYRING_SERVICE = "quantum-ai-vexa-profile"
KEYRING_ACCOUNT = "founder-receipt-hmac-key"
RECEIPT_MAX_AGE = timedelta(days=90)


class VexaIdentityError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class VexaGoogleIdentity:
    email: str
    subject: str
    profile_generation: str
    issued_at: str


def _canonical(payload: dict[str, Any]) -> bytes:
    unsigned = {k: v for k, v in payload.items() if k != "signature"}
    return json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def verify_identity_receipt(
    receipt: dict[str, Any],
    *,
    expected_email: str = EXPECTED_GOOGLE_EMAIL,
    expected_subject: str | None = None,
    expected_profile_generation: str | None = None,
    provider: GoogleTokenProvider | None = None,
) -> VexaGoogleIdentity:
    if not isinstance(receipt, dict) or receipt.get("version") != 1:
        raise VexaIdentityError("Vexa browser identity receipt is missing or unsupported.")
    email = receipt.get("email")
    subject = receipt.get("sub")
    generation = receipt.get("profile_generation")
    issued_at = receipt.get("issued_at")
    signature = receipt.get("signature")
    if receipt.get("issuer") != "https://accounts.google.com" or receipt.get("email_verified") is not True:
        raise VexaIdentityError("Vexa receipt does not contain a verified Google identity.")
    if not isinstance(email, str) or email.casefold() != expected_email.casefold():
        raise VexaIdentityError("Vexa browser profile belongs to a different Google email.")
    if not isinstance(subject, str) or not subject or (expected_subject and subject != expected_subject):
        raise VexaIdentityError("Vexa browser profile Google subject is missing or mismatched.")
    if not isinstance(generation, str) or not generation or not isinstance(issued_at, str):
        raise VexaIdentityError("Vexa browser profile generation metadata is invalid.")
    if expected_profile_generation is not None and generation != expected_profile_generation:
        raise VexaIdentityError("Vexa browser profile generation is stale or replaced.")
    try:
        issued = datetime.fromisoformat(issued_at.replace("Z", "+00:00"))
        if issued.tzinfo is None or issued.utcoffset() is None:
            raise ValueError("timezone required")
        age = datetime.now(timezone.utc) - issued.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        raise VexaIdentityError("Vexa browser profile receipt timestamp is invalid.") from None
    if age < timedelta(minutes=-5) or age > RECEIPT_MAX_AGE:
        raise VexaIdentityError("Vexa browser identity receipt is stale or not yet valid; re-provision the profile.")
    if not isinstance(signature, str) or len(signature) != 64:
        raise VexaIdentityError("Vexa browser identity receipt signature is missing.")

    try:
        from .siwc import _assert_secure_keyring
        _assert_secure_keyring()
        key = keyring.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
    except Exception:
        raise VexaIdentityError("Vexa identity signing key could not be read from macOS Keychain.") from None
    if not key:
        raise VexaIdentityError("Vexa identity signing key is missing from macOS Keychain.")
    expected = hmac.new(key.encode("utf-8"), _canonical(receipt), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise VexaIdentityError("Vexa browser identity receipt signature is invalid.")

    try:
        identity_provider = provider or GoogleTokenProvider.from_vault()
        verified = identity_provider.verify_identity()
    except Exception:
        raise VexaIdentityError("Google OAuth identity could not be revalidated from macOS Keychain.") from None
    if verified["email"].casefold() != email.casefold() or verified["sub"] != subject:
        raise VexaIdentityError("Vexa browser identity does not match the current verified Google OAuth identity.")
    return VexaGoogleIdentity(email.casefold(), subject, generation, issued_at)


def verify_identity_receipt_file(path: str | Path, **kwargs: Any) -> VexaGoogleIdentity:
    receipt_path = Path(path).expanduser()
    try:
        payload = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise VexaIdentityError("Vexa browser identity receipt file is missing or invalid.") from None
    return verify_identity_receipt(payload, **kwargs)
