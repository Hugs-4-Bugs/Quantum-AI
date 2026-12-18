#!/bin/sh
set -eu
umask 077

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
QUANTUM_AI_BIN="${QUANTUM_AI_BIN:-}"
if [ -z "$QUANTUM_AI_BIN" ]; then
  QUANTUM_AI_BIN="$(command -v quantum-ai || true)"
fi
if [ -z "$QUANTUM_AI_BIN" ] && [ -x "$REPO_ROOT/.venv/bin/quantum-ai" ]; then
  QUANTUM_AI_BIN="$REPO_ROOT/.venv/bin/quantum-ai"
fi
if [ -z "$QUANTUM_AI_BIN" ] || [ ! -x "$QUANTUM_AI_BIN" ]; then
  echo "quantum-ai executable not found. Run: bash scripts/bootstrap-macos.sh" >&2
  exit 2
fi
case "$QUANTUM_AI_BIN" in
  /*) ;;
  *) echo "quantum-ai must resolve to an absolute executable path." >&2; exit 2 ;;
esac
QUANTUM_AI_BIN="$(cd "$(dirname "$QUANTUM_AI_BIN")" && pwd)/$(basename "$QUANTUM_AI_BIN")"
QUANTUM_AI_DIR="$(dirname "$QUANTUM_AI_BIN")"
if [ -x "$QUANTUM_AI_DIR/python" ]; then
  QUANTUM_AI_PYTHON="$QUANTUM_AI_DIR/python"
else
  QUANTUM_AI_SHEBANG="$(head -n 1 "$QUANTUM_AI_BIN" || true)"
  case "$QUANTUM_AI_SHEBANG" in
    '#!'*)
      QUANTUM_AI_PYTHON="${QUANTUM_AI_SHEBANG#\#!}"
      ;;
    *)
      QUANTUM_AI_PYTHON=""
      ;;
  esac
fi
if [ -z "$QUANTUM_AI_PYTHON" ] || [ ! -x "$QUANTUM_AI_PYTHON" ]; then
  echo "Could not locate the Python interpreter used by quantum-ai. Re-run scripts/bootstrap-macos.sh." >&2
  exit 2
fi

LAUNCH_AGENTS="$HOME/Library/LaunchAgents"
LOG_DIR="$HOME/Library/Logs/Quantum-AI"
MONITOR_PLIST="$LAUNCH_AGENTS/com.paragonel.quantum-ai.monitor.plist"
DASHBOARD_PLIST="$LAUNCH_AGENTS/com.paragonel.quantum-ai.dashboard.plist"
if [ -e "$MONITOR_PLIST" ] || [ -e "$DASHBOARD_PLIST" ]; then
  echo "A Quantum-AI LaunchAgent plist already exists. Refusing to overwrite it." >&2
  echo "Review the existing files in $LAUNCH_AGENTS and back them up before changing them." >&2
  exit 2
fi

if [ -L "$LOG_DIR" ] || { [ -e "$LOG_DIR" ] && [ ! -d "$LOG_DIR" ]; }; then
  echo "Quantum-AI log path must be a real directory, not a symlink or file." >&2
  exit 2
fi
mkdir -p "$LAUNCH_AGENTS" "$LOG_DIR"
chmod 700 "$LOG_DIR"

QUANTUM_AI_BIN="$QUANTUM_AI_BIN" QUANTUM_MONITOR_PLIST="$MONITOR_PLIST" QUANTUM_DASHBOARD_PLIST="$DASHBOARD_PLIST" QUANTUM_LOG_DIR="$LOG_DIR" \
  "$QUANTUM_AI_PYTHON" - <<'PY'
import os
import plistlib
import sys
from pathlib import Path

cli = os.environ["QUANTUM_AI_BIN"]
monitor_path = os.environ["QUANTUM_MONITOR_PLIST"]
dashboard_path = os.environ["QUANTUM_DASHBOARD_PLIST"]
log_dir = os.environ["QUANTUM_LOG_DIR"]

monitor = {
    "Label": "com.paragonel.quantum-ai.monitor",
    "ProgramArguments": [cli, "monitor", "once"],
    "RunAtLoad": True,
    "StartInterval": 3600,
    "ProcessType": "Background",
    "StandardOutPath": str(Path(log_dir) / "monitor.out.log"),
    "StandardErrorPath": str(Path(log_dir) / "monitor.err.log"),
}
dashboard = {
    "Label": "com.paragonel.quantum-ai.dashboard",
    "ProgramArguments": [cli, "dashboard", "--port", "8765"],
    "RunAtLoad": True,
    "ProcessType": "Background",
    "StandardOutPath": str(Path(log_dir) / "dashboard.out.log"),
    "StandardErrorPath": str(Path(log_dir) / "dashboard.err.log"),
}
created = []
try:
    for plist_path, payload in ((monitor_path, monitor), (dashboard_path, dashboard)):
        with open(plist_path, "xb") as stream:
            created.append(plist_path)
            plistlib.dump(payload, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        Path(plist_path).chmod(0o600)
except Exception:
    for plist_path in reversed(created):
        try:
            Path(plist_path).unlink()
        except OSError:
            pass
    raise
PY

# Record filesystem identities so rollback removes only the plist files
# created by this installer invocation, never a file replaced by another actor.
plist_identity() {
  "$QUANTUM_AI_PYTHON" -c 'import os,sys; s=os.stat(sys.argv[1], follow_symlinks=False); print(f"{s.st_dev}:{s.st_ino}")' "$1"
}
MONITOR_PLIST_IDENTITY="$(plist_identity "$MONITOR_PLIST")"
DASHBOARD_PLIST_IDENTITY="$(plist_identity "$DASHBOARD_PLIST")"

DOMAIN="gui/$(id -u)"
MONITOR_BOOTSTRAPPED=0
DASHBOARD_BOOTSTRAPPED=0

remove_created_plist() {
  path="$1"
  expected_identity="$2"
  if [ -f "$path" ] && [ ! -L "$path" ]; then
    current_identity="$(plist_identity "$path" 2>/dev/null || true)"
    if [ -n "$current_identity" ] && [ "$current_identity" = "$expected_identity" ]; then
      rm -f "$path"
    else
      echo "WARNING: preserving changed LaunchAgent path during rollback: $path" >&2
    fi
  fi
}

rollback_launch_agents() {
  result=$?
  trap - EXIT
  if [ "$result" -ne 0 ]; then
    if [ "$DASHBOARD_BOOTSTRAPPED" -eq 1 ]; then
      if ! launchctl bootout "$DOMAIN" "$DASHBOARD_PLIST" >/dev/null 2>&1; then
        echo "WARNING: dashboard LaunchAgent rollback failed; inspect $DASHBOARD_PLIST." >&2
      fi
    fi
    if [ "$MONITOR_BOOTSTRAPPED" -eq 1 ]; then
      if ! launchctl bootout "$DOMAIN" "$MONITOR_PLIST" >/dev/null 2>&1; then
        echo "WARNING: monitor LaunchAgent rollback failed; inspect $MONITOR_PLIST." >&2
      fi
    fi
    remove_created_plist "$DASHBOARD_PLIST" "$DASHBOARD_PLIST_IDENTITY"
    remove_created_plist "$MONITOR_PLIST" "$MONITOR_PLIST_IDENTITY"
  fi
  return "$result"
}
trap rollback_launch_agents EXIT

launchctl bootstrap "$DOMAIN" "$MONITOR_PLIST"
MONITOR_BOOTSTRAPPED=1
launchctl bootstrap "$DOMAIN" "$DASHBOARD_PLIST"
DASHBOARD_BOOTSTRAPPED=1
launchctl kickstart -k "$DOMAIN/com.paragonel.quantum-ai.monitor"
launchctl kickstart -k "$DOMAIN/com.paragonel.quantum-ai.dashboard"
trap - EXIT

echo "Installed Quantum-AI local services."
echo "Mailbox/Calendar monitor: once at login and every 60 minutes while the Mac is awake."
echo "Dashboard: http://127.0.0.1:8765 (loopback only)."
echo "LaunchAgents: $MONITOR_PLIST and $DASHBOARD_PLIST"
echo "Logs: $LOG_DIR"
echo "No email or invitation is sent and no meeting is joined by these services."
