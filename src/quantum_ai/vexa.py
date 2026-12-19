"""Local Vexa capture adapter for Google Meet. Capture/transcription only; no speech API."""
from __future__ import annotations

import ipaddress
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlparse

from .policy import Delegation, RuntimeReadiness, GateDecision, evaluate_join
from .siwc import SIWCError
from .vexa_identity import VexaGoogleIdentity

VEXA_SERVICE = "quantum-ai-vexa"
VEXA_ACCOUNT = "local-self-host"


class VexaError(RuntimeError):
    pass


class _RejectRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward the local Vexa API key to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None



@dataclass(frozen=True, slots=True)
class MeetingRef:
    platform: str
    native_meeting_id: str


def parse_google_meet_url(url: str) -> MeetingRef:
    if not isinstance(url, str):
        raise VexaError("Google Meet URL must be a string.")
    try:
        parsed = urlparse(url)
        port = parsed.port
    except ValueError:
        raise VexaError("Google Meet URL contains an invalid port.") from None
    if (parsed.scheme != "https" or parsed.hostname != "meet.google.com"
            or parsed.username is not None or parsed.password is not None
            or port not in (None, 443) or parsed.query or parsed.fragment):
        raise VexaError("Only a canonical HTTPS Google Meet URL is supported by this adapter.")
    meeting_id = parsed.path.strip("/")
    parts = meeting_id.split("-")
    if len(parts) != 3 or tuple(map(len, parts)) != (3, 4, 3):
        raise VexaError("Google Meet URL does not contain a valid meeting ID.")
    if any(not part.isascii() or not part.isalpha() or not part.islower() for part in parts):
        raise VexaError("Google Meet ID format is invalid.")
    return MeetingRef("google_meet", meeting_id)


class VexaClient:
    def __init__(
        self, base_url: str, api_key: str, timeout: int = 20,
        authenticated_identity: VexaGoogleIdentity | None = None,
    ):
        if not isinstance(base_url, str):
            raise VexaError("Vexa base URL must be a string.")
        try:
            parsed = urlparse(base_url)
            parsed.port
        except ValueError:
            raise VexaError("Vexa base URL contains an invalid port.") from None
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout <= 0:
            raise VexaError("Vexa timeout must be a positive number of seconds.")
        if parsed.scheme != "http" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise VexaError("Vexa must use a local HTTP endpoint for this prototype.")
        host = parsed.hostname
        if host != "localhost":
            try:
                if not ipaddress.ip_address(host).is_loopback:
                    raise VexaError("Remote Vexa endpoints are disabled by the zero-cost/local-only policy.")
            except ValueError:
                raise VexaError("Only localhost or a loopback IP is allowed for Vexa.") from None
        if not api_key or not api_key.strip():
            raise VexaError("Local Vexa API key is not configured.")
        if parsed.path not in ("", "/"):
            raise VexaError("Vexa base URL must not contain a path prefix.")
        self.base_url = base_url.rstrip("/")
        self._opener = urllib.request.build_opener(_RejectRedirect)
        self.max_response_bytes = 4 * 1024 * 1024
        self.api_key = api_key
        self.timeout = timeout
        self.authenticated_identity = authenticated_identity

    def _request(self, method: str, path: str, payload: dict | None = None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers={
                "X-API-Key": self.api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method=method,
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                declared = response.headers.get("Content-Length")
                if declared is not None and int(declared) > self.max_response_bytes:
                    raise VexaError("Local Vexa response exceeds the 4 MB safety limit.")
                body = response.read(self.max_response_bytes + 1)
                if len(body) > self.max_response_bytes:
                    raise VexaError("Local Vexa response exceeds the 4 MB safety limit.")
                result = json.loads(body.decode("utf-8")) if body else {}
                if not isinstance(result, dict):
                    raise VexaError("Local Vexa response must be a JSON object.")
                return result
        except VexaError:
            raise
        except urllib.error.HTTPError as exc:
            raise VexaError(f"Local Vexa request failed (HTTP {exc.code}).") from None
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            raise VexaError("Local Vexa returned an invalid response.") from None
        except Exception as exc:
            raise VexaError(f"Local Vexa is unavailable ({type(exc).__name__}).") from None

    def verify_authentication(self) -> None:
        """Verify the configured local API key against the self-hosted gateway.

        The response is deliberately not returned or printed: account metadata is
        not needed for capture readiness.
        """
        self._request("GET", "/auth/me")

    def join_google_meet(
        self,
        delegation: Delegation,
        readiness: RuntimeReadiness,
        meeting_url: str,
    ) -> dict:
        ref = parse_google_meet_url(meeting_url)
        if delegation.platform != ref.platform:
            raise VexaError("Delegation platform does not match the requested meeting platform.")
        gate = evaluate_join(delegation, ref.native_meeting_id, readiness)
        if gate.decision is GateDecision.BLOCK:
            raise VexaError("Join blocked by Quantum-AI policy: " + gate.reason)

        identity = self.authenticated_identity
        if (identity is None or identity.email.casefold() != "mailtoprabhat72@gmail.com"
                or not identity.subject.strip()):
            raise VexaError(
                "Authenticated Google Meet joining is disabled: a Keychain-verified "
                "Vexa userdata identity receipt is required. Anonymous/guest fallback is prohibited."
            )
        return self._request("POST", "/bots", {
            "platform": "google_meet",
            "native_meeting_id": ref.native_meeting_id,
            "meeting_url": meeting_url,
            "bot_name": "Quantum-AI",
            "transcribe_enabled": True,
            "recording_enabled": False,
        })

    def get_transcript(self, meeting_id: str) -> dict:
        if not meeting_id or "/" in meeting_id:
            raise VexaError("Invalid meeting ID.")
        return self._request("GET", "/transcripts/google_meet/" + urllib.parse.quote(meeting_id, safe=""))

    def leave_google_meet(self, meeting_id: str) -> dict:
        if not meeting_id or "/" in meeting_id:
            raise VexaError("Invalid meeting ID.")
        return self._request("DELETE", "/bots/google_meet/" + urllib.parse.quote(meeting_id, safe=""))


def store_local_vexa_key(api_key: str) -> None:
    """Store self-hosted Vexa key in the same OS credential vault as SIWC tokens."""
    import keyring
    from .siwc import _assert_secure_keyring

    if not api_key.strip():
        raise ValueError("API key must not be empty.")
    _assert_secure_keyring()
    keyring.set_password(VEXA_SERVICE, VEXA_ACCOUNT, api_key)


def load_local_vexa_key() -> str:
    import keyring
    from .siwc import _assert_secure_keyring

    _assert_secure_keyring()
    value = keyring.get_password(VEXA_SERVICE, VEXA_ACCOUNT)
    if not value:
        raise SIWCError("Local Vexa key is not configured.")
    return value
