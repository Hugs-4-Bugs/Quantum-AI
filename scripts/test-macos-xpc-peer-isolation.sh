#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This acceptance test requires macOS and NSXPCListener." >&2
  exit 78
fi

for command in swiftc codesign security python3 launchctl awk; do
  command -v "$command" >/dev/null 2>&1 || { echo "Required command not found: $command" >&2; exit 69; }
done

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
readonly SOURCE_DIR="$REPO_ROOT/macos/CallerIsolationPrototype"
readonly WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/quantum-ai-xpc-proof.XXXXXX")"
readonly SERVICE_NAME="com.paragonel.quantumai.xpc-proof.$RANDOM.$RANDOM"
readonly LABEL="$SERVICE_NAME"
readonly SERVICE_PATH="$WORK_DIR/quantum-ai-xpc-service"
readonly CLIENT_PATH="$WORK_DIR/quantum-ai-xpc-client"
readonly ROGUE_PATH="$WORK_DIR/quantum-ai-xpc-rogue"
readonly PLIST_PATH="$WORK_DIR/$LABEL.plist"

DOMAIN="gui/$(id -u)"
if ! launchctl print "$DOMAIN" >/dev/null 2>&1; then
  DOMAIN="user/$(id -u)"
fi

cleanup() {
  launchctl bootout "$DOMAIN" "$PLIST_PATH" >/dev/null 2>&1 || true
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT

sign_binary() {
  local binary="$1"
  local identifier="$2"
  # Ad-hoc signatures are sufficient for this isolated CI proof of XPC's
  # peer code-identity matching. Production must use a stable, signed app identity.
  codesign --force --timestamp=none --sign - --identifier "$identifier" "$binary"
  codesign --verify --strict --verbose=2 "$binary"
}

code_directory_hash() {
  local binary="$1"
  local hash
  hash="$(codesign -d --verbose=4 "$binary" 2>&1 | awk -F= '/^CDHash=/{print toupper($2); exit}')"
  if [[ ! "$hash" =~ ^[A-F0-9]{40}$ ]]; then
    echo "Could not extract a valid code-directory hash from $binary" >&2
    return 1
  fi
  printf '%s' "$hash"
}

echo "[1/6] Compile native XPC broker and clients"
swiftc -warnings-as-errors -o "$SERVICE_PATH" \
  "$SOURCE_DIR/BrokerContract.swift" "$SOURCE_DIR/BrokerService.swift"
swiftc -warnings-as-errors -o "$CLIENT_PATH" \
  "$SOURCE_DIR/BrokerContract.swift" "$SOURCE_DIR/BrokerClient.swift"
swiftc -D ROGUE_CLIENT -warnings-as-errors -o "$ROGUE_PATH" \
  "$SOURCE_DIR/BrokerContract.swift" "$SOURCE_DIR/BrokerClient.swift"

echo "[2/6] Ad-hoc sign three independent executables"
sign_binary "$SERVICE_PATH" "com.paragonel.quantumai.xpc-service"
sign_binary "$CLIENT_PATH" "com.paragonel.quantumai.native-client"
sign_binary "$ROGUE_PATH" "com.paragonel.quantumai.native-client"

SERVICE_CDHASH="$(code_directory_hash "$SERVICE_PATH")"
CLIENT_CDHASH="$(code_directory_hash "$CLIENT_PATH")"
ROGUE_CDHASH="$(code_directory_hash "$ROGUE_PATH")"
if [[ "$CLIENT_CDHASH" == "$ROGUE_CDHASH" ]]; then
  echo "Trusted and rogue executables unexpectedly have identical code-directory hashes." >&2
  exit 1
fi
echo "Broker CDHash:  $SERVICE_CDHASH"
echo "Client CDHash:  $CLIENT_CDHASH"
echo "Rogue CDHash:   $ROGUE_CDHASH"

CLIENT_REQUIREMENT="cdhash H\"$CLIENT_CDHASH\""
SERVICE_REQUIREMENT="cdhash H\"$SERVICE_CDHASH\""

echo "[3/6] Register the broker as a temporary per-user launchd Mach service"
python3 - "$PLIST_PATH" "$LABEL" "$SERVICE_PATH" "$SERVICE_NAME" "$CLIENT_REQUIREMENT" "$WORK_DIR" <<'PY'
import plistlib
import sys
from pathlib import Path

plist_path, label, executable, service_name, requirement, work_dir = sys.argv[1:]
root = Path(work_dir)
payload = {
    "Label": label,
    "ProgramArguments": [executable, service_name, requirement],
    "MachServices": {service_name: True},
    "RunAtLoad": True,
    "KeepAlive": False,
    "StandardOutPath": str(root / "service.stdout.log"),
    "StandardErrorPath": str(root / "service.stderr.log"),
}
Path(plist_path).write_bytes(plistlib.dumps(payload, fmt=plistlib.FMT_XML, sort_keys=True))
PY
launchctl bootstrap "$DOMAIN" "$PLIST_PATH"

echo "[4/6] Confirm mutual authentication for the exact trusted code hash"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" allow; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "[5/7] Confirm the XPC broker issues an Ed25519 proof bound to a dashboard request"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" proof; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "[6/7] Confirm a different same-user executable is rejected"
if ! "$ROGUE_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" deny; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "[7/7] Confirm broker remains healthy after rejecting the rogue client"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" allow; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "PASS: XPC accepted the pinned client CDHash, issued a request-bound Ed25519 proof, rejected a different same-user executable, and remained healthy for a subsequent trusted call."
echo "LIMITATION: this proves only XPC peer code-identity matching; it does not protect HTTP dashboard routes until all bypasses are removed."
