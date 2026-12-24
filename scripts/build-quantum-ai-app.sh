#!/usr/bin/env bash
set -euo pipefail

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
readonly MACOS_DIR="$REPO_ROOT/macos"
readonly PACKAGE_DIR="$MACOS_DIR"
readonly APP_BUNDLE_ID="com.paragonel.quantumai"
readonly KEYCHAIN_CLIENT_ID="${APP_BUNDLE_ID}.keychain-client"


for command in python3 swift codesign plutil; do
  command -v "$command" >/dev/null 2>&1 || {
    echo "Required macOS packaging command not found: $command" >&2
    exit 69
  }
done
if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "The Quantum-AI .app bundle must be built on macOS." >&2
  exit 78
fi

readonly BUILD_MODE="${QUANTUM_AI_BUILD_MODE:-validation}"
readonly PYTHON="${QUANTUM_AI_PYTHON:-python3}"
readonly OUTPUT_DIR="${QUANTUM_AI_OUTPUT_DIR:-$REPO_ROOT/build-artifacts/quantum-ai-app}"
readonly APP_PATH="$OUTPUT_DIR/Quantum-AI.app"
readonly TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/quantum-ai-app-build.XXXXXX")"
trap 'rm -rf "$TEMP_DIR"' EXIT

if [[ "$BUILD_MODE" != "validation" && "$BUILD_MODE" != "release" ]]; then
  echo "QUANTUM_AI_BUILD_MODE must be validation or release." >&2
  exit 64
fi
if [[ -e "$APP_PATH" ]]; then
  echo "Refusing to overwrite existing bundle: $APP_PATH" >&2
  exit 73
fi
if [[ "$BUILD_MODE" == "release" ]]; then
  readonly TEAM_ID="${QUANTUM_AI_TEAM_ID:-}"
  readonly APP_GROUP_ID="${QUANTUM_AI_APP_GROUP_ID:-}"
  readonly SIGNING_IDENTITY="${QUANTUM_AI_SIGNING_IDENTITY:-}"
  [[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 15 ]] || {
    echo "The protected App Group release path requires macOS 15 or newer." >&2
    exit 78
  }
  [[ "$TEAM_ID" =~ ^[A-Z0-9]{10}$ ]] || {
    echo "QUANTUM_AI_TEAM_ID must be the 10-character Apple Team ID." >&2
    exit 64
  }
  [[ "$APP_GROUP_ID" == "$TEAM_ID".* && "$APP_GROUP_ID" != "group."* ]] || {
    echo "Use the macOS unprovisioned App Group form TEAM_ID.group-name; group.* is intentionally not used." >&2
    exit 64
  }
  [[ "$SIGNING_IDENTITY" == "Apple Development:"* || "$SIGNING_IDENTITY" == "Developer ID Application:"* ]] || {
    echo "A real Apple Development or Developer ID Application identity is required for a signed local release bundle." >&2
    exit 64
  }
  security find-identity -v -p codesigning | grep -Fq "$SIGNING_IDENTITY" || {
    echo "The selected Apple code-signing identity is not present in the local Keychain." >&2
    exit 78
  }
  case "$SIGNING_IDENTITY" in
    "Apple Development:"*) echo "Using local Apple Development signing; this package is not notarized for public distribution." ;;
    "Developer ID Application:"*) echo "Using Developer ID Application signing; notarization is a separate release gate." ;;
  esac
else
  TEAM_ID=""
  APP_GROUP_ID=""
  SIGNING_IDENTITY="-"
fi

# XPC service bundle identifiers are children of the host app's bundle ID.
# The App Group identifier is a separate security/storage namespace and must
# never change LaunchServices/XPC service identity in a signed release build.
SERVICE_BUNDLE_ID="${APP_BUNDLE_ID}.broker"
KEYCHAIN_SERVICE_BUNDLE_ID="${APP_BUNDLE_ID}.keychain-broker"
SERVICE_NAME="$SERVICE_BUNDLE_ID"
KEYCHAIN_SERVICE_NAME="$KEYCHAIN_SERVICE_BUNDLE_ID"

echo "[1/7] Build the Python backend as a bundled executable"

run_backend_pyinstaller() {
  "$PYTHON" -m PyInstaller \
    --noconfirm --clean --onefile --name QuantumAIBackend \
    "$@" \
    --paths "$REPO_ROOT/src" \
    --collect-all keyring --collect-all jwt --collect-all cryptography \
    --hidden-import keyring.backends.macOS \
    --distpath "$TEMP_DIR/python-dist" \
    --workpath "$TEMP_DIR/python-work" \
    --specpath "$TEMP_DIR/python-spec" \
    "$REPO_ROOT/scripts/quantum_ai_backend_entrypoint.py"
}

if [[ "$BUILD_MODE" == "release" ]]; then
  echo "Signing all embedded Python binaries with: $SIGNING_IDENTITY"
  run_backend_pyinstaller --codesign-identity "$SIGNING_IDENTITY"
else
  run_backend_pyinstaller
fi

echo "[2/7] Build the native Quantum-AI host and embedded XPC broker"
swift build --package-path "$PACKAGE_DIR" --build-path "$TEMP_DIR/swift-build" \
  --configuration release --product QuantumAIHost
swift build --package-path "$PACKAGE_DIR" --build-path "$TEMP_DIR/swift-build" \
  --configuration release --product QuantumAIBroker
swift build --package-path "$PACKAGE_DIR" --build-path "$TEMP_DIR/swift-build" \
  --configuration release --product QuantumAIKeychainBroker
swift build --package-path "$PACKAGE_DIR" --build-path "$TEMP_DIR/swift-build" \
  --configuration release --product QuantumAIKeychainClient
swift build --package-path "$PACKAGE_DIR" --build-path "$TEMP_DIR/swift-build" \
  --configuration release --product QuantumAIContract

readonly SWIFT_BIN="$TEMP_DIR/swift-build/release"
[[ -x "$SWIFT_BIN/QuantumAIHost" && -x "$SWIFT_BIN/QuantumAIBroker" && -x "$SWIFT_BIN/QuantumAIKeychainBroker" && -x "$SWIFT_BIN/QuantumAIKeychainClient" ]] || {
  echo "Swift package did not produce all four native executables." >&2
  exit 1
}
readonly CONTRACT_LIBRARY="$(find "$TEMP_DIR/swift-build" -type f -name 'libQuantumAIContract.dylib' -print -quit)"
[[ -n "$CONTRACT_LIBRARY" && -f "$CONTRACT_LIBRARY" ]] || {
  echo "Swift package did not produce the shared XPC contract library under $TEMP_DIR/swift-build." >&2
  find "$TEMP_DIR/swift-build" -iname '*QuantumAIContract*' -print >&2
  exit 1
}

echo "[3/7] Assemble one Quantum-AI application bundle"
readonly CONTENTS="$APP_PATH/Contents"
readonly XPC_PATH="$CONTENTS/XPCServices/$SERVICE_BUNDLE_ID.xpc"
readonly KEYCHAIN_XPC_PATH="$CONTENTS/XPCServices/$KEYCHAIN_SERVICE_BUNDLE_ID.xpc"
mkdir -p "$CONTENTS/MacOS" "$CONTENTS/Helpers" "$CONTENTS/Frameworks" \
  "$CONTENTS/Resources" "$XPC_PATH/Contents/MacOS" "$KEYCHAIN_XPC_PATH/Contents/MacOS"
cp "$SWIFT_BIN/QuantumAIHost" "$CONTENTS/MacOS/QuantumAIHost"
cp "$SWIFT_BIN/QuantumAIBroker" "$XPC_PATH/Contents/MacOS/QuantumAIBroker"
cp "$SWIFT_BIN/QuantumAIKeychainBroker" "$KEYCHAIN_XPC_PATH/Contents/MacOS/QuantumAIKeychainBroker"
cp "$CONTRACT_LIBRARY" "$CONTENTS/Frameworks/libQuantumAIContract.dylib"
cp "$SWIFT_BIN/QuantumAIKeychainClient" "$CONTENTS/Helpers/QuantumAIKeychainClient"
cp "$TEMP_DIR/python-dist/QuantumAIBackend" "$CONTENTS/Helpers/QuantumAIBackend"
chmod 755 "$CONTENTS/MacOS/QuantumAIHost" "$XPC_PATH/Contents/MacOS/QuantumAIBroker" \
  "$KEYCHAIN_XPC_PATH/Contents/MacOS/QuantumAIKeychainBroker" \
  "$CONTENTS/Helpers/QuantumAIKeychainClient" "$CONTENTS/Helpers/QuantumAIBackend"

echo "[4/7] Write sealed application and XPC service metadata"
export QUANTUM_AI_BUNDLE_MODE="$BUILD_MODE"
export QUANTUM_AI_BUNDLE_TEAM_ID="$TEAM_ID"
export QUANTUM_AI_BUNDLE_GROUP_ID="$APP_GROUP_ID"
export QUANTUM_AI_BUNDLE_SERVICE_ID="$SERVICE_BUNDLE_ID"
export QUANTUM_AI_BUNDLE_KEYCHAIN_SERVICE_ID="$KEYCHAIN_SERVICE_BUNDLE_ID"
export QUANTUM_AI_BUNDLE_KEYCHAIN_CLIENT_ID="$KEYCHAIN_CLIENT_ID"
python3 - "$CONTENTS/Info.plist" "$XPC_PATH/Contents/Info.plist" "$KEYCHAIN_XPC_PATH/Contents/Info.plist" <<'PY'
import os
import plistlib
import sys
from pathlib import Path

app_info_path, service_info_path, keychain_service_info_path = map(Path, sys.argv[1:])
mode = os.environ["QUANTUM_AI_BUNDLE_MODE"]
team = os.environ["QUANTUM_AI_BUNDLE_TEAM_ID"]
group = os.environ["QUANTUM_AI_BUNDLE_GROUP_ID"]
app_id = "com.paragonel.quantumai"
service_id = os.environ["QUANTUM_AI_BUNDLE_SERVICE_ID"]
keychain_service_id = os.environ["QUANTUM_AI_BUNDLE_KEYCHAIN_SERVICE_ID"]
keychain_client_id = os.environ["QUANTUM_AI_BUNDLE_KEYCHAIN_CLIENT_ID"]

if mode == "release":
    host_requirement = (
        f'identifier "{app_id}" and anchor apple generic and '
        f'certificate leaf[subject.OU] = "{team}"'
    )
    backend_requirement = (
        f'identifier "{app_id}.backend" and anchor apple generic and '
        f'certificate leaf[subject.OU] = "{team}"'
    )
    keychain_client_requirement = (
        f'identifier "{keychain_client_id}" and anchor apple generic and '
        f'certificate leaf[subject.OU] = "{team}"'
    )
    service_requirement = (
        f'identifier "{service_id}" and anchor apple generic and '
        f'certificate leaf[subject.OU] = "{team}"'
    )
    keychain_service_requirement = (
        f'identifier "{keychain_service_id}" and anchor apple generic and '
        f'certificate leaf[subject.OU] = "{team}"'
    )
else:
    # Validation-only identifiers are for launch tests, not a production trust decision.
    host_requirement = f'identifier "{app_id}"'
    backend_requirement = f'identifier "{app_id}.backend"'
    keychain_client_requirement = f'identifier "{keychain_client_id}"'
    service_requirement = f'identifier "{service_id}"'
    keychain_service_requirement = f'identifier "{keychain_service_id}"'

app = {
    "CFBundleDevelopmentRegion": "en",
    "CFBundleExecutable": "QuantumAIHost",
    "CFBundleIdentifier": app_id,
    "CFBundleInfoDictionaryVersion": "6.0",
    "CFBundleName": "Quantum-AI",
    "CFBundlePackageType": "APPL",
    "CFBundleShortVersionString": "1.0.0",
    "CFBundleVersion": "1",
    "LSMinimumSystemVersion": "15.0",
    "NSHighResolutionCapable": True,
    "NSPrincipalClass": "NSApplication",
    "QuantumAIServiceName": service_id,
    "QuantumAITrustedBrokerRequirement": service_requirement,
    "QuantumAITrustedHostRequirement": host_requirement,
    "QuantumAITrustedBackendRequirement": backend_requirement,
    "QuantumAITrustedKeychainClientRequirement": keychain_client_requirement,
    "QuantumAIKeychainServiceName": keychain_service_id,
    "QuantumAITrustedKeychainBrokerRequirement": keychain_service_requirement,
    "QuantumAIAppGroupIdentifier": group,
    "QuantumAIBundleMode": mode,
}
service_common = {
    "CFBundleDevelopmentRegion": "en",
    "CFBundleInfoDictionaryVersion": "6.0",
    "CFBundlePackageType": "XPC!",
    "CFBundleShortVersionString": "1.0.0",
    "CFBundleVersion": "1",
    "XPCService": {
        "ServiceType": "Application",
        "RunLoopType": "NSRunLoop",
        "JoinExistingSession": True,
    },
}
service = {
    **service_common,
    "CFBundleExecutable": "QuantumAIBroker",
    "CFBundleIdentifier": service_id,
    "CFBundleName": "Quantum-AI Approval Broker",
    # The approval broker accepts the native host only. Keychain helper is NOT trusted here.
    "QuantumAITrustedClientRequirement": host_requirement,
}
keychain_service = {
    **service_common,
    "CFBundleExecutable": "QuantumAIKeychainBroker",
    "CFBundleIdentifier": keychain_service_id,
    "CFBundleName": "Quantum-AI Keychain Broker",
    # The Keychain broker accepts only the signed helper. The helper separately
    # validates the signed backend -> host process chain before connecting.
    "QuantumAITrustedClientRequirement": keychain_client_requirement,
}
app_info_path.write_bytes(plistlib.dumps(app, fmt=plistlib.FMT_XML, sort_keys=True))
service_info_path.write_bytes(plistlib.dumps(service, fmt=plistlib.FMT_XML, sort_keys=True))
keychain_service_info_path.write_bytes(plistlib.dumps(keychain_service, fmt=plistlib.FMT_XML, sort_keys=True))
PY
echo "[5/7] Create least-privilege signing entitlements"
python3 - "$TEMP_DIR/quantum-ai-host-backend.entitlements.plist" "$APP_GROUP_ID" "$BUILD_MODE" <<'PY'
import plistlib
import sys
from pathlib import Path

path = Path(sys.argv[1])
group, mode = sys.argv[2], sys.argv[3]
entitlements = {}
if mode == "release":
    entitlements["com.apple.security.application-groups"] = [group]
path.write_bytes(plistlib.dumps(entitlements, fmt=plistlib.FMT_XML, sort_keys=True))
PY

echo "[6/7] Sign nested code before the enclosing app"
# Only the host and backend need direct access to the protected App Group
# filesystem. The Keychain helper and both XPC brokers use their narrow IPC
# boundaries and intentionally receive no App Group entitlement.
if [[ "$SIGNING_IDENTITY" == "-" ]]; then
  codesign --force --sign - "$CONTENTS/Frameworks/libQuantumAIContract.dylib"
  codesign --force --sign - --identifier "$KEYCHAIN_CLIENT_ID" \
    "$CONTENTS/Helpers/QuantumAIKeychainClient"
  codesign --force --sign - --identifier "$APP_BUNDLE_ID.backend" \
    --entitlements "$TEMP_DIR/quantum-ai-host-backend.entitlements.plist" \
    "$CONTENTS/Helpers/QuantumAIBackend"
  codesign --force --sign - --identifier "$SERVICE_BUNDLE_ID" \
    "$XPC_PATH/Contents/MacOS/QuantumAIBroker"
  codesign --force --sign - --identifier "$SERVICE_BUNDLE_ID" "$XPC_PATH"
  codesign --force --sign - --identifier "$KEYCHAIN_SERVICE_BUNDLE_ID" \
    "$KEYCHAIN_XPC_PATH/Contents/MacOS/QuantumAIKeychainBroker"
  codesign --force --sign - --identifier "$KEYCHAIN_SERVICE_BUNDLE_ID" "$KEYCHAIN_XPC_PATH"
  codesign --force --sign - --identifier "$APP_BUNDLE_ID" \
    --entitlements "$TEMP_DIR/quantum-ai-host-backend.entitlements.plist" \
    "$CONTENTS/MacOS/QuantumAIHost"
  codesign --force --sign - --identifier "$APP_BUNDLE_ID" \
    --entitlements "$TEMP_DIR/quantum-ai-host-backend.entitlements.plist" "$APP_PATH"
else
  codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" \
    "$CONTENTS/Frameworks/libQuantumAIContract.dylib"
  codesign --force --options runtime --timestamp --identifier "$KEYCHAIN_CLIENT_ID" \
    --sign "$SIGNING_IDENTITY" "$CONTENTS/Helpers/QuantumAIKeychainClient"
  codesign --force --options runtime --timestamp --identifier "$APP_BUNDLE_ID.backend" \
    --sign "$SIGNING_IDENTITY" --entitlements "$TEMP_DIR/quantum-ai-host-backend.entitlements.plist" \
    "$CONTENTS/Helpers/QuantumAIBackend"
  codesign --force --options runtime --timestamp --identifier "$SERVICE_BUNDLE_ID" \
    --sign "$SIGNING_IDENTITY" "$XPC_PATH/Contents/MacOS/QuantumAIBroker"
  codesign --force --options runtime --timestamp --identifier "$SERVICE_BUNDLE_ID" \
    --sign "$SIGNING_IDENTITY" "$XPC_PATH"
  codesign --force --options runtime --timestamp --identifier "$KEYCHAIN_SERVICE_BUNDLE_ID" \
    --sign "$SIGNING_IDENTITY" "$KEYCHAIN_XPC_PATH/Contents/MacOS/QuantumAIKeychainBroker"
  codesign --force --options runtime --timestamp --identifier "$KEYCHAIN_SERVICE_BUNDLE_ID" \
    --sign "$SIGNING_IDENTITY" "$KEYCHAIN_XPC_PATH"
  codesign --force --options runtime --timestamp --identifier "$APP_BUNDLE_ID" \
    --sign "$SIGNING_IDENTITY" --entitlements "$TEMP_DIR/quantum-ai-host-backend.entitlements.plist" \
    "$CONTENTS/MacOS/QuantumAIHost"
  codesign --force --options runtime --timestamp --identifier "$APP_BUNDLE_ID" \
    --sign "$SIGNING_IDENTITY" --entitlements "$TEMP_DIR/quantum-ai-host-backend.entitlements.plist" "$APP_PATH"
fi

echo "[7/7] Verify bundle structure and embedded backend"
plutil -lint "$CONTENTS/Info.plist" "$XPC_PATH/Contents/Info.plist" "$KEYCHAIN_XPC_PATH/Contents/Info.plist"
python3 - "$CONTENTS/Info.plist" "$XPC_PATH/Contents/Info.plist" "$KEYCHAIN_XPC_PATH/Contents/Info.plist" <<'PY'
import plistlib
import sys

app, approval, keychain = [
    plistlib.load(open(path, "rb")) for path in sys.argv[1:]
]
app_id = app["CFBundleIdentifier"]
expected_approval = app_id + ".broker"
expected_keychain = app_id + ".keychain-broker"
assert app["QuantumAIServiceName"] == expected_approval
assert app["QuantumAIKeychainServiceName"] == expected_keychain
assert approval["CFBundleIdentifier"] == expected_approval
assert keychain["CFBundleIdentifier"] == expected_keychain
assert approval["QuantumAITrustedClientRequirement"] == f'identifier "{app_id}"'
assert keychain["QuantumAITrustedClientRequirement"] == f'identifier "{app_id}.keychain-client"'
print("PASS: embedded XPC service bundle IDs are stable children of the host app ID.")
PY
codesign --verify --deep --strict --verbose=2 "$APP_PATH"
"$CONTENTS/Helpers/QuantumAIBackend" --help >/dev/null

if [[ "$BUILD_MODE" == "release" ]]; then
  echo "PACKAGE_STATUS=SIGNED_APP_GROUP_BUNDLE"
  echo "APP_GROUP=$APP_GROUP_ID"
  echo "NOTE=This build does not migrate existing data or claim founder-Mac SIP acceptance."
else
  echo "PACKAGE_STATUS=VALIDATION_ONLY_ADHOC_BUNDLE"
  echo "NOTE=This bundle is not production-trusted and contains no App Group entitlement."
fi
echo "APP_PATH=$APP_PATH"
