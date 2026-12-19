#!/usr/bin/env bash
set -euo pipefail

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "This acceptance test requires macOS and NSXPCListener." >&2
  exit 78
fi

for command in swiftc codesign security openssl python3 launchctl; do
  command -v "$command" >/dev/null 2>&1 || { echo "Required command not found: $command" >&2; exit 69; }
done

readonly SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
readonly SOURCE_DIR="$REPO_ROOT/macos/CallerIsolationPrototype"
readonly WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/quantum-ai-xpc-proof.XXXXXX")"
readonly KEYCHAIN="$WORK_DIR/quantum-ai-test.keychain-db"
readonly KEYCHAIN_PASSWORD="$(openssl rand -hex 24)"
readonly P12_PASSWORD="$(openssl rand -hex 24)"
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
  security remove-trusted-cert "$WORK_DIR/quantum-ai-ci-root.crt" >/dev/null 2>&1 || true
  security delete-keychain "$KEYCHAIN" >/dev/null 2>&1 || true
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT

make_identity() {
  local name="$1"
  local safe_name
  safe_name="$(printf '%s' "$name" | tr ' /' '__')"
  local stem="$WORK_DIR/$safe_name"
  openssl req -new -newkey rsa:2048 -nodes \
    -keyout "$stem.key" -out "$stem.csr" \
    -subj "/CN=$name/O=Paragonel Technologies/OU=Quantum-AI CI" >/dev/null 2>&1
  cat > "$stem.ext" <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
  openssl x509 -req -in "$stem.csr" -CA "$WORK_DIR/quantum-ai-ci-root.crt" \
    -CAkey "$WORK_DIR/quantum-ai-ci-root.key" -CAcreateserial \
    -out "$stem.crt" -days 2 -sha256 -extfile "$stem.ext" >/dev/null 2>&1
  openssl pkcs12 -export -out "$stem.p12" -inkey "$stem.key" \
    -in "$stem.crt" -certfile "$WORK_DIR/quantum-ai-ci-root.crt" \
    -passout "pass:$P12_PASSWORD" -name "$name" >/dev/null 2>&1
  openssl x509 -in "$stem.crt" -noout -fingerprint -sha1 |
    sed 's/.*=//; s/://g' | tr '[:lower:]' '[:upper:]'
}

sign_binary() {
  local binary="$1"
  local identity="$2"
  local identifier="$3"
  codesign --force --timestamp=none --keychain "$KEYCHAIN" \
    --sign "$identity" --identifier "$identifier" "$binary"
  codesign --verify --strict --verbose=2 "$binary"
}

echo "[1/7] Compile native XPC broker and clients"
swiftc -warnings-as-errors -o "$SERVICE_PATH" \
  "$SOURCE_DIR/BrokerContract.swift" "$SOURCE_DIR/BrokerService.swift"
swiftc -warnings-as-errors -o "$CLIENT_PATH" \
  "$SOURCE_DIR/BrokerContract.swift" "$SOURCE_DIR/BrokerClient.swift"
cp "$CLIENT_PATH" "$ROGUE_PATH"

echo "[2/7] Create an isolated temporary signing keychain"
security create-keychain -p "$KEYCHAIN_PASSWORD" "$KEYCHAIN"
security set-keychain-settings -lut 3600 "$KEYCHAIN"
security unlock-keychain -p "$KEYCHAIN_PASSWORD" "$KEYCHAIN"

echo "[3/7] Create a temporary code-signing root and three independent leaf identities"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 \
  -keyout "$WORK_DIR/quantum-ai-ci-root.key" -out "$WORK_DIR/quantum-ai-ci-root.crt" \
  -subj "/CN=Quantum-AI Ephemeral CI Code Signing Root/O=Paragonel Technologies/OU=CI" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -addext "subjectKeyIdentifier=hash" >/dev/null 2>&1
security add-trusted-cert -r trustRoot -p codeSign -k "$KEYCHAIN" \
  "$WORK_DIR/quantum-ai-ci-root.crt" >/dev/null
SERVICE_CERT_HASH="$(make_identity "Quantum-AI XPC Service CI")"
CLIENT_CERT_HASH="$(make_identity "Quantum-AI Trusted Client CI")"
ROGUE_CERT_HASH="$(make_identity "Quantum-AI Untrusted Client CI")"
for name in "Quantum-AI XPC Service CI" "Quantum-AI Trusted Client CI" "Quantum-AI Untrusted Client CI"; do
  safe_name="$(printf '%s' "$name" | tr ' /' '__')"
  security import "$WORK_DIR/$safe_name.p12" -k "$KEYCHAIN" \
    -P "$P12_PASSWORD" -T /usr/bin/codesign >/dev/null
done
security find-identity -p codesigning "$KEYCHAIN"
if ! security find-identity -v -p codesigning "$KEYCHAIN" | grep -q "3 valid identities found"; then
  echo "Expected exactly three valid temporary code-signing identities." >&2
  exit 1
fi

echo "[4/7] Sign broker, trusted client and rogue client"
sign_binary "$SERVICE_PATH" "$SERVICE_CERT_HASH" "com.paragonel.quantumai.xpc-service"
sign_binary "$CLIENT_PATH" "$CLIENT_CERT_HASH" "com.paragonel.quantumai.native-client"
sign_binary "$ROGUE_PATH" "$ROGUE_CERT_HASH" "com.paragonel.quantumai.native-client"

CLIENT_REQUIREMENT="identifier \"com.paragonel.quantumai.native-client\" and certificate leaf = H\"$CLIENT_CERT_HASH\""
SERVICE_REQUIREMENT="identifier \"com.paragonel.quantumai.xpc-service\" and certificate leaf = H\"$SERVICE_CERT_HASH\""

echo "[5/7] Register the broker as a temporary per-user launchd Mach service"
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

echo "[6/7] Confirm mutual authentication for the trusted signer"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" allow; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "[7/7] Confirm a different same-user signer is rejected"
if ! "$ROGUE_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" deny; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "PASS: macOS XPC accepted the pinned client certificate and rejected a different same-user signer."
echo "LIMITATION: this proves the XPC peer-authentication primitive only; it does not protect HTTP routes until all bypass paths are removed."
