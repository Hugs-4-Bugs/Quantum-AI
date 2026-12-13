#!/bin/sh
set -eu

QUANTUM_AI_BIN="$(command -v quantum-ai || true)"
if [ -z "$QUANTUM_AI_BIN" ]; then
  echo "quantum-ai is not on PATH. Activate the project virtualenv first." >&2
  exit 2
fi

LAUNCH_AGENTS="$HOME/Library/LaunchAgents"
LOG_DIR="$HOME/Library/Logs/Quantum-AI"
PLIST_PATH="$LAUNCH_AGENTS/com.paragonel.quantum-ai.monitor.plist"
mkdir -p "$LAUNCH_AGENTS" "$LOG_DIR"

python3 - "$QUANTUM_AI_BIN" "$PLIST_PATH" "$LOG_DIR" <<'PY'
import plistlib
import sys
from pathlib import Path

binary, plist_path, log_dir = sys.argv[1:]
payload = {
    "Label": "com.paragonel.quantum-ai.monitor",
    "ProgramArguments": [binary, "monitor", "once"],
    "RunAtLoad": True,
    "StartInterval": 3600,
    "ProcessType": "Background",
    "StandardOutPath": str(Path(log_dir) / "monitor.out.log"),
    "StandardErrorPath": str(Path(log_dir) / "monitor.err.log"),
}
with open(plist_path, "wb") as stream:
    plistlib.dump(payload, stream, sort_keys=True)
Path(plist_path).chmod(0o600)
PY

DOMAIN="gui/$(id -u)"
launchctl bootout "$DOMAIN" "$PLIST_PATH" >/dev/null 2>&1 || true
launchctl bootstrap "$DOMAIN" "$PLIST_PATH"
launchctl kickstart -k "$DOMAIN/com.paragonel.quantum-ai.monitor"

echo "Installed hourly Quantum-AI mailbox/Calendar monitor."
echo "LaunchAgent: $PLIST_PATH"
echo "Logs: $LOG_DIR"
echo "The job scans Hostinger Inbox/Sent and syncs Google Calendar; it never sends mail or joins meetings."
