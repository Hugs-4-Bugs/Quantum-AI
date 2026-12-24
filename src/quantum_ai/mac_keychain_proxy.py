"""Keychain backend that delegates each approved credential operation to the signed XPC client.

The private keychain API is implemented only by the embedded Quantum-AI XPC broker.
No password or token is placed on the helper command line or in an environment variable.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import keyring
from keyring.backend import KeyringBackend
from keyring.errors import PasswordDeleteError, PasswordSetError


_ALLOWED_STATIC_RECORDS = {
    ("quantum-ai-google-meet", "founder"),
    ("quantum-ai-vexa", "local-self-host"),
    ("quantum-ai-vexa-profile", "founder-receipt-hmac-key"),
    ("quantum-ai-hostinger-mail-settings", "selected-mailbox"),
}
_HOSTINGER_MAIL_SERVICE = "quantum-ai-hostinger-mail"
_SIWC_SERVICE = "quantum-ai-siwc"
_MAX_VALUE_BYTES = 65_536
_TIMEOUT_SECONDS = 10


def _valid_mailbox_account(account: str) -> bool:
    """Mirror BrokerService.swift's bounded mailbox syntax check."""
    if not isinstance(account, str) or not 3 <= len(account.encode("utf-8")) <= 254:
        return False
    if any(character.isspace() or ord(character) < 32 or ord(character) == 127 for character in account):
        return False
    parts = account.split("@")
    if len(parts) != 2:
        return False
    local, domain = parts
    if not local or len(local.encode("utf-8")) > 64:
        return False
    if not domain or len(domain.encode("utf-8")) > 253:
        return False
    if "." not in domain or domain.startswith(".") or domain.endswith(".") or ".." in domain:
        return False
    local_allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.!#$%&'*+/=?^_`{|}~-")
    if any(character not in local_allowed for character in local):
        return False
    labels = domain.split(".")
    return all(
        label
        and not label.startswith("-")
        and not label.endswith("-")
        and all(character.isalnum() or character == "-" for character in label)
        for label in labels
    )


def _approved_record(service: str, username: str) -> bool:
    if not isinstance(service, str) or not isinstance(username, str):
        return False
    if not service or not username or len(service) > 128 or len(username) > 512:
        return False
    if "\x00" in service or "\x00" in username:
        return False
    if (service, username) in _ALLOWED_STATIC_RECORDS:
        return True
    if service == _HOSTINGER_MAIL_SERVICE:
        return _valid_mailbox_account(username)
    return (
        service == _SIWC_SERVICE
        and username.startswith("oaiapp_")
        and len(username) >= 12
        and re.fullmatch(r"[A-Za-z0-9_-]+", username) is not None
    )


def _bundled_helper_path(raw_path: str) -> Path:
    path = Path(raw_path)
    if not path.is_absolute() or path.is_symlink():
        raise RuntimeError("The signed Quantum-AI Keychain helper path is invalid.")
    resolved = path.resolve(strict=True)
    if not resolved.is_file() or not os.access(resolved, os.X_OK):
        raise RuntimeError("The signed Quantum-AI Keychain helper is not executable.")
    helpers_dir = resolved.parent
    contents_dir = helpers_dir.parent
    app_bundle = contents_dir.parent
    if (
        helpers_dir.name != "Helpers"
        or contents_dir.name != "Contents"
        or app_bundle.suffix != ".app"
        or not (contents_dir / "Info.plist").is_file()
        or resolved.name != "QuantumAIKeychainClient"
    ):
        raise RuntimeError("The Keychain helper must be embedded in Quantum-AI.app/Contents/Helpers.")
    backend_path = Path(sys.executable).resolve()
    if backend_path.parent != helpers_dir or backend_path.name != "QuantumAIBackend":
        raise RuntimeError("The Keychain proxy can only run inside the bundled Quantum-AI backend.")
    return resolved


class QuantumAIKeychainBackend(KeyringBackend):
    """A constrained Keyring backend that asks the embedded XPC broker to use Keychain."""

    @property
    def priority(self) -> float:
        return 100.0

    def __init__(
        self, helper: Path, service_name: str, broker_requirement: str,
        host_requirement: str, backend_requirement: str, helper_requirement: str,
    ) -> None:
        self._helper = helper
        self._service_name = service_name
        self._broker_requirement = broker_requirement
        self._host_requirement = host_requirement
        self._backend_requirement = backend_requirement
        self._helper_requirement = helper_requirement

    @classmethod
    def from_environment(cls) -> "QuantumAIKeychainBackend":
        helper_raw = os.environ.get("QUANTUM_AI_KEYCHAIN_HELPER", "")
        service_name = os.environ.get("QUANTUM_AI_KEYCHAIN_XPC_SERVICE_NAME", "")
        broker_requirement = os.environ.get("QUANTUM_AI_XPC_TRUSTED_KEYCHAIN_BROKER_REQUIREMENT", "")
        host_requirement = os.environ.get("QUANTUM_AI_XPC_TRUSTED_HOST_REQUIREMENT", "")
        backend_requirement = os.environ.get("QUANTUM_AI_XPC_TRUSTED_BACKEND_REQUIREMENT", "")
        helper_requirement = os.environ.get("QUANTUM_AI_XPC_TRUSTED_HELPER_REQUIREMENT", "")
        if (
            not helper_raw or not service_name or not broker_requirement
            or not host_requirement or not backend_requirement or not helper_requirement
            or any(value == "UNCONFIGURED" for value in (
                broker_requirement, host_requirement, backend_requirement, helper_requirement,
            ))
        ):
            raise RuntimeError("The bundled Quantum-AI XPC Keychain configuration is incomplete.")
        return cls(
            _bundled_helper_path(helper_raw), service_name, broker_requirement,
            host_requirement, backend_requirement, helper_requirement,
        )

    @property
    def app_bound(self) -> bool:
        try:
            helper = self._helper.resolve(strict=True)
            helpers_dir = helper.parent
            app_bundle = helpers_dir.parent.parent
            backend = Path(sys.executable).resolve(strict=True)
            return (
                helper.name == "QuantumAIKeychainClient"
                and helpers_dir.name == "Helpers"
                and app_bundle.name == "Quantum-AI.app"
                and (app_bundle / "Contents" / "Info.plist").is_file()
                and backend.parent == helpers_dir
                and backend.name == "QuantumAIBackend"
                and os.access(helper, os.X_OK)
            )
        except OSError:
            return False

    def _invoke(
        self, operation: str, service: str, username: str, password: str | None = None,
    ) -> dict[str, Any]:
        if operation not in {"get", "set", "delete"} or not _approved_record(service, username):
            raise ValueError("The requested credential record is not in the Quantum-AI Keychain allowlist.")
        payload = b""
        if operation == "set":
            if not isinstance(password, str) or len(password.encode("utf-8")) > _MAX_VALUE_BYTES:
                raise PasswordSetError("The credential value is invalid or exceeds the size limit.")
            payload = password.encode("utf-8")

        environment = {
            "HOME": os.path.expanduser("~"),
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
            "LANG": "en_US.UTF-8",
        }
        command = [
            str(self._helper),
            self._service_name,
            self._broker_requirement,
            self._host_requirement,
            self._backend_requirement,
            self._helper_requirement,
            operation,
            service,
            username,
        ]
        try:
            result = subprocess.run(
                command,
                input=payload,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=_TIMEOUT_SECONDS,
                check=False,
                env=environment,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"Signed Keychain helper exceeded {_TIMEOUT_SECONDS}s "
                "before returning an XPC response."
            ) from exc
        except OSError as exc:
            raise RuntimeError(
                f"Signed Keychain helper could not be started ({type(exc).__name__})."
            ) from exc
        diagnostic = result.stderr.decode("utf-8", errors="replace").strip()
        try:
            response = json.loads(result.stdout.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            detail = diagnostic[-1200:] if diagnostic else "no helper diagnostic was emitted"
            raise RuntimeError(
                f"Signed Keychain helper exited with status {result.returncode} "
                f"without a valid broker response: {detail}"
            ) from exc
        if not isinstance(response, dict) or not isinstance(response.get("ok"), bool):
            detail = diagnostic[-1200:] if diagnostic else "no helper diagnostic was emitted"
            raise RuntimeError(
                f"Signed Keychain helper exited with status {result.returncode} "
                f"without a valid broker response: {detail}"
            )
        # The helper uses exit status 2 for a valid, structured broker rejection
        # (for example, deleting an absent record). Preserve that API contract.
        # Nonzero exits without a valid response are process/transport failures.
        if result.returncode not in {0, 2}:
            detail = diagnostic[-1200:] if diagnostic else "no helper diagnostic was emitted"
            raise RuntimeError(
                f"Signed Keychain helper exited with status {result.returncode}: {detail}"
            )
        return response

    def get_password(self, service: str, username: str) -> str | None:
        response = self._invoke("get", service, username)
        if response["ok"] is not True:
            raise RuntimeError(str(response.get("error", "keychain_read_failed")))
        if response.get("found") is False:
            return None
        value = response.get("value")
        if not isinstance(value, str):
            raise RuntimeError("The Quantum-AI Keychain broker returned an invalid credential value.")
        return value

    def set_password(self, service: str, username: str, password: str) -> None:
        response = self._invoke("set", service, username, password)
        if response["ok"] is not True:
            raise PasswordSetError(str(response.get("error", "keychain_write_failed")))

    def delete_password(self, service: str, username: str) -> None:
        response = self._invoke("delete", service, username)
        if response["ok"] is not True:
            raise PasswordDeleteError(str(response.get("error", "keychain_delete_failed")))


def install_bundled_backend() -> bool:
    """Install the XPC backend in the packaged app; leave standalone CLI behavior unchanged."""
    configured = any(
        os.environ.get(name)
        for name in (
            "QUANTUM_AI_KEYCHAIN_HELPER",
            "QUANTUM_AI_KEYCHAIN_XPC_SERVICE_NAME",
            "QUANTUM_AI_XPC_TRUSTED_KEYCHAIN_BROKER_REQUIREMENT",
            "QUANTUM_AI_XPC_TRUSTED_HOST_REQUIREMENT",
            "QUANTUM_AI_XPC_TRUSTED_BACKEND_REQUIREMENT",
            "QUANTUM_AI_XPC_TRUSTED_HELPER_REQUIREMENT",
        )
    )
    if not configured:
        return False
    keyring.set_keyring(QuantumAIKeychainBackend.from_environment())
    return True
