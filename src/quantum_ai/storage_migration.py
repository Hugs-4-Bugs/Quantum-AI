"""Copy-only migration of legacy Quantum-AI state into its protected App Group.

The migration never deletes, renames, chmods or modifies the source. Existing
destination files are never overwritten. SQLite databases are copied with the
SQLite backup API so WAL-backed committed state is included consistently.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import stat
import tempfile
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import quote

from . import storage

MANIFEST_NAME = "migration-manifest.json"
MIGRATION_VERSION = 1
MAX_TOTAL_BYTES = 4 * 1024 * 1024 * 1024
MAX_SINGLE_FILE_BYTES = 2 * 1024 * 1024 * 1024
DATA_FILES = (
    "calendar.sqlite3",
    "mail-monitor.sqlite3",
    "meetings.sqlite3",
    "attendance.sqlite3",
    "audit.jsonl",
    "active-roster.json",
)
CONFIG_FILES = ("host-id", "chatgpt-client-id")
SQLITE_FILES = {"calendar.sqlite3", "mail-monitor.sqlite3", "meetings.sqlite3", "attendance.sqlite3"}


class StorageMigrationError(RuntimeError):
    """A copy-only migration or its acceptance verification failed."""


def _lstat_regular(path: Path, label: str) -> os.stat_result:
    try:
        info = path.lstat()
    except OSError:
        raise StorageMigrationError(f"Could not inspect source {label}.") from None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise StorageMigrationError(f"Source {label} must be a regular non-symlink file.")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise StorageMigrationError(f"Source {label} is not owned by the current user.")
    if stat.S_IMODE(info.st_mode) & 0o077:
        raise StorageMigrationError(f"Source {label} must already have owner-only permissions.")
    if info.st_size > MAX_SINGLE_FILE_BYTES:
        raise StorageMigrationError(f"Source {label} exceeds the 2 GiB migration limit.")
    return info


def _validate_source_root(
    path: Path, label: str, *, require_private: bool = True
) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except OSError:
        raise StorageMigrationError(f"Could not inspect the legacy {label} directory.") from None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        raise StorageMigrationError(f"Legacy {label} path must be a real directory, not a symlink.")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise StorageMigrationError(f"Legacy {label} directory is not owned by the current user.")

    mode = stat.S_IMODE(info.st_mode)
    if require_private:
        if mode & 0o077:
            raise StorageMigrationError(f"Legacy {label} directory must have owner-only permissions.")
    else:
        # The canonical legacy data root may predate Quantum-AI's private-mode
        # directory policy (for example, 0755). Its allowlisted files are still
        # required to be owner-only by _lstat_regular, and the reports subtree
        # remains strictly private. Never change source permissions here.
        if (mode & 0o500) != 0o500:
            raise StorageMigrationError(
                f"Legacy {label} directory must be readable and searchable by its owner."
            )
        if mode & 0o022:
            raise StorageMigrationError(
                f"Legacy {label} directory must not be writable by group or others."
            )
    return True


def _reports_files(root: Path) -> list[Path]:
    if not _validate_source_root(root, "reports"):
        return []
    output: list[Path] = []
    for current, dirs, names in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        for name in list(dirs):
            child = current_path / name
            info = child.lstat()
            if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
                raise StorageMigrationError("The legacy reports tree contains an unsafe directory entry.")
            if hasattr(os, "getuid") and info.st_uid != os.getuid():
                raise StorageMigrationError("The legacy reports tree contains a directory with an unexpected owner.")
            if stat.S_IMODE(info.st_mode) & 0o077:
                raise StorageMigrationError("The legacy reports tree contains a non-private directory.")
        for name in names:
            path = current_path / name
            _lstat_regular(path, "report artifact")
            output.append(path)
    return sorted(output, key=lambda item: item.relative_to(root).as_posix())


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as handle:
            while True:
                chunk = handle.read(1024 * 1024)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        raise StorageMigrationError("A migration file could not be read safely.") from None
    return digest.hexdigest()


def _sqlite_fingerprint(path: Path) -> dict[str, Any]:
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True, timeout=10)
        try:
            check = connection.execute("PRAGMA quick_check").fetchone()
            if not check or check[0] != "ok":
                raise StorageMigrationError(f"SQLite integrity check failed for {path.name}.")
            tables = connection.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            counts = {}
            for name, _sql in tables:
                quoted = '"' + name.replace('"', '""') + '"'
                counts[name] = int(connection.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0])
            schema = [{"name": name, "sql": sql} for name, sql in tables]
            material = json.dumps({"schema": schema, "counts": counts}, sort_keys=True, separators=(",", ":"))
            return {
                "quick_check": "ok",
                "tables": counts,
                "logical_sha256": hashlib.sha256(material.encode("utf-8")).hexdigest(),
            }
        finally:
            connection.close()
    except StorageMigrationError:
        raise
    except sqlite3.Error:
        raise StorageMigrationError(f"SQLite database {path.name} could not be read consistently.") from None


def _copy_sqlite(source: Path, temporary: Path) -> dict[str, Any]:
    source_uri = source.resolve(strict=True).as_uri() + "?mode=ro"
    source_db = None
    destination_db = None
    try:
        source_db = sqlite3.connect(source_uri, uri=True, timeout=15)
        destination_db = sqlite3.connect(temporary, timeout=15)
        source_db.backup(destination_db, pages=256, sleep=0.01)
        destination_db.commit()
    except sqlite3.Error:
        raise StorageMigrationError(f"SQLite snapshot for {source.name} could not be copied.") from None
    finally:
        if destination_db is not None:
            destination_db.close()
        if source_db is not None:
            source_db.close()
    os.chmod(temporary, 0o600)
    return _sqlite_fingerprint(temporary)


def _ensure_destination_parent(parent: Path) -> None:
    try:
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = parent.lstat()
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise StorageMigrationError("An App Group migration destination directory is unsafe.")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise StorageMigrationError("An App Group migration destination has an unexpected owner.")
        os.chmod(parent, 0o700)
        if stat.S_IMODE(parent.stat().st_mode) & 0o077:
            raise StorageMigrationError("An App Group migration destination directory is not owner-only.")
    except StorageMigrationError:
        raise
    except OSError:
        raise StorageMigrationError("An App Group migration destination directory could not be prepared.") from None


def _install_copy(source: Path, destination: Path, *, sqlite_file: bool) -> dict[str, Any]:
    _ensure_destination_parent(destination.parent)
    source_info = _lstat_regular(source, source.name)
    source_fingerprint = _sqlite_fingerprint(source) if sqlite_file else None
    if destination.exists() or destination.is_symlink():
        existing = _lstat_regular(destination, "existing App Group destination")
        if sqlite_file:
            current = _sqlite_fingerprint(destination)
            if current["logical_sha256"] != source_fingerprint["logical_sha256"]:
                raise StorageMigrationError(f"An existing App Group file conflicts with {source.name}; no overwrite was attempted.")
        elif _sha256(source) != _sha256(destination):
            raise StorageMigrationError(f"An existing App Group file conflicts with {source.name}; no overwrite was attempted.")
        return {
            "size_bytes": existing.st_size,
            "sha256": _sha256(destination),
            "kind": "sqlite" if sqlite_file else "file",
            "sqlite": _sqlite_fingerprint(destination) if sqlite_file else None,
            "recovered_existing_copy": True,
        }

    temporary = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.migration-tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = None
    try:
        fd = os.open(temporary, flags, 0o600)
        os.close(fd)
        fd = None
        if sqlite_file:
            sqlite_fingerprint = _copy_sqlite(source, temporary)
        else:
            digest = hashlib.sha256()
            source_flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
            source_fd = os.open(source, source_flags)
            dest_fd = os.open(temporary, os.O_WRONLY | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0))
            try:
                source_now = os.fstat(source_fd)
                if not stat.S_ISREG(source_now.st_mode) or source_now.st_ino != source_info.st_ino or source_now.st_dev != source_info.st_dev:
                    raise StorageMigrationError(f"Source {source.name} changed during migration.")
                while True:
                    chunk = os.read(source_fd, 1024 * 1024)
                    if not chunk:
                        break
                    digest.update(chunk)
                    view = memoryview(chunk)
                    while view:
                        written = os.write(dest_fd, view)
                        if written <= 0:
                            raise StorageMigrationError("Short write during protected data migration.")
                        view = view[written:]
                os.fsync(dest_fd)
            finally:
                os.close(source_fd)
                os.close(dest_fd)
            sqlite_fingerprint = None
        os.chmod(temporary, 0o600)
        checksum = _sha256(temporary)
        try:
            os.link(temporary, destination, follow_symlinks=False)
        except FileExistsError:
            if sqlite_file:
                if _sqlite_fingerprint(destination)["logical_sha256"] != sqlite_fingerprint["logical_sha256"]:
                    raise StorageMigrationError(f"An App Group file conflicts with {source.name}; no overwrite was attempted.")
            elif _sha256(destination) != checksum:
                raise StorageMigrationError(f"An App Group file conflicts with {source.name}; no overwrite was attempted.")
        os.unlink(temporary)
        info = _lstat_regular(destination, "new App Group destination")
        return {
            "size_bytes": info.st_size,
            "sha256": _sha256(destination),
            "kind": "sqlite" if sqlite_file else "file",
            "sqlite": _sqlite_fingerprint(destination) if sqlite_file else None,
            "recovered_existing_copy": False,
        }
    except StorageMigrationError:
        raise
    except OSError:
        raise StorageMigrationError(f"Could not copy {source.name} into the protected App Group.") from None
    finally:
        if fd is not None:
            os.close(fd)
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def _read_manifest(root: Path) -> dict[str, Any] | None:
    path = root / "Data" / MANIFEST_NAME
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    except OSError:
        raise StorageMigrationError("Could not inspect the App Group migration manifest.") from None
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise StorageMigrationError("The App Group migration manifest must be a regular non-symlink file.")
    if hasattr(os, "getuid") and info.st_uid != os.getuid():
        raise StorageMigrationError("The App Group migration manifest has an unexpected owner.")
    if stat.S_IMODE(info.st_mode) & 0o077 or info.st_size > 4 * 1024 * 1024:
        raise StorageMigrationError("The App Group migration manifest is not private or exceeds its size limit.")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise StorageMigrationError("The App Group migration manifest is invalid.") from None


def verify_app_group_migration() -> dict[str, Any]:
    root = storage._validated_root()
    if root is None:
        raise StorageMigrationError("Protected App Group storage is not configured.")
    data = storage.data_dir(create=False)
    config = storage.config_dir(create=False)
    reports = storage.reports_dir(create=False)
    manifest = _read_manifest(root)
    if not isinstance(manifest, dict) or manifest.get("version") != MIGRATION_VERSION or manifest.get("status") != "complete":
        raise StorageMigrationError("Protected App Group data migration has not been completed.")
    entries = manifest.get("entries")
    if not isinstance(entries, list):
        raise StorageMigrationError("The App Group migration manifest has no valid file inventory.")
    roots = {"data": data, "config": config, "reports": reports}
    verified = 0
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("category") not in roots:
            raise StorageMigrationError("The App Group migration manifest contains an invalid entry.")
        relative = entry.get("relative_path")
        checksum = entry.get("sha256")
        if not isinstance(relative, str) or not relative or Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise StorageMigrationError("The App Group migration manifest contains an unsafe path.")
        if not isinstance(checksum, str) or len(checksum) != 64:
            raise StorageMigrationError("The App Group migration manifest contains an invalid checksum.")
        target = roots[entry["category"]] / relative
        _lstat_regular(target, "migrated file")
        if _sha256(target) != checksum:
            raise StorageMigrationError(f"Protected App Group file verification failed for {relative}.")
        if entry.get("kind") == "sqlite":
            current = _sqlite_fingerprint(target)
            expected = entry.get("sqlite")
            if not isinstance(expected, dict) or current.get("logical_sha256") != expected.get("logical_sha256"):
                raise StorageMigrationError(f"Protected SQLite verification failed for {relative}.")
        verified += 1
    return {"status": "complete", "files_verified": verified, "version": MIGRATION_VERSION}


def migrate_legacy_data(
    *,
    source_data_root: str | Path,
    source_config_root: str | Path,
) -> dict[str, Any]:
    """Copy allowlisted local state into the App Group; legacy sources remain untouched."""
    root = storage._validated_root()
    if root is None:
        raise StorageMigrationError("Protected App Group storage is not configured.")
    data_destination = storage.data_dir()
    config_destination = storage.config_dir()
    reports_destination = storage.reports_dir()
    existing_manifest = _read_manifest(root)
    if existing_manifest is not None:
        return verify_app_group_migration()

    data_root = Path(source_data_root).expanduser()
    config_root = Path(source_config_root).expanduser()
    data_exists = _validate_source_root(
        data_root, "data", require_private=False
    ) if data_root.exists() or data_root.is_symlink() else False
    config_exists = _validate_source_root(config_root, "config") if config_root.exists() or config_root.is_symlink() else False

    plan: list[tuple[str, Path, Path, bool]] = []
    for name in DATA_FILES:
        source = data_root / name
        if source.exists() or source.is_symlink():
            _lstat_regular(source, name)
            plan.append(("data", source, data_destination / name, name in SQLITE_FILES))
    for name in CONFIG_FILES:
        source = config_root / name
        if source.exists() or source.is_symlink():
            _lstat_regular(source, name)
            plan.append(("config", source, config_destination / name, False))
    reports_root = data_root / "reports"
    if data_exists and (reports_root.exists() or reports_root.is_symlink()):
        for source in _reports_files(reports_root):
            relative = source.relative_to(reports_root)
            plan.append(("reports", source, reports_destination / relative, False))

    total = sum(_lstat_regular(source, source.name).st_size for _category, source, _target, _sqlite in plan)
    if total > MAX_TOTAL_BYTES:
        raise StorageMigrationError("Legacy Quantum-AI data exceeds the 4 GiB protected migration limit.")
    if shutil.disk_usage(root).free < total + 256 * 1024 * 1024:
        raise StorageMigrationError("Insufficient free disk space for a verified copy plus a 256 MiB safety margin.")

    entries: list[dict[str, Any]] = []
    for category, source, destination, sqlite_file in plan:
        result = _install_copy(source, destination, sqlite_file=sqlite_file)
        entry = {
            "category": category,
            "relative_path": destination.relative_to(
                {"data": data_destination, "config": config_destination, "reports": reports_destination}[category]
            ).as_posix(),
            "source_name": source.name,
            **result,
        }
        entries.append(entry)

    manifest = {
        "version": MIGRATION_VERSION,
        "status": "complete",
        "migration_policy": "copy-only; legacy sources are preserved",
        "source_roots": {
            "data": str(data_root) if data_exists else None,
            "config": str(config_root) if config_exists else None,
        },
        "files_copied_or_verified": len(entries),
        "bytes_copied_or_verified": sum(item["size_bytes"] for item in entries),
        "entries": entries,
    }
    manifest_path = data_destination / MANIFEST_NAME
    payload = (json.dumps(manifest, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    temp = manifest_path.with_name(f".{MANIFEST_NAME}.{uuid.uuid4().hex}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = None
    try:
        fd = os.open(temp, flags, 0o600)
        with os.fdopen(fd, "wb") as handle:
            fd = None
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temp, manifest_path, follow_symlinks=False)
        os.unlink(temp)
    except FileExistsError:
        raise StorageMigrationError("An App Group migration manifest already exists; no overwrite was attempted.") from None
    except OSError:
        raise StorageMigrationError("The App Group migration manifest could not be committed safely.") from None
    finally:
        if fd is not None:
            os.close(fd)
        temp.unlink(missing_ok=True)

    return verify_app_group_migration()
