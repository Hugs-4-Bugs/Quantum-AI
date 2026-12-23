#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This acceptance test requires macOS, AppKit, WebKit and NSXPCConnection." >&2
  exit 78
fi

for command in swiftc codesign launchctl python3 awk; do
  command -v "$command" >/dev/null 2>&1 || { echo "Required command not found: $command" >&2; exit 69; }
done

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
readonly XPC_SOURCE="$REPO_ROOT/macos/CallerIsolationPrototype"
readonly SHARED_SOURCE="$REPO_ROOT/macos/Shared/BrokerContract.swift"
readonly HOST_SOURCE="$REPO_ROOT/macos/DashboardHostPrototype/DashboardHost.swift"
readonly WEB_DIR="$REPO_ROOT/macos/DashboardHostPrototype/Web"
readonly WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/quantum-ai-webkit-xpc.XXXXXX")"
readonly SERVICE_NAME="com.paragonel.quantumai.webkit-proof.$RANDOM.$RANDOM"
readonly LABEL="$SERVICE_NAME"
readonly SERVICE_PATH="$WORK_DIR/quantum-ai-xpc-service"
readonly HOST_PATH="$WORK_DIR/quantum-ai-dashboard-host"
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
  codesign --force --timestamp=none --sign - --identifier "$identifier" "$binary"
  codesign --verify --strict --verbose=2 "$binary"
}

code_directory_hash() {
  local binary="$1"
  local hash
  hash="$(codesign -d --verbose=4 "$binary" 2>&1 | awk -F= '/^CDHash=/{print toupper($2); exit}')"
  if [[ ! "$hash" =~ ^[A-F0-9]{40}$ ]]; then
    echo "Could not extract code-directory hash from $binary" >&2
    return 1
  fi
  printf '%s' "$hash"
}

echo "[1/5] Compile the XPC service and native WKWebView dashboard host"
swiftc -emit-library -emit-module -module-name QuantumAIContract \
  -Xlinker -install_name -Xlinker @rpath/libQuantumAIContract.dylib \
  -o "$WORK_DIR/libQuantumAIContract.dylib" "$SHARED_SOURCE"
swiftc -parse-as-library -warnings-as-errors -I "$WORK_DIR" -L "$WORK_DIR" -lQuantumAIContract \
  -Xlinker -rpath -Xlinker "$WORK_DIR" -framework Foundation \
  -o "$SERVICE_PATH" "$XPC_SOURCE/BrokerService.swift"
swiftc -parse-as-library -warnings-as-errors -I "$WORK_DIR" -L "$WORK_DIR" -lQuantumAIContract \
  -Xlinker -rpath -Xlinker "$WORK_DIR" -framework Foundation -framework AppKit -framework WebKit \
  -o "$HOST_PATH" "$HOST_SOURCE"

echo "[2/5] Sign both executables and pin their exact code-directory hashes"
sign_binary "$SERVICE_PATH" "com.paragonel.quantumai.webkit-broker"
sign_binary "$HOST_PATH" "com.paragonel.quantumai.webkit-dashboard-host"
HOST_CDHASH="$(code_directory_hash "$HOST_PATH")"
SERVICE_CDHASH="$(code_directory_hash "$SERVICE_PATH")"
HOST_REQUIREMENT="cdhash H\"$HOST_CDHASH\""
SERVICE_REQUIREMENT="cdhash H\"$SERVICE_CDHASH\""
echo "Dashboard host CDHash: $HOST_CDHASH"
echo "XPC service CDHash:     $SERVICE_CDHASH"

echo "[3/5] Register the XPC service with launchd and require the signed host"
python3 - "$PLIST_PATH" "$LABEL" "$SERVICE_PATH" "$SERVICE_NAME" "$HOST_REQUIREMENT" "$WORK_DIR" <<'PY'
import plistlib
import sys
from pathlib import Path

plist_path, label, executable, service_name, requirement, work_dir = sys.argv[1:]
root = Path(work_dir)
payload = {
    "Label": label,
    "ProgramArguments": [executable, service_name, requirement, "--test-launchd"],
    "MachServices": {service_name: True},
    "RunAtLoad": True,
    "KeepAlive": False,
    "StandardOutPath": str(root / "service.stdout.log"),
    "StandardErrorPath": str(root / "service.stderr.log"),
}
Path(plist_path).write_bytes(plistlib.dumps(payload, fmt=plistlib.FMT_XML, sort_keys=True))
PY
launchctl bootstrap "$DOMAIN" "$PLIST_PATH"
launchctl kickstart -k "$DOMAIN/$LABEL"

echo "[4/5] Run WKWebView JavaScript through the native XPC bridge"
python3 - "$HOST_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" "$WEB_DIR" <<'PY'
import subprocess
import sys

command = [sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], "--test"]
try:
    result = subprocess.run(command, timeout=45, capture_output=True, text=True)
except subprocess.TimeoutExpired:
    print("FAIL: WKWebView acceptance timed out.", file=sys.stderr)
    raise SystemExit(124)

sys.stdout.write(result.stdout or "")
sys.stderr.write(result.stderr or "")
output = (result.stdout or "") + "\n" + (result.stderr or "")

if result.returncode != 0 or "Quantum-AI startup failed:" in output:
    print(f"FAIL: native host acceptance failed (exit={result.returncode}).", file=sys.stderr)
    raise SystemExit(result.returncode or 1)

required = (
    "PASS: bundled main-frame JavaScript reached the pinned XPC broker through WKWebView and received its reply",
    "PASS: subframe bridge call rejected",
    "PASS: unsupported native operation rejected",
    "PASS: main-frame authorization request received a broker-issued Ed25519 proof",
    "PASS: external navigation rejected before leaving bundled content",
)
missing = [item for item in required if item not in output]
if missing:
    for item in missing:
        print(f"FAIL: missing evidence: {item}", file=sys.stderr)
    raise SystemExit(1)
PY

echo "[5/5] Verify the XPC service remains running"
if ! launchctl print "$DOMAIN/$LABEL" > "$WORK_DIR/service-after-test.txt" 2>&1; then
  cat "$WORK_DIR/service-after-test.txt" >&2
  echo "FAIL: launchd cannot find the XPC service." >&2
  exit 1
fi
if ! grep -Eq 'state = running|pid = [1-9][0-9]*' "$WORK_DIR/service-after-test.txt"; then
  cat "$WORK_DIR/service-after-test.txt" >&2
  echo "FAIL: launchd does not report a running XPC service." >&2
  exit 1
fi
echo "PASS: launchd reports the XPC service running after bridge calls."
echo "PASS: all required host-side bridge assertions were observed."
echo "LIMITATION: static prototype UI only; production dashboard integration remains incomplete."
