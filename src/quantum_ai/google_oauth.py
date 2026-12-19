"""Google OAuth installed-app authorization and refresh-token vault.

Requires a Google OAuth Desktop application client ID/secret supplied by the
operator. Secrets and tokens are stored in the OS keychain, never in project files.
"""
from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Event
from typing import Any

import keyring

SERVICE = "quantum-ai-google-meet"
ACCOUNT = "founder"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/meetings.space.readonly https://www.googleapis.com/auth/calendar.events.readonly openid email"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
EXPECTED_GOOGLE_EMAIL = "mailtoprabhat72@gmail.com"
MAX_RESPONSE = 1_000_000


class GoogleOAuthError(RuntimeError):
    pass


def _secure_vault() -> None:
    from .siwc import _assert_secure_keyring
    _assert_secure_keyring()


def _post_form(data: dict[str, str]) -> dict[str, Any]:
    request = urllib.request.Request(
        TOKEN_URL, data=urllib.parse.urlencode(data).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise GoogleOAuthError("Google OAuth response exceeded size limit.")
        value = json.loads(raw)
    except urllib.error.HTTPError as exc:
        raise GoogleOAuthError(f"Google OAuth token endpoint rejected the request (HTTP {exc.code}).") from None
    except GoogleOAuthError:
        raise
    except Exception as exc:
        raise GoogleOAuthError(f"Google OAuth unavailable ({type(exc).__name__}).") from None
    if not isinstance(value, dict):
        raise GoogleOAuthError("Google OAuth returned an invalid response.")
    if value.get("error"):
        raise GoogleOAuthError("Google OAuth token exchange failed: " + str(value["error"])[:80])
    return value


class GoogleTokenProvider:
    def __init__(self, client_id: str, client_secret: str, *, opener=None, identity_opener=urllib.request.urlopen):
        if not client_id or not client_id.endswith(".apps.googleusercontent.com"):
            raise ValueError("A valid Google OAuth Desktop client ID is required.")
        if not client_secret:
            raise ValueError("Google OAuth client secret is required.")
        _secure_vault()
        self.client_id, self.client_secret = client_id, client_secret
        self._opener = opener
        self._identity_opener = identity_opener

    @classmethod
    def from_vault(cls) -> "GoogleTokenProvider":
        _secure_vault()
        raw = keyring.get_password(SERVICE, ACCOUNT)
        if not raw:
            raise GoogleOAuthError("Google account is not connected; run quantum-ai google auth-login.")
        try:
            saved = json.loads(raw)
        except Exception:
            raise GoogleOAuthError("Stored Google authorization is invalid.") from None
        client_id, client_secret = saved.get("client_id"), saved.get("client_secret")
        if not isinstance(client_id, str) or not isinstance(client_secret, str) or not client_secret:
            raise GoogleOAuthError("Google OAuth client configuration is not stored; reconnect the approved account.")
        return cls(client_id, client_secret)

    def _load(self) -> dict[str, Any]:
        _secure_vault()
        raw = keyring.get_password(SERVICE, ACCOUNT)
        if not raw:
            raise GoogleOAuthError("Google Meet account is not connected. Run quantum-ai google auth login.")
        try:
            value = json.loads(raw)
        except Exception:
            raise GoogleOAuthError("Stored Google OAuth credentials are invalid.") from None
        if value.get("client_id") != self.client_id:
            raise GoogleOAuthError("Stored Google OAuth account belongs to a different client ID.")
        if value.get("email") != EXPECTED_GOOGLE_EMAIL or not isinstance(value.get("sub"), str):
            raise GoogleOAuthError("Stored Google identity is missing or mismatched; reconnect the approved account.")
        return value

    def _save(self, value: dict[str, Any]) -> None:
        _secure_vault()
        keyring.set_password(SERVICE, ACCOUNT, json.dumps(value, separators=(",", ":")))

    def verify_identity(self, access_token: str | None = None) -> dict[str, str]:
        token = access_token or self.access_token()
        request = urllib.request.Request(USERINFO_URL, headers={
            "Authorization": "Bearer " + token, "Accept": "application/json",
        }, method="GET")
        try:
            with self._identity_opener(request, timeout=15) as response:
                raw = response.read(64_001)
            if len(raw) > 64_000:
                raise GoogleOAuthError("Google identity response exceeded the size limit.")
            value = json.loads(raw.decode("utf-8"))
        except GoogleOAuthError:
            raise
        except Exception as exc:
            raise GoogleOAuthError(f"Could not verify Google account identity ({type(exc).__name__}).") from None
        if not isinstance(value, dict):
            raise GoogleOAuthError("Google identity response is invalid.")
        subject, email_address, verified = value.get("sub"), value.get("email"), value.get("email_verified")
        if not isinstance(subject, str) or not subject or not isinstance(email_address, str):
            raise GoogleOAuthError("Google identity response omitted the stable subject or email.")
        if email_address.casefold() != EXPECTED_GOOGLE_EMAIL or verified is not True:
            raise GoogleOAuthError("Connected Google account does not match the approved, verified account.")
        return {"sub": subject, "email": email_address.casefold()}

    def access_token(self) -> str:
        saved = self._load()
        if int(saved.get("expires_at", 0)) > int(time.time()) + 60:
            return saved["access_token"]
        refresh = saved.get("refresh_token")
        if not refresh:
            raise GoogleOAuthError("Google refresh token is missing; reconnect the account.")
        result = _post_form({
            "client_id": self.client_id, "client_secret": self.client_secret,
            "refresh_token": refresh, "grant_type": "refresh_token",
        })
        token = result.get("access_token")
        expires = result.get("expires_in")
        rotated_refresh = result.get("refresh_token", refresh)
        if (
            not isinstance(token, str) or not token.strip()
            or not isinstance(expires, int) or isinstance(expires, bool) or expires <= 0
            or not isinstance(rotated_refresh, str) or not rotated_refresh.strip()
        ):
            raise GoogleOAuthError("Google refresh response is incomplete or invalid.")
        identity = self.verify_identity(token)
        if identity["sub"] != saved["sub"] or identity["email"] != saved["email"]:
            raise GoogleOAuthError("Refreshed Google token identity does not match the connected account.")
        # Google may rotate refresh tokens. Persist the replacement only after the
        # new access token's stable account identity has been re-verified.
        saved.update(
            access_token=token,
            refresh_token=rotated_refresh,
            expires_at=int(time.time()) + expires,
        )
        self._save(saved)
        return token

    def login(self, *, timeout_seconds: int = 180) -> str:
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        ready, received = Event(), {}
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True)
                if parsed.path not in ("", "/") or any(len(v) != 1 for v in params.values()):
                    self.send_error(400); ready.set(); return
                if params.get("state", [None])[0] != state:
                    self.send_error(400); ready.set(); return
                received.update({k: v[0] for k, v in params.items()})
                self.send_response(200); self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Type", "text/plain; charset=utf-8"); self.end_headers()
                self.wfile.write(b"Google authorization received. Return to Quantum-AI.")
                ready.set()
            def log_message(self, *_args):
                return
        server = HTTPServer(("127.0.0.1", 0), Handler)
        server.timeout = 1
        redirect = f"http://127.0.0.1:{server.server_port}"
        query = urllib.parse.urlencode({
            "client_id": self.client_id, "redirect_uri": redirect,
            "response_type": "code", "scope": SCOPE, "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256",
            "access_type": "offline", "prompt": "consent",
        })
        if not webbrowser.open(AUTH_URL + "?" + query):
            server.server_close()
            raise GoogleOAuthError("Could not open browser for Google authorization.")
        deadline = time.monotonic() + timeout_seconds
        try:
            while not ready.is_set() and time.monotonic() < deadline:
                server.handle_request()
        finally:
            server.server_close()
        if not ready.is_set():
            raise GoogleOAuthError("Google authorization timed out.")
        if received.get("error"):
            raise GoogleOAuthError("Google authorization was declined.")
        code = received.get("code")
        if not code:
            raise GoogleOAuthError("Google did not return an authorization code.")
        result = _post_form({
            "client_id": self.client_id, "client_secret": self.client_secret,
            "code": code, "code_verifier": verifier,
            "redirect_uri": redirect, "grant_type": "authorization_code",
        })
        access, refresh, expires = result.get("access_token"), result.get("refresh_token"), result.get("expires_in")
        if (
            not isinstance(access, str) or not access.strip()
            or not isinstance(refresh, str) or not refresh.strip()
            or not isinstance(expires, int) or isinstance(expires, bool) or expires <= 0
        ):
            raise GoogleOAuthError("Google did not grant valid offline access; no credentials saved.")
        granted = set(str(result.get("scope", "")).split())
        required = {"https://www.googleapis.com/auth/meetings.space.readonly",
                    "https://www.googleapis.com/auth/calendar.events.readonly"}
        if not required.issubset(granted):
            raise GoogleOAuthError("Google Meet and Calendar read-only permissions were not both granted.")
        identity = self.verify_identity(access)
        self._save({
            "client_id": self.client_id, "client_secret": self.client_secret,
            "access_token": access, "refresh_token": refresh,
            "expires_at": int(time.time()) + expires, "scope": sorted(granted),
            "sub": identity["sub"], "email": identity["email"],
        })
        return f"Google identity verified: {identity['email']}. Read-only Google Meet and Calendar authorization saved in the OS credential vault."

    def logout(self) -> None:
        _secure_vault()
        keyring.delete_password(SERVICE, ACCOUNT)


def google_connection_status() -> dict[str, Any]:
    """Expose only non-secret Google OAuth connection metadata to the loopback dashboard."""
    try:
        _secure_vault()
        raw = keyring.get_password(SERVICE, ACCOUNT)
        if not raw:
            return {"connected": False, "email": EXPECTED_GOOGLE_EMAIL}
        saved = json.loads(raw)
        connected = (
            isinstance(saved, dict)
            and saved.get("email") == EXPECTED_GOOGLE_EMAIL
            and isinstance(saved.get("sub"), str) and bool(saved.get("sub"))
            and isinstance(saved.get("client_id"), str) and bool(saved.get("client_id"))
            and isinstance(saved.get("client_secret"), str) and bool(saved.get("client_secret"))
            and isinstance(saved.get("refresh_token"), str) and bool(saved.get("refresh_token"))
        )
        return {
            "connected": bool(connected),
            "email": EXPECTED_GOOGLE_EMAIL,
            "identity_verified": bool(connected),
        }
    except Exception:
        return {"connected": False, "email": EXPECTED_GOOGLE_EMAIL, "error": "credential_vault_unavailable"}


def remove_google_credentials() -> bool:
    """Remove this application's local Google credential record; remote consent is unchanged."""
    _secure_vault()
    try:
        keyring.delete_password(SERVICE, ACCOUNT)
        return True
    except keyring.errors.PasswordDeleteError:
        return False
