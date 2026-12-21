"""Official Sign in with ChatGPT OSS OAuth flow.

This module intentionally implements no API-key or alternate-model fallback.
Tokens are stored in the operating-system credential store, never in files.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import secrets
import stat
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from uuid import uuid4

import keyring
import jwt
from jwt import PyJWKClient

AUTH_ENDPOINT = "https://auth.openai.com/api/accounts/authorize"
TOKEN_ENDPOINT = "https://auth.openai.com/api/accounts/oauth/token"
JWKS_URL = "https://auth.openai.com/.well-known/jwks.json"
ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
REQUIRED_SCOPE = "chatgpt.tokens.use.direct"
SCOPES = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
SERVICE_NAME = "quantum-ai-siwc"


class SIWCError(RuntimeError):
    """Safe-to-display SIWC error without credential material."""


@dataclass(frozen=True, slots=True)
class OAuthResult:
    client_id: str
    subject: str
    email: str | None
    scopes: tuple[str, ...]
    access_token: str
    refresh_token: str
    id_token: str
    expires_at: int


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _secure_config_dir() -> Path:
    """Open a private app directory through validated, non-writable parent descriptors."""
    home = Path.home()
    directory_flags = (
        os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0)
        | getattr(os, "O_NOFOLLOW", 0)
    )
    def open_child_directory(parent_fd: int, name: str, label: str) -> int:
        try:
            return os.open(name, directory_flags, dir_fd=parent_fd)
        except OSError:
            try:
                entry = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
            except OSError:
                raise
            if stat.S_ISLNK(entry.st_mode):
                raise SIWCError(f"{label} must not be a symlink.") from None
            raise

    home_fd: int | None = None
    config_fd: int | None = None
    app_fd: int | None = None
    try:
        try:
            home_fd = os.open(home, directory_flags)
        except OSError:
            try:
                home_entry = home.lstat()
            except OSError:
                raise
            if stat.S_ISLNK(home_entry.st_mode):
                raise SIWCError("Home directory must not be a symlink.") from None
            raise
        home_info = os.fstat(home_fd)
        if (
            not stat.S_ISDIR(home_info.st_mode)
            or (hasattr(os, "getuid") and home_info.st_uid != os.getuid())
            or (home_info.st_mode & 0o022)
        ):
            raise SIWCError("Home directory must be user-owned and not group/world-writable.")

        try:
            os.mkdir(".config", mode=0o700, dir_fd=home_fd)
        except FileExistsError:
            pass
        config_fd = open_child_directory(home_fd, ".config", "Configuration directory")
        config_info = os.fstat(config_fd)
        if (
            not stat.S_ISDIR(config_info.st_mode)
            or (hasattr(os, "getuid") and config_info.st_uid != os.getuid())
            or (config_info.st_mode & 0o022)
        ):
            raise SIWCError("Configuration directory must be user-owned and not group/world-writable.")

        try:
            os.mkdir("quantum-ai", mode=0o700, dir_fd=config_fd)
        except FileExistsError:
            pass
        app_fd = open_child_directory(config_fd, "quantum-ai", "Local credential metadata directory")
        app_info = os.fstat(app_fd)
        if (
            not stat.S_ISDIR(app_info.st_mode)
            or (hasattr(os, "getuid") and app_info.st_uid != os.getuid())
        ):
            raise SIWCError("Local credential metadata directory must be user-owned.")
        os.fchmod(app_fd, 0o700)
        app_info = os.fstat(app_fd)
        if app_info.st_mode & 0o077:
            raise SIWCError("Local credential metadata directory permissions are not private.")
    except SIWCError:
        raise
    except OSError:
        raise SIWCError("Could not create or inspect local credential directories safely.") from None
    finally:
        for fd in (app_fd, config_fd, home_fd):
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
    return home / ".config" / "quantum-ai"


def _read_private_metadata(path: Path, *, label: str, max_bytes: int = 512) -> str | None:
    """Read one owner-only regular metadata file without following symlinks."""
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    except OSError:
        raise SIWCError(f"Could not inspect the local {label} file safely.") from None
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
        raise SIWCError(f"Local {label} must be a regular file, not a symlink.")
    if hasattr(os, "getuid") and before.st_uid != os.getuid():
        raise SIWCError(f"Local {label} is not owned by the current user.")
    if before.st_mode & 0o077:
        raise SIWCError(f"Local {label} file permissions must be owner-only.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as handle:
            current = os.fstat(handle.fileno())
            if (
                not stat.S_ISREG(current.st_mode)
                or (hasattr(os, "getuid") and current.st_uid != os.getuid())
                or (current.st_mode & 0o077)
                or current.st_dev != before.st_dev
                or current.st_ino != before.st_ino
                or current.st_size > max_bytes
            ):
                raise SIWCError(f"Local {label} changed or failed its private-file checks.")
            raw = handle.read(max_bytes + 1)
    except SIWCError:
        raise
    except OSError:
        raise SIWCError(f"Could not read the local {label} file safely.") from None
    if len(raw) > max_bytes:
        raise SIWCError(f"Local {label} file exceeds its size limit.")
    try:
        return raw.decode("utf-8").strip()
    except UnicodeDecodeError:
        raise SIWCError(f"Local {label} file is not valid UTF-8.") from None


def _write_private_metadata(path: Path, value: str) -> None:
    """Atomically replace one owner-only metadata file using exclusive no-follow creation."""
    payload = (value + "\n").encode("utf-8")
    try:
        existing = path.lstat()
    except FileNotFoundError:
        existing = None
    except OSError:
        raise SIWCError("Could not inspect the local credential reference safely.") from None
    if existing is not None:
        if stat.S_ISLNK(existing.st_mode) or not stat.S_ISREG(existing.st_mode):
            raise SIWCError("Local credential reference must not be a symlink or non-file.")
        if hasattr(os, "getuid") and existing.st_uid != os.getuid():
            raise SIWCError("Local credential reference is not owned by the current user.")
        if existing.st_mode & 0o077:
            raise SIWCError("Local credential reference permissions must be owner-only.")

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    temp_path: Path | None = None
    fd: int | None = None
    for _ in range(5):
        candidate = path.with_name(f".{path.name}.{secrets.token_hex(16)}.tmp")
        try:
            fd = os.open(candidate, flags, 0o600)
            temp_path = candidate
            break
        except FileExistsError:
            continue
        except OSError:
            raise SIWCError("Could not create the credential reference without following a path.") from None
    if fd is None or temp_path is None:
        raise SIWCError("Could not allocate a unique credential-reference temporary file.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
            os.fchmod(handle.fileno(), 0o600)
        os.replace(temp_path, path)
        directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        directory_fd = os.open(path.parent, directory_flags)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except OSError:
        raise SIWCError("Could not atomically save the private credential reference.") from None
    finally:
        try:
            if temp_path.exists():
                temp_path.unlink()
        except OSError:
            pass


def get_host_id() -> str:
    path = _secure_config_dir() / "host-id"
    value = _read_private_metadata(path, label="host ID", max_bytes=128)
    if value is not None:
        if value.startswith("urn:uuid:"):
            return value
        raise SIWCError("Invalid local host ID. Refusing to replace it automatically.")
    value = "urn:uuid:" + str(uuid4())
    try:
        fd = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
    except FileExistsError:
        # Another local process may have won the first-create race. Read the
        # resulting file through the same owner/mode/no-follow checks.
        raced = _read_private_metadata(path, label="host ID", max_bytes=128)
        if raced and raced.startswith("urn:uuid:"):
            return raced
        raise SIWCError("Host ID was concurrently created with invalid contents.") from None
    except OSError:
        raise SIWCError("Could not create the private local host ID safely.") from None
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(value + "\n")
        handle.flush()
        os.fsync(handle.fileno())
        os.fchmod(handle.fileno(), 0o600)
    return value


def build_authorization_url(
    redirect_uri: str,
    state: str,
    nonce: str,
    verifier: str,
    host_id: str,
    client_id: str = "dynamic_agent_client",
    id_token_hint: str | None = None,
    login_hint: str | None = None,
) -> str:
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    params: dict[str, str] = {
        "client_id": client_id,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "scope": SCOPES,
        "resource": RESOURCE,
        "state": state,
        "nonce": nonce,
        "code_challenge_method": "S256",
        "code_challenge": challenge,
        "ext_agent_host_id": host_id,
    }
    if client_id == "dynamic_agent_client":
        params["agent_name_hint"] = "Quantum-AI"
    else:
        if id_token_hint:
            params["id_token_hint"] = id_token_hint
        if login_hint:
            params["login_hint"] = login_hint
    return AUTH_ENDPOINT + "?" + urllib.parse.urlencode(params)


def _post_form(url: str, data: dict[str, str]) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=urllib.parse.urlencode(data).encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        # Never include request headers, form body, tokens, or raw exception data.
        raise SIWCError(f"OAuth request failed ({type(exc).__name__}). Check connectivity and retry once.") from None
    if not isinstance(payload, dict):
        raise SIWCError("OAuth server returned an invalid response.")
    return payload


def _validate_identity(id_token: str, client_id: str, nonce: str) -> dict[str, Any]:
    try:
        jwks = PyJWKClient(JWKS_URL, cache_jwk_set=True)
        signing_key = jwks.get_signing_key_from_jwt(id_token)
        claims = jwt.decode(
            id_token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=client_id,
            issuer=ISSUER,
            options={"require": ["exp", "iat", "iss", "sub", "aud", "nonce"]},
        )
    except Exception:
        raise SIWCError("OpenAI identity token validation failed. No credentials were saved.") from None
    if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise SIWCError("OAuth nonce mismatch. No credentials were saved.")
    if not claims.get("sub"):
        raise SIWCError("OpenAI identity token has no subject. No credentials were saved.")
    return claims


def _assert_secure_keyring() -> None:
    backend = keyring.get_keyring()
    module = type(backend).__module__
    secure_modules = (
        "keyring.backends.macOS",
        "keyring.backends.SecretService",
        "keyring.backends.Windows",
        "keyring.backends.kwallet",
    )
    if getattr(backend, "priority", 0) <= 0 or not module.startswith(secure_modules):
        raise SIWCError("No supported OS credential vault is active. Credential access was refused.")


def _client_id_path() -> Path:
    return _secure_config_dir() / "chatgpt-client-id"


def _save_credentials(result: OAuthResult, host_id: str) -> None:
    _assert_secure_keyring()
    record = {
        "client_id": result.client_id,
        "subject": result.subject,
        "email": result.email,
        "scopes": list(result.scopes),
        "access_token": result.access_token,
        "refresh_token": result.refresh_token,
        "id_token": result.id_token,
        "expires_at": result.expires_at,
        "host_id": host_id,
    }
    # Snapshot the prior Keychain value before reauthorization. If the metadata
    # pointer cannot be committed, restore an existing value rather than deleting
    # a valid connection that the founder already had.
    try:
        _assert_secure_keyring()
        previous_raw = keyring.get_password(SERVICE_NAME, result.client_id)
    except Exception:
        raise SIWCError("Could not inspect the existing OS credential-vault entry safely.") from None
    try:
        _assert_secure_keyring()
        keyring.set_password(SERVICE_NAME, result.client_id, json.dumps(record))
    except Exception:
        raise SIWCError("Could not store credentials in the OS credential vault.") from None
    try:
        _write_private_metadata(_client_id_path(), result.client_id)
    except Exception:
        # Atomic replace can succeed before the containing-directory fsync fails.
        # Inspect the pointer before rolling back the vault: deleting the new
        # Keychain record while the pointer names it would strand the connection.
        try:
            committed_client_id = _read_private_metadata(
                _client_id_path(),
                label="ChatGPT connection reference",
                max_bytes=512,
            )
        except Exception:
            # The commit state is unknown. Preserve the new vault record rather
            # than risk leaving a committed pointer that references a deleted item.
            raise SIWCError(
                "Credential-reference commit state is uncertain; the new vault entry was retained to avoid a dangling reference. Recheck connection status before retrying."
            ) from None
        if committed_client_id == result.client_id:
            raise SIWCError(
                "Credential reference was replaced but directory durability could not be confirmed; the new vault entry was retained. Recheck connection status before retrying."
            ) from None
        try:
            _assert_secure_keyring()
            if previous_raw is None:
                keyring.delete_password(SERVICE_NAME, result.client_id)
            else:
                _assert_secure_keyring()
                keyring.set_password(SERVICE_NAME, result.client_id, previous_raw)
        except Exception:
            pass
        raise SIWCError(
            "Could not safely save the local credential reference; the previous vault entry was restored where possible."
        ) from None


def _read_saved_client_id() -> str | None:
    path = _client_id_path()
    client_id = _read_private_metadata(path, label="ChatGPT connection reference", max_bytes=512)
    if client_id is None:
        return None
    if not client_id.startswith("oaiapp_"):
        raise SIWCError("Saved OAuth client ID is invalid.")
    return client_id


def connection_status() -> dict[str, Any]:
    """Return non-secret local connection metadata; never refresh or make network calls."""
    client_id = _read_saved_client_id()
    if not client_id:
        return {"connected": False, "plan_usage_enabled": False}
    try:
        _assert_secure_keyring()
        raw = keyring.get_password(SERVICE_NAME, client_id)
    except Exception:
        raise SIWCError("Could not access the OS credential vault.") from None
    if not raw:
        return {"connected": False, "plan_usage_enabled": False, "issue": "credential_missing"}
    try:
        record = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {"connected": False, "plan_usage_enabled": False, "issue": "credential_invalid"}
    if not isinstance(record, dict) or record.get("client_id") != client_id:
        return {"connected": False, "plan_usage_enabled": False, "issue": "credential_invalid"}
    scopes = record.get("scopes", [])
    if not isinstance(scopes, list):
        scopes = []
    return {
        "connected": True,
        "plan_usage_enabled": REQUIRED_SCOPE in scopes,
        "email": record.get("email"),
        "expires_at": record.get("expires_at"),
        "issue": None if REQUIRED_SCOPE in scopes else "plan_usage_not_authorized",
    }


def logout() -> bool:
    """Remove this app's local credential record. Does not remotely revoke the OAuth grant."""
    client_id = _read_saved_client_id()
    if not client_id:
        return False
    try:
        _assert_secure_keyring()
        keyring.delete_password(SERVICE_NAME, client_id)
    except keyring.errors.PasswordDeleteError:
        # Idempotent local disconnect: the reference is still removed below.
        pass
    except Exception:
        raise SIWCError("Could not remove the credential from the OS vault. Local connection reference was retained.") from None
    path = _client_id_path()
    try:
        path.unlink(missing_ok=True)
    except OSError:
        raise SIWCError("Credential was removed from the OS vault, but the local connection reference could not be removed.") from None
    return True


def load_credentials(client_id: str) -> dict[str, Any]:
    try:
        _assert_secure_keyring()
        raw = keyring.get_password(SERVICE_NAME, client_id)
    except Exception:
        raise SIWCError("Could not access the OS credential vault.") from None
    if not raw:
        raise SIWCError("No saved ChatGPT connection. Run quantum-ai auth login.")
    try:
        record = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise SIWCError("Saved credential record is invalid.") from None
    if not isinstance(record, dict):
        raise SIWCError("Saved credential record is invalid.")
    scopes = record.get("scopes", [])
    if record.get("client_id") != client_id or not isinstance(scopes, list) or REQUIRED_SCOPE not in scopes:
        raise SIWCError("Saved connection is not authorized for ChatGPT plan usage.")
    if not all(isinstance(record.get(key), str) and record.get(key) for key in ("access_token", "refresh_token")):
        raise SIWCError("Saved credential record is incomplete.")
    return record


def parse_callback_query(query_string: str, expected_state: str) -> dict[str, str]:
    """Parse one OAuth callback; reject duplicate, malformed, or mismatched parameters."""
    try:
        values = urllib.parse.parse_qs(
            query_string, keep_blank_values=True, strict_parsing=True, max_num_fields=12
        )
    except (ValueError, UnicodeError):
        raise SIWCError("OAuth callback was malformed. No credentials were saved.") from None
    allowed = {"state", "code", "client_id", "error", "scope", "iss"}
    if set(values) - allowed or any(len(items) != 1 for items in values.values()):
        raise SIWCError("OAuth callback contained unexpected or duplicate parameters. No credentials were saved.")
    state_values = values.get("state", [])
    if len(state_values) != 1 or not secrets.compare_digest(state_values[0], expected_state):
        raise SIWCError("OAuth state mismatch. No credentials were saved.")
    issuer_values = values.get("iss", [])
    if issuer_values and issuer_values[0] != ISSUER:
        raise SIWCError("OAuth issuer mismatch. Expected the official OpenAI authorization server. No credentials were saved.")
    return {key: items[0] for key, items in values.items()}


def refresh_credentials(client_id: str) -> dict[str, Any]:
    current = load_credentials(client_id)
    payload = _post_form(TOKEN_ENDPOINT, {
        "grant_type": "refresh_token",
        "client_id": client_id,
        "refresh_token": current["refresh_token"],
        "resource": RESOURCE,
    })
    scopes = tuple(str(payload.get("scope", " ".join(current["scopes"]))).split())
    access_token = payload.get("access_token")
    expires_in = payload.get("expires_in")
    if REQUIRED_SCOPE not in scopes:
        raise SIWCError("Refreshed grant no longer includes ChatGPT plan usage. Reauthorize.")
    if not isinstance(access_token, str) or not access_token:
        raise SIWCError("Token refresh returned no access token.")
    if not isinstance(expires_in, int) or isinstance(expires_in, bool) or expires_in <= 0:
        raise SIWCError("Token refresh returned an invalid expiry. Existing credentials were retained.")
    refresh_token = payload.get("refresh_token", current["refresh_token"])
    if not isinstance(refresh_token, str) or not refresh_token:
        raise SIWCError("Token refresh returned an invalid refresh token. Existing credentials were retained.")
    refreshed = dict(current)
    refreshed.update({
        "access_token": access_token,
        "refresh_token": refresh_token,
        "id_token": payload.get("id_token", current["id_token"]),
        "expires_at": int(time.time()) + expires_in,
        "scopes": list(scopes),
    })
    try:
        _assert_secure_keyring()
        keyring.set_password(SERVICE_NAME, client_id, json.dumps(refreshed))
    except Exception:
        raise SIWCError("Could not persist refreshed credentials in the OS credential vault.") from None
    return refreshed


def login(timeout_seconds: int = 300) -> OAuthResult:
    """Run first-time dynamic registration and explicit plan-use consent."""
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    verifier = _b64url(secrets.token_bytes(48))
    received: dict[str, str] = {}
    callback_errors: list[str] = []
    ready = threading.Event()

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/auth/callback":
                self.send_error(404)
                return
            try:
                callback = parse_callback_query(parsed.query, state)
            except SIWCError as exc:
                # Report only the static validation reason and parameter NAMES.
                # Never log or render callback values (code, state, tokens).
                keys = sorted(set(urllib.parse.parse_qs(
                    parsed.query, keep_blank_values=True
                ).keys()))
                callback_errors.append(str(exc))
                self.send_response(400)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                reason = html.escape(str(exc))
                names = html.escape(", ".join(keys) if keys else "(none)")
                self.wfile.write(
                    ("<html><body><h2>Quantum-AI OAuth callback rejected</h2>"
                     f"<p>{reason}</p><p>Received parameter names: {names}</p>"
                     "<p>No authorization code or credentials were saved. "
                     "Return to Terminal for the next safe diagnostic.</p></body></html>").encode("utf-8")
                )
                ready.set()
                return
            received.update(callback)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(b"<html><body><h2>Quantum-AI sign-in response received.</h2><p>You may close this tab and return to Quantum-AI.</p></body></html>")
            ready.set()

        def log_message(self, _format: str, *_args: object) -> None:
            return  # Authorization query parameters must never enter logs.

    # Read and validate persistent metadata before opening a listening socket.
    saved_client_id = _read_saved_client_id()
    previous = load_credentials(saved_client_id) if saved_client_id else None
    selected_client_id = saved_client_id or "dynamic_agent_client"

    server = HTTPServer(("127.0.0.1", 0), CallbackHandler)
    server.timeout = 1
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}/auth/callback"
    url = build_authorization_url(
        redirect_uri, state, nonce, verifier, get_host_id(), selected_client_id,
        previous.get("id_token") if previous else None,
        previous.get("email") if previous else None,
    )
    if not webbrowser.open(url):
        server.server_close()
        raise SIWCError("Could not open the system browser. Start login again from a local desktop session.")
    deadline = time.monotonic() + timeout_seconds
    try:
        while not ready.is_set() and time.monotonic() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if not ready.is_set():
        raise SIWCError("Sign-in timed out. No credentials were saved.")
    if callback_errors:
        raise SIWCError("Callback rejected: " + callback_errors[0])
    if received.get("error"):
        raise SIWCError("Sign-in or plan-use consent was declined. No inference is enabled.")
    code = received.get("code")
    returned_client_id = received.get("client_id")
    if not code:
        raise SIWCError("OpenAI did not return an authorization code.")
    if saved_client_id:
        if returned_client_id and returned_client_id != saved_client_id:
            raise SIWCError("OpenAI returned a different client ID for the selected account.")
        client_id = saved_client_id
    else:
        client_id = returned_client_id
        if not client_id or client_id == "dynamic_agent_client":
            raise SIWCError("OpenAI did not return a valid issued client ID.")
    token = _post_form(TOKEN_ENDPOINT, {
        "grant_type": "authorization_code",
        "client_id": client_id,
        "code": code,
        "code_verifier": verifier,
        "redirect_uri": redirect_uri,
        "resource": RESOURCE,
    })
    id_token = token.get("id_token")
    access_token = token.get("access_token")
    refresh_token = token.get("refresh_token")
    if not all((id_token, access_token, refresh_token)):
        raise SIWCError("OAuth token response is incomplete. No credentials were saved.")
    claims = _validate_identity(id_token, client_id, nonce)
    if previous and str(claims["sub"]) != str(previous.get("subject")):
        raise SIWCError("The reauthorized ChatGPT account does not match the saved account.")
    scopes_value = token.get("scope") or received.get("scope", "")
    if not isinstance(scopes_value, str):
        raise SIWCError("OAuth returned invalid permission metadata. No credentials were saved.")
    scopes = tuple(scopes_value.split())
    if REQUIRED_SCOPE not in scopes:
        raise SIWCError("This ChatGPT account did not grant plan-usage permission. Identity sign-in alone is insufficient.")
    expires_in = token.get("expires_in")
    if not isinstance(expires_in, int) or isinstance(expires_in, bool) or expires_in <= 0:
        raise SIWCError("OAuth token response has an invalid expiry. No credentials were saved.")
    result = OAuthResult(
        client_id=client_id,
        subject=str(claims["sub"]),
        email=claims.get("email"),
        scopes=scopes,
        access_token=access_token,
        refresh_token=refresh_token,
        id_token=id_token,
        expires_at=int(time.time()) + expires_in,
    )
    _save_credentials(result, get_host_id())
    return result
