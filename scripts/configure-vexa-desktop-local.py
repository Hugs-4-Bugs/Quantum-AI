#!/usr/bin/env python3
"""Point Vexa Desktop at the local Whisper endpoint and disable optional extras."""
from __future__ import annotations

import json
import os
import stat
import tempfile
from pathlib import Path

SETTINGS = (
    Path.home() / "Library/Application Support/ai.vexa.granola/settings.json"
)
LOCAL_ENDPOINT = "http://127.0.0.1:8083"
MAX_SETTINGS_BYTES = 128_000


def main() -> int:
    if os.uname().sysname != "Darwin":
        raise SystemExit("This configuration helper is macOS-only.")
    directory = SETTINGS.parent
    if directory.is_symlink():
        raise SystemExit("STOP: Vexa Desktop settings directory is a symlink.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.stat()
    if not stat.S_ISDIR(info.st_mode) or (
        hasattr(os, "getuid") and info.st_uid != os.getuid()
    ):
        raise SystemExit("STOP: Vexa Desktop settings directory is not owned by this user.")

    if SETTINGS.is_symlink():
        raise SystemExit("STOP: Vexa Desktop settings file is a symlink.")
    if SETTINGS.exists():
        info = SETTINGS.stat()
        if not stat.S_ISREG(info.st_mode) or (
            hasattr(os, "getuid") and info.st_uid != os.getuid()
        ):
            raise SystemExit("STOP: Vexa Desktop settings file is not a user-owned regular file.")
        if info.st_size > MAX_SETTINGS_BYTES:
            raise SystemExit("STOP: Vexa Desktop settings file exceeds the safety limit.")
        try:
            settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            raise SystemExit("STOP: Vexa Desktop settings file is invalid; preserve it for inspection.")
        if not isinstance(settings, dict):
            raise SystemExit("STOP: Vexa Desktop settings root must be a JSON object.")
    else:
        settings = {}

    # Preserve api_token and every unrelated setting. Never print credentials.
    settings.update({
        "endpoint_url": LOCAL_ENDPOINT,
        "capture_mic": True,
        "capture_system": True,
        "capture_frames": False,
        "diarize": False,
    })

    fd, temporary = tempfile.mkstemp(
        prefix=".settings.", suffix=".tmp", dir=str(directory)
    )
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(settings, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, SETTINGS)
        os.chmod(SETTINGS, 0o600)
        dir_fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise

    print("Vexa Desktop local capture settings updated.")
    print("Endpoint: " + LOCAL_ENDPOINT)
    print("Microphone: enabled")
    print("System audio: enabled")
    print("Screen-frame capture: disabled")
    print("Optional diarization: disabled")
    print("Existing API token and unrelated settings were preserved and not printed.")
    print("Review the token in Vexa Desktop Settings; use only a token for this local endpoint.")
    print("Quit and relaunch Vexa Desktop before recording.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
