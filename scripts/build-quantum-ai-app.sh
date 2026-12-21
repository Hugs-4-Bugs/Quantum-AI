#!/usr/bin/env bash
set -euo pipefail

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
readonly MACOS_DIR="$REPO_ROOT/macos"
readonly PACKAGE_DIR="$MACOS_DIR"
readonly SERVICE_BUNDLE_ID="com.paragonel.quantumai.broker"
readonly APP_BUNDLE_ID="com.paragonel.quantumai"
readonly SERVICE_NAME="$SERVICE_BUNDLE_ID"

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
  readonly PROVISIONING_PROFILE="${QUANTUM_AI_PROVISIONING_PROFILE:-}"
  [[ "$(sw_vers -productVersion | cut -d. -f1)" -ge 15 ]] || {
    echo "The protected App Group release path requires macOS 15 or newer." >&2
    exit 78
  }
  [[ "$TEAM_ID" =~ ^[A-Z0-9]{10}$ ]] || {
    echo "QUANTUM_AI_TEAM_ID must be the 10-character Apple Team ID." >&2
    exit 64
  }
  [[ "$APP_GROUP_ID" == "$TEAM_ID".* ]] || {
    echo "QUANTUM_AI_APP_GROUP_ID must be an App Group owned by QUANTUM_AI_TEAM_ID." >&2
    exit 64
  }
  [[ "$SIGNING_IDENTITY" == "Developer ID Application:"* ]] || {
    echo "A Developer ID Application signing identity is required for a release bundle." >&2
    exit 64
  }
  security find-identity -v -p codesigning | grep -Fq "$SIGNING_IDENTITY" || {
    echo "The requested Developer ID Application identity is not present in the local Keychain." >&2
    exit 78
  }
  [[ -f "$PROVISIONING_PROFILE" ]] || {
    echo "A matching macOS provisioning profile is required to authorize the App Group entitlement. Refusing release signing." >&2
    exit 78
  }
  security cms -D -i "$PROVISIONING_PROFILE" > "$TEMP_DIR/provisioning-profile.plist"
  "$PYTHON" - "$TEMP_DIR/provisioning-profile.plist" "$TEAM_ID" "$APP_GROUP_ID" <<'PY'
import plistlib, sys
from pathlib import Path
profile = plistlib.loads(Path(sys.argv[1]).read_bytes())
team, group = sys.argv[2:]
if team not in profile.get("TeamIdentifier", []):
    raise SystemExit("Provisioning profile TeamIdentifier does not match the selected Team ID.")
entitlements = profile.get("Entitlements", {})
groups = entitlements.get("com.apple.security.application-groups", [])
if group not in groups:
    raise SystemExit("Provisioning profile does not authorize the requested App Group.")
if entitlements.get("com.apple.developer.team-identifier") != team:
    raise SystemExit("Provisioning profile application team entitlement does not match.")
print("Provisioning profile authorizes the exact App Group and Team ID.")
PY
else
  TEAM_ID=""
  APP_GROUP_ID=""
  SIGNING_IDENTITY="-"
fi

echo "[1/7] Build the Python backend as a bundled executable"
"$PYTHON" -m PyInstaller \
  --noconfirm --clean --onefile --name QuantumAIBackend \
  --paths "$REPO_ROOT/src" \
  --collect-all keyring --collect-all jwt --collect-all cryptography \
  --hidden-import keyring.backends.macOS \
  --distpath "$TEMP_DIR/python-dist" \
  --workpath "$TEMP_DIR/python-work" \
  --specpath "$TEMP_DIR/python-spec" \
  "$REPO_ROOT/scripts/quantum_ai_backend_entrypoint.py"

echo "[2/7] Build the native Quantum-AI host and embedded XPC broker"
swift build --package-path "$PACKAGE_DIR" --build-path "$TEMP_DIR/swift-build" \
  --configuration release --product QuantumAIHost
swift build --package-path "$PACKAGE_DIR" --build-path "$TEMP_DIR/swift-build" \
  --configuration release --product QuantumAIBroker

readonly SWIFT_BIN="$TEMP_DIR/swift-build/release"
[[ -x "$SWIFT_BIN/QuantumAIHost" && -x "$SWIFT_BIN/QuantumAIBroker" ]] || {
  echo "Swift package did not produce both native executables." >&2
  exit 1
}
[[ -f "$SWIFT_BIN/libQuantumAIContract.dylib" ]] || {
  echo "Swift package did not produce the shared XPC contract library." >&2
  exit 1
}

echo "[3/7] Assemble one Quantum-AI application bundle"
readonly CONTENTS="$APP_PATH/Contents"
readonly XPC_PATH="$CONTENTS/XPCServices/$SERVICE_BUNDLE_ID.xpc"
mkdir -p "$CONTENTS/MacOS" "$CONTENTS/Helpers" "$CONTENTS/Frameworks" \
  "$CONTENTS/Resources" "$XPC_PATH/Contents/MacOS"
cp "$SWIFT_BIN/QuantumAIHost" "$CONTENTS/MacOS/QuantumAIHost"
cp "$SWIFT_BIN/QuantumAIBroker" "$XPC_PATH/Contents/MacOS/QuantumAIBroker"
cp "$SWIFT_BIN/libQuantumAIContract.dylib" "$CONTENTS/Frameworks/libQuantumAIContract.dylib"
cp "$TEMP_DIR/python-dist/QuantumAIBackend" "$CONTENTS/Helpers/QuantumAIBackend"
chmod 755 "$CONTENTS/MacOS/QuantumAIHost" "$XPC_PATH/Contents/MacOS/QuantumAIBroker" \
  "$CONTENTS/Helpers/QuantumAIBackend"

echo "[4/7] Write sealed application and XPC service metadata"
export QUANTUM_AI_BUNDLE_MODE="$BUILD_MODE"
export QUANTUM_AI_BUNDLE_TEAM_ID="$TEAM_ID"
export QUANTUM_AI_BUNDLE_GROUP_ID="$APP_GROUP_ID"
python3 - "$CONTENTS/Info.plist" "$XPC_PATH/Contents/Info.plist" <<'PY'
import os
import plistlib
import sys
from pathlib import Path

app_info_path, service_info_path = map(Path, sys.argv[1:])
mode = os.environ["QUANTUM_AI_BUNDLE_MODE"]
team = os.environ["QUANTUM_AI_BUNDLE_TEAM_ID"]
group = os.environ["QUANTUM_AI_BUNDLE_GROUP_ID"]
app_id = "com.paragonel.quantumai"
service_id = app_id + ".broker"
if mode == "release":
    host_requirement = (
        f'identifier "{app_id}" and anchor apple generic and '
        f'certificate leaf[subject.OU] = "{team}"'
    )
    service_requirement = (
        f'identifier "{service_id}" and anchor apple generic and '
        f'certificate leaf[subject.OU] = "{team}"'
    )
else:
    host_requirement = "UNCONFIGURED"
    service_requirement = "UNCONFIGURED"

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
    "QuantumAIAppGroupIdentifier": group,
    "QuantumAIBundleMode": mode,
}
service = {
    "CFBundleDevelopmentRegion": "en",
    "CFBundleExecutable": "QuantumAIBroker",
    "CFBundleIdentifier": service_id,
    "CFBundleInfoDictionaryVersion": "6.0",
    "CFBundleName": "Quantum-AI Broker",
    "CFBundlePackageType": "XPC!",
    "CFBundleShortVersionString": "1.0.0",
    "CFBundleVersion": "1",
    "QuantumAITrustedClientRequirement": host_requirement,
    "XPCService": {"ServiceType": "Application"},
}
app_info_path.write_bytes(plistlib.dumps(app, fmt=plistlib.FMT_XML, sort_keys=True))
service_info_path.write_bytes(plistlib.dumps(service, fmt=plistlib.FMT_XML, sort_keys=True))
PY

if [[ "$BUILD_MODE" == "release" ]]; then
  cp "$PROVISIONING_PROFILE" "$CONTENTS/embedded.provisionprofile"
fi

echo "[5/7] Create least-privilege signing entitlements"
python3 - "$TEMP_DIR/quantum-ai.entitlements.plist" "$APP_GROUP_ID" "$BUILD_MODE" <<'PY'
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
if [[ "$SIGNING_IDENTITY" == "-" ]]; then
  codesign --force --sign - "$CONTENTS/Frameworks/libQuantumAIContract.dylib"
  codesign --force --sign - "$CONTENTS/Helpers/QuantumAIBackend"
  codesign --force --sign - --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" \
    "$XPC_PATH/Contents/MacOS/QuantumAIBroker"
  codesign --force --sign - --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" "$XPC_PATH"
  codesign --force --sign - --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" \
    "$CONTENTS/MacOS/QuantumAIHost"
  codesign --force --sign - --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" "$APP_PATH"
else
  codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" \
    "$CONTENTS/Frameworks/libQuantumAIContract.dylib"
  codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" \
    --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" "$CONTENTS/Helpers/QuantumAIBackend"
  codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" \
    --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" "$XPC_PATH/Contents/MacOS/QuantumAIBroker"
  codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" \
    --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" "$XPC_PATH"
  codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" \
    --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" "$CONTENTS/MacOS/QuantumAIHost"
  codesign --force --options runtime --timestamp --sign "$SIGNING_IDENTITY" \
    --entitlements "$TEMP_DIR/quantum-ai.entitlements.plist" "$APP_PATH"
fi

echo "[7/7] Verify bundle structure and embedded backend"
plutil -lint "$CONTENTS/Info.plist" "$XPC_PATH/Contents/Info.plist"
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
