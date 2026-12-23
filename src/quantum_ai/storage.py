"""Authoritative local storage locations for the Quantum-AI application.

The bundled macOS application uses a System Integrity Protection protected
App Group container. CLI/development runs retain the historic per-user layout.
The App Group path is supplied only by the signed native host; there is no
fallback to an unprotected directory when app-group mode is required.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

LEGACY_DATA_ROOT = Path.home() / ".local" / "share" / "quantum-ai"
LEGACY_CONFIG_ROOT = Path.home() / ".config" / "quantum-ai"
APP_GROUP_ENV = "QUANTUM_AI_APP_GROUP_CONTAINER"
REQUIRE_APP_GROUP_ENV = "QUANTUM_AI_REQUIRE_APP_GROUP"
_DATA_DIR = "Data"
_CONFIG_DIR = "Config"
_REPORTS_DIR = "Reports"


class StorageConfigurationError(RuntimeError):
    """Protected local storage is missing or failed its ownership checks."""


def app_group_required() -> bool:
    value = os.environ.get(REQUIRE_APP_GROUP_ENV, "").strip()
    if value not in {"", "0", "1"}:
        raise StorageConfigurationError("Invalid app-group storage requirement flag.")
    return value == "1"


def _validated_root() -> Path | None:
    raw = os.environ.get(APP_GROUP_ENV, "").strip()
    required = app_group_required()
    if not raw:
        if required:
            raise StorageConfigurationError(
                "The signed Quantum-AI app did not provide its protected App Group container."
            )
        return None
    candidate = Path(raw)
    if not candidate.is_absolute():
        raise StorageConfigurationError("The App Group container path must be absolute.")
    try:
        info = candidate.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise StorageConfigurationError("The App Group container must be a real directory, not a symlink.")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise StorageConfigurationError("The App Group container is not owned by the current user.")
        root = candidate.resolve(strict=True)
        if not root.is_dir():
            raise StorageConfigurationError("The App Group container is unavailable.")
        return root
    except StorageConfigurationError:
        raise
    except OSError:
        raise StorageConfigurationError("The protected App Group container could not be inspected.") from None


def _ensure_private_child(root: Path, child_name: str) -> Path:
    if child_name not in {_DATA_DIR, _CONFIG_DIR, _REPORTS_DIR}:
        raise StorageConfigurationError("Unknown Quantum-AI storage directory.")
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    root_fd: int | None = None
    child_fd: int | None = None
    try:
        root_fd = os.open(root, flags)
        try:
            os.mkdir(child_name, 0o700, dir_fd=root_fd)
        except FileExistsError:
            pass
        child_fd = os.open(child_name, flags, dir_fd=root_fd)
        info = os.fstat(child_fd)
        if not stat.S_ISDIR(info.st_mode):
            raise StorageConfigurationError("A Quantum-AI App Group storage path is not a directory.")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise StorageConfigurationError("A Quantum-AI App Group storage path has an unexpected owner.")
        os.fchmod(child_fd, 0o700)
        info = os.fstat(child_fd)
        if stat.S_IMODE(info.st_mode) & 0o077:
            raise StorageConfigurationError("A Quantum-AI App Group storage directory is not owner-only.")
        return root / child_name
    except StorageConfigurationError:
        raise
    except OSError:
        raise StorageConfigurationError("A protected Quantum-AI App Group directory could not be opened safely.") from None
    finally:
        if child_fd is not None:
            os.close(child_fd)
        if root_fd is not None:
            os.close(root_fd)


def data_dir(*, create: bool = True) -> Path:
    root = _validated_root()
    if root is None:
        return LEGACY_DATA_ROOT
    return _ensure_private_child(root, _DATA_DIR) if create else root / _DATA_DIR


def config_dir(*, create: bool = True) -> Path:
    root = _validated_root()
    if root is None:
        return LEGACY_CONFIG_ROOT
    return _ensure_private_child(root, _CONFIG_DIR) if create else root / _CONFIG_DIR


def reports_dir(*, create: bool = True) -> Path:
    root = _validated_root()
    if root is None:
        configured = os.environ.get("QUANTUM_REPORTS_DIR", "").strip()
        path = Path(configured).expanduser() if configured else LEGACY_DATA_ROOT / "reports"
        if create:
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        return path
    expected = _ensure_private_child(root, _REPORTS_DIR) if create else root / _REPORTS_DIR
    configured = os.environ.get("QUANTUM_REPORTS_DIR", "").strip()
    if configured:
        try:
            configured_path = Path(configured).expanduser().resolve(strict=True)
            expected_path = expected.resolve(strict=True)
        except (OSError, RuntimeError):
            raise StorageConfigurationError(
                "App-bundled reports must resolve to the protected App Group container."
            ) from None
        if configured_path != expected_path:
            raise StorageConfigurationError("App-bundled reports must remain inside the protected App Group container.")
    return expected


def data_path(name: str, *, create_parent: bool = True) -> Path:
    if not isinstance(name, str) or not name or Path(name).name != name or name in {".", ".."}:
        raise StorageConfigurationError("A local storage filename must be a simple basename.")
    root = data_dir(create=create_parent)
    return root / name


def config_path(name: str, *, create_parent: bool = True) -> Path:
    if not isinstance(name, str) or not name or Path(name).name != name or name in {".", ".."}:
        raise StorageConfigurationError("A local configuration filename must be a simple basename.")
    root = config_dir(create=create_parent)
    return root / name


def migration_manifest_path() -> Path:
    return data_path("migration-manifest.json")
