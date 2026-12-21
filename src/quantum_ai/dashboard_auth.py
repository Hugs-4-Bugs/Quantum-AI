"""One-request authorization contract for the native Quantum-AI dashboard bridge.

The native XPC broker is the only production signer. This module verifies its
short-lived Ed25519 request proofs at the Python HTTP boundary. It deliberately
contains no token issuance or persistent credential storage.
"""
from __future__ import annotations

import base64
import binascii
import re
import hashlib
import json
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlsplit

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

AUTHORIZATION_HEADER = "X-Quantum-AI-Authorization"
_PROTOCOL_PREFIX = b"quantum-ai-dashboard-request-v1\n"
MAX_AUTHORIZATION_HEADER_BYTES = 1024
MAX_TARGET_BYTES = 4096
DEFAULT_MAX_AGE_SECONDS = 15
DEFAULT_FUTURE_SKEW_SECONDS = 2
DEFAULT_MAX_NONCES = 4096

PROTECTED_ROUTES: dict[str, frozenset[str]] = {
    "GET": frozenset({
        "/api/sync-status",
        "/api/integrations/status",
        "/api/participant-roster",
        "/api/message",
        "/api/messages",
        "/api/reports",
        "/api/reports/detail",
        "/api/reports/download",
        "/api/snapshot",
    }),
    "POST": frozenset({
        "/api/integrations/hostinger/connect",
        "/api/integrations/hostinger/disconnect",
        "/api/integrations/google/connect",
        "/api/integrations/google/disconnect",
        "/api/refresh",
        "/api/attendance/delegate",
        "/api/attendance/delegate-email",
        "/api/attendance/revoke",
        "/api/reports/correct",
        "/api/reports/export",
    }),
}


class DashboardAuthorizationError(ValueError):
    """A protected dashboard request did not carry valid native authorization."""


def _b64url_decode(value: object, *, expected_length: int | None = None) -> bytes:
    if not isinstance(value, str) or not value or len(value) > 512:
        raise DashboardAuthorizationError("Malformed native authorization.")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value) or len(value) % 4 == 1:
        raise DashboardAuthorizationError("Malformed native authorization.")
    try:
        decoded = base64.b64decode(
            value + "=" * (-len(value) % 4), altchars=b"-_", validate=True,
        )
    except (binascii.Error, ValueError, TypeError) as exc:
        raise DashboardAuthorizationError("Malformed native authorization.") from exc
    if _b64url_encode(decoded) != value:
        raise DashboardAuthorizationError("Non-canonical native authorization.")
    if expected_length is not None and len(decoded) != expected_length:
        raise DashboardAuthorizationError("Malformed native authorization.")
    return decoded


def _b64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def decode_public_key(value: str) -> bytes:
    """Decode a canonical base64url-encoded raw Ed25519 public key."""
    return _b64url_decode(value, expected_length=32)


def _validate_target(method: str, target: str) -> None:
    if not isinstance(method, str) or method not in PROTECTED_ROUTES:
        raise DashboardAuthorizationError("Dashboard operation is not authorized.")
    if not isinstance(target, str) or not target or len(target.encode("utf-8")) > MAX_TARGET_BYTES:
        raise DashboardAuthorizationError("Malformed dashboard request target.")
    if any(ord(char) < 0x20 or ord(char) == 0x7F for char in target) or "#" in target:
        raise DashboardAuthorizationError("Malformed dashboard request target.")
    if not target.startswith("/") or target.startswith("//"):
        raise DashboardAuthorizationError("Malformed dashboard request target.")
    parsed = urlsplit(target)
    if parsed.scheme or parsed.netloc or parsed.fragment or parsed.path not in PROTECTED_ROUTES[method]:
        raise DashboardAuthorizationError("Dashboard operation is not authorized.")


def canonical_request_bytes(
    method: str, target: str, body: bytes, issued_at: int, nonce: bytes,
) -> bytes:
    """Return the exact versioned message the native XPC broker must sign."""
    _validate_target(method, target)
    if not isinstance(body, bytes):
        raise DashboardAuthorizationError("Request body must be bytes.")
    if isinstance(issued_at, bool) or not isinstance(issued_at, int) or issued_at < 0:
        raise DashboardAuthorizationError("Malformed native authorization timestamp.")
    if not isinstance(nonce, bytes) or len(nonce) != 16:
        raise DashboardAuthorizationError("Malformed native authorization nonce.")
    digest = hashlib.sha256(body).hexdigest().encode("ascii")
    return (
        _PROTOCOL_PREFIX
        + method.encode("ascii") + b"\n"
        + target.encode("utf-8") + b"\n"
        + digest + b"\n"
        + str(issued_at).encode("ascii") + b"\n"
        + _b64url_encode(nonce).encode("ascii")
    )


def encode_authorization_envelope(*, issued_at: int, nonce: bytes, signature: bytes) -> str:
    """Encode an XPC-signed proof for the HTTP Authorization header."""
    if isinstance(issued_at, bool) or not isinstance(issued_at, int) or issued_at < 0:
        raise DashboardAuthorizationError("Malformed native authorization timestamp.")
    if len(nonce) != 16 or len(signature) != 64:
        raise DashboardAuthorizationError("Malformed native authorization.")
    encoded = json.dumps(
        {"v": 1, "ts": issued_at, "nonce": _b64url_encode(nonce),
         "sig": _b64url_encode(signature)},
        separators=(",", ":"), sort_keys=True,
    ).encode("ascii")
    return _b64url_encode(encoded)


@dataclass(frozen=True)
class VerifiedDashboardRequest:
    method: str
    target: str
    issued_at: int
    nonce: str


class DashboardRequestVerifier:
    """Verify fresh, one-use request proofs issued by the trusted native XPC broker."""

    def __init__(
        self,
        public_key: bytes,
        *,
        max_age_seconds: int = DEFAULT_MAX_AGE_SECONDS,
        future_skew_seconds: int = DEFAULT_FUTURE_SKEW_SECONDS,
        max_nonces: int = DEFAULT_MAX_NONCES,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if not isinstance(public_key, bytes) or len(public_key) != 32:
            raise ValueError("The native dashboard verification key must be 32 raw bytes.")
        if max_age_seconds < 1 or future_skew_seconds < 0 or max_nonces < 1:
            raise ValueError("Invalid dashboard authorization limits.")
        self._key = Ed25519PublicKey.from_public_bytes(public_key)
        self._max_age = max_age_seconds
        self._future_skew = future_skew_seconds
        self._max_nonces = max_nonces
        self._clock = clock
        self._seen: OrderedDict[str, int] = OrderedDict()
        self._lock = threading.Lock()

    def verify(
        self, *, method: str, target: str, body: bytes, authorization: str,
    ) -> VerifiedDashboardRequest:
        _validate_target(method, target)
        if not isinstance(body, bytes):
            raise DashboardAuthorizationError("Request body must be bytes.")
        if not isinstance(authorization, str) or len(authorization.encode("utf-8")) > MAX_AUTHORIZATION_HEADER_BYTES:
            raise DashboardAuthorizationError("Missing or oversized native authorization.")

        raw = _b64url_decode(authorization)
        def reject_duplicate_keys(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise DashboardAuthorizationError("Malformed native authorization.")
                result[key] = value
            return result

        try:
            envelope = json.loads(raw.decode("ascii"), object_pairs_hook=reject_duplicate_keys)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DashboardAuthorizationError("Malformed native authorization.") from exc
        if not isinstance(envelope, dict) or set(envelope) != {"v", "ts", "nonce", "sig"}:
            raise DashboardAuthorizationError("Malformed native authorization.")
        if envelope["v"] != 1 or isinstance(envelope["v"], bool):
            raise DashboardAuthorizationError("Unsupported native authorization version.")
        issued_at = envelope["ts"]
        if isinstance(issued_at, bool) or not isinstance(issued_at, int) or issued_at < 0:
            raise DashboardAuthorizationError("Malformed native authorization timestamp.")
        nonce_raw = _b64url_decode(envelope["nonce"], expected_length=16)
        signature = _b64url_decode(envelope["sig"], expected_length=64)
        now = int(self._clock())
        if issued_at < now - self._max_age or issued_at > now + self._future_skew:
            raise DashboardAuthorizationError("Native authorization is stale or not yet valid.")

        message = canonical_request_bytes(method, target, body, issued_at, nonce_raw)
        try:
            self._key.verify(signature, message)
        except InvalidSignature as exc:
            raise DashboardAuthorizationError("Native caller proof is invalid.") from exc

        nonce = _b64url_encode(nonce_raw)
        with self._lock:
            cutoff = now - self._max_age
            expired = [key for key, seen_at in self._seen.items() if seen_at < cutoff]
            for key in expired:
                self._seen.pop(key, None)
            if nonce in self._seen:
                raise DashboardAuthorizationError("Native request proof has already been used.")
            if len(self._seen) >= self._max_nonces:
                raise DashboardAuthorizationError("Native authorization replay cache is full.")
            self._seen[nonce] = issued_at

        return VerifiedDashboardRequest(method, target, issued_at, nonce)
