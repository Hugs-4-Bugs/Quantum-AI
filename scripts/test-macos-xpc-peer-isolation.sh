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
readonly SHARED_DIR="$REPO_ROOT/macos/Shared"
readonly WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/quantum-ai-xpc-proof.XXXXXX")"
readonly SERVICE_NAME="com.paragonel.quantumai.xpc-proof.$RANDOM.$RANDOM"
readonly LABEL="$SERVICE_NAME"
readonly SERVICE_PATH="$WORK_DIR/quantum-ai-xpc-service"
readonly SERVICE_V1_BACKUP="$WORK_DIR/quantum-ai-xpc-service-v1"
readonly SERVICE_V2_PATH="$WORK_DIR/quantum-ai-xpc-service-v2"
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

echo "[1/10] Compile native XPC broker and clients"
swiftc -emit-library -emit-module -module-name QuantumAIContract \
  -Xlinker -install_name -Xlinker @rpath/libQuantumAIContract.dylib \
  -o "$WORK_DIR/libQuantumAIContract.dylib" "$SHARED_DIR/BrokerContract.swift"
swiftc -parse-as-library -warnings-as-errors -I "$WORK_DIR" -L "$WORK_DIR" -lQuantumAIContract \
  -Xlinker -rpath -Xlinker "$WORK_DIR" -o "$SERVICE_PATH" \
  "$SOURCE_DIR/BrokerService.swift"
swiftc -parse-as-library -D BROKER_UPGRADE_TEST -warnings-as-errors -I "$WORK_DIR" -L "$WORK_DIR" -lQuantumAIContract \
  -Xlinker -rpath -Xlinker "$WORK_DIR" -o "$SERVICE_V2_PATH" \
  "$SOURCE_DIR/BrokerService.swift"
swiftc -parse-as-library -warnings-as-errors -I "$WORK_DIR" -L "$WORK_DIR" -lQuantumAIContract \
  -Xlinker -rpath -Xlinker "$WORK_DIR" -o "$CLIENT_PATH" \
  "$SOURCE_DIR/BrokerClient.swift"
swiftc -parse-as-library -D ROGUE_CLIENT -warnings-as-errors -I "$WORK_DIR" -L "$WORK_DIR" \
  -lQuantumAIContract -Xlinker -rpath -Xlinker "$WORK_DIR" -o "$ROGUE_PATH" \
  "$SOURCE_DIR/BrokerClient.swift"

echo "[2/10] Ad-hoc sign four independent executables"
sign_binary "$SERVICE_PATH" "com.paragonel.quantumai.xpc-service"
sign_binary "$SERVICE_V2_PATH" "com.paragonel.quantumai.xpc-service"
sign_binary "$CLIENT_PATH" "com.paragonel.quantumai.native-client"
cp "$SERVICE_PATH" "$SERVICE_V1_BACKUP"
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
SERVICE_REQUIREMENT='identifier "com.paragonel.quantumai.xpc-service"'

echo "[3/10] Register the broker as a temporary per-user launchd Mach service"
python3 - "$PLIST_PATH" "$LABEL" "$SERVICE_PATH" "$SERVICE_NAME" "$CLIENT_REQUIREMENT" "$WORK_DIR" <<'PY'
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

echo "[4/10] Confirm exact trusted client hash and stable broker service identifier"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" allow; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "[5/10] Confirm the XPC broker issues an Ed25519 proof bound to a dashboard request"
PROOF_OUTPUT="$("$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" proof)" || {
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
}
printf '%s\n' "$PROOF_OUTPUT"
PROOF_JSON="$(printf '%s\n' "$PROOF_OUTPUT" | sed -n 's/^PROOF_JSON://p' | tail -n 1)"
if [[ -z "$PROOF_JSON" ]]; then
  echo "XPC client did not emit the proof interoperability fixture." >&2
  exit 1
fi

echo "[6/10] Verify the exact XPC proof with the production Python verifier"
PYTHONPATH="$REPO_ROOT/src" "${QUANTUM_TEST_PYTHON:-python3}" - "$PROOF_JSON" <<'PY'
import json
import sys
from quantum_ai.dashboard_auth import DashboardRequestVerifier, decode_public_key

fixture = json.loads(sys.argv[1])
verifier = DashboardRequestVerifier(decode_public_key(fixture["public_key"]))
verifier.verify(
    method="POST",
    target="/api/refresh?source=bridge-proof-test",
    body=b'{"scope":"mail"}',
    authorization=fixture["authorization"],
)
print("PASS: Python production verifier accepted the exact native XPC proof")
PY

echo "[7/10] Kill and relaunch the XPC broker; prove the old session key is invalidated"
launchctl kill SIGKILL "$DOMAIN/$LABEL"
# A MachServices-only job is demand-launched, not KeepAlive. Explicitly
# kickstart it after the crash so the test proves restart rather than relying
# on a new Mach lookup to happen to wake the service.
launchctl kickstart -k "$DOMAIN/$LABEL"
launchctl print "$DOMAIN/$LABEL" >/dev/null
OLD_SESSION_ID="$("${QUANTUM_TEST_PYTHON:-python3}" -c 'import json,sys; print(json.loads(sys.argv[1])["session_id"])' "$PROOF_JSON")"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" stale-session "$OLD_SESSION_ID"; then
  echo "Restarted broker unexpectedly accepted the old dashboard session ID." >&2
  exit 1
fi
RESTART_PROOF_OUTPUT="$("$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" proof)" || {
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
}
printf '%s\n' "$RESTART_PROOF_OUTPUT"
RESTART_PROOF_JSON="$(printf '%s\n' "$RESTART_PROOF_OUTPUT" | sed -n 's/^PROOF_JSON://p' | tail -n 1)"
if [[ -z "$RESTART_PROOF_JSON" ]]; then
  echo "XPC broker did not relaunch and emit a fresh request proof." >&2
  exit 1
fi
PYTHONPATH="$REPO_ROOT/src" "${QUANTUM_TEST_PYTHON:-python3}" - "$PROOF_JSON" "$RESTART_PROOF_JSON" <<'PY'
import base64
import hashlib
import json
import sys
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from quantum_ai.dashboard_auth import DashboardRequestVerifier, decode_public_key

before, after = [json.loads(value) for value in sys.argv[1:]]
new_verifier = DashboardRequestVerifier(decode_public_key(after["public_key"]))

def verify_current(verifier, fixture):
    verifier.verify(
        method="POST",
        target="/api/refresh?source=bridge-proof-test",
        body=b'{"scope":"mail"}',
        authorization=fixture["authorization"],
    )

def verify_signature(public_key, fixture):
    token = fixture["authorization"]
    envelope = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    body = b'{"scope":"mail"}'
    digest = hashlib.sha256(body).hexdigest()
    canonical = "\n".join([
        "quantum-ai-dashboard-request-v1",
        "POST",
        "/api/refresh?source=bridge-proof-test",
        digest,
        str(envelope["ts"]),
        envelope["nonce"],
    ])
    signature = base64.urlsafe_b64decode(envelope["sig"] + "=" * (-len(envelope["sig"]) % 4))
    Ed25519PublicKey.from_public_bytes(decode_public_key(public_key)).verify(
        signature, canonical.encode("utf-8")
    )

verify_signature(before["public_key"], before)
verify_current(new_verifier, after)
try:
    verify_signature(after["public_key"], before)
except InvalidSignature:
    pass
else:
    raise SystemExit("A pre-crash proof signature remained valid under the restarted broker's public key.")
print("PASS: launchd restarted the broker and it issued a fresh Ed25519 session key.")
print("PASS: the previous session proof signature was rejected by the restarted broker's public key.")
PY

echo "[8/12] Upgrade the signed broker binary and reject the old session"
UPGRADE_OLD_SESSION_ID="$("${QUANTUM_TEST_PYTHON:-python3}" -c 'import json,sys; print(json.loads(sys.argv[1])["session_id"])' "$RESTART_PROOF_JSON")"
launchctl kill SIGKILL "$DOMAIN/$LABEL"
cp "$SERVICE_V2_PATH" "$SERVICE_PATH"
codesign --verify --strict --verbose=2 "$SERVICE_PATH"
launchctl kickstart -k "$DOMAIN/$LABEL"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" stale-session "$UPGRADE_OLD_SESSION_ID"; then
  echo "Upgraded broker unexpectedly accepted the pre-upgrade session ID." >&2
  exit 1
fi
UPGRADE_HEALTH_OUTPUT="$("$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" allow)"
printf '%s\n' "$UPGRADE_HEALTH_OUTPUT"
if [[ "$UPGRADE_HEALTH_OUTPUT" != *"quantum-ai-xpc-peer-authorized-v2"* ]]; then
  echo "Broker upgrade did not start the expected v2 signed executable." >&2
  exit 1
fi
UPGRADE_PROOF_OUTPUT="$("$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" proof)"
printf '%s\n' "$UPGRADE_PROOF_OUTPUT"
UPGRADE_PROOF_JSON="$(printf '%s\n' "$UPGRADE_PROOF_OUTPUT" | sed -n 's/^PROOF_JSON://p' | tail -n 1)"
if [[ -z "$UPGRADE_PROOF_JSON" ]]; then
  echo "Upgraded broker did not issue a new session proof." >&2
  exit 1
fi

echo "[9/12] Roll back to the previous signed broker binary and reject the upgraded session"
ROLLBACK_OLD_SESSION_ID="$("${QUANTUM_TEST_PYTHON:-python3}" -c 'import json,sys; print(json.loads(sys.argv[1])["session_id"])' "$UPGRADE_PROOF_JSON")"
launchctl kill SIGKILL "$DOMAIN/$LABEL"
cp "$SERVICE_V1_BACKUP" "$SERVICE_PATH"
codesign --verify --strict --verbose=2 "$SERVICE_PATH"
launchctl kickstart -k "$DOMAIN/$LABEL"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" stale-session "$ROLLBACK_OLD_SESSION_ID"; then
  echo "Rolled-back broker unexpectedly accepted the pre-rollback session ID." >&2
  exit 1
fi
ROLLBACK_HEALTH_OUTPUT="$("$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" allow)"
printf '%s\n' "$ROLLBACK_HEALTH_OUTPUT"
if [[ "$ROLLBACK_HEALTH_OUTPUT" != *"quantum-ai-xpc-peer-authorized)"* ]]; then
  echo "Broker rollback did not restore the expected v1 signed executable." >&2
  exit 1
fi
ROLLBACK_PROOF_OUTPUT="$("$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" proof)"
printf '%s\n' "$ROLLBACK_PROOF_OUTPUT"
ROLLBACK_PROOF_JSON="$(printf '%s\n' "$ROLLBACK_PROOF_OUTPUT" | sed -n 's/^PROOF_JSON://p' | tail -n 1)"
if [[ -z "$ROLLBACK_PROOF_JSON" ]]; then
  echo "Rolled-back broker did not issue a new session proof." >&2
  exit 1
fi
PYTHONPATH="$REPO_ROOT/src" "${QUANTUM_TEST_PYTHON:-python3}" - "$UPGRADE_PROOF_JSON" "$ROLLBACK_PROOF_JSON" <<'PY'
import base64
import hashlib
import json
import sys
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from quantum_ai.dashboard_auth import DashboardRequestVerifier, decode_public_key

upgrade, rollback = [json.loads(value) for value in sys.argv[1:]]
upgrade_verifier = DashboardRequestVerifier(decode_public_key(upgrade["public_key"]))
rollback_verifier = DashboardRequestVerifier(decode_public_key(rollback["public_key"]))

def verify_current(verifier, fixture):
    verifier.verify(
        method="POST",
        target="/api/refresh?source=bridge-proof-test",
        body=b'{"scope":"mail"}',
        authorization=fixture["authorization"],
    )

def verify_signature(public_key, fixture):
    token = fixture["authorization"]
    envelope = json.loads(base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)))
    body = b'{"scope":"mail"}'
    digest = hashlib.sha256(body).hexdigest()
    canonical = "\n".join([
        "quantum-ai-dashboard-request-v1",
        "POST",
        "/api/refresh?source=bridge-proof-test",
        digest,
        str(envelope["ts"]),
        envelope["nonce"],
    ])
    signature = base64.urlsafe_b64decode(envelope["sig"] + "=" * (-len(envelope["sig"]) % 4))
    Ed25519PublicKey.from_public_bytes(decode_public_key(public_key)).verify(
        signature, canonical.encode("utf-8")
    )

verify_signature(upgrade["public_key"], upgrade)
verify_signature(rollback["public_key"], rollback)
verify_current(rollback_verifier, rollback)
try:
    verify_signature(rollback["public_key"], upgrade)
except InvalidSignature:
    pass
else:
    raise SystemExit("A proof from the upgraded broker remained valid after rollback.")
print("PASS: signed broker upgrade and rollback both rotated session keys.")
print("PASS: stale sessions and pre-upgrade proofs were rejected across update and rollback.")
PY

echo "[10/12] Verify a real CryptoKit-signed approval receipt with the production Python verifier"
APPROVAL_OUTPUT="$("$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" approval)" || {
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
}
printf '%s\n' "$APPROVAL_OUTPUT"
APPROVAL_JSON="$(printf '%s\n' "$APPROVAL_OUTPUT" | sed -n 's/^APPROVAL_JSON://p' | tail -n 1)"
if [[ -z "$APPROVAL_JSON" ]]; then
  echo "XPC client did not emit the founder approval interoperability fixture." >&2
  exit 1
fi
PYTHONPATH="$REPO_ROOT/src" "${QUANTUM_TEST_PYTHON:-python3}" - "$APPROVAL_JSON" <<'PY'
import json
import os
import sys
import tempfile
from quantum_ai.audit_ledger import AppendOnlyAuditLedger
from quantum_ai.dashboard_auth import decode_public_key
from quantum_ai.founder_approval import FounderApprovalVerifier, evidence_from_receipt
from quantum_ai.policy import GateDecision, may_make_commitment

fixture = json.loads(sys.argv[1])
receipt = json.loads(fixture["receipt"])
summary = "Offer up to USD 500 discount."
evidence = evidence_from_receipt(receipt)
with tempfile.TemporaryDirectory() as directory:
    ledger = AppendOnlyAuditLedger(os.path.join(directory, "approval-audit.jsonl"))
    verifier = FounderApprovalVerifier(
        decode_public_key(fixture["public_key"]),
        audit_ledger=ledger,
        delegation_id="macos-xpc-interop",
    )
    result = may_make_commitment(
        "pricing",
        meeting_id="ci-meeting-probe",
        founder_approval=evidence,
        approval_verifier=verifier,
        action_summary=summary,
    )
    if result.decision is not GateDecision.ALLOW:
        raise SystemExit("Python rejected the Swift-signed approval receipt: " + result.reason)
    replay = may_make_commitment(
        "pricing",
        meeting_id="ci-meeting-probe",
        founder_approval=evidence,
        approval_verifier=verifier,
        action_summary=summary,
    )
    if replay.decision is not GateDecision.BLOCK:
        raise SystemExit("Python accepted a replayed native founder approval receipt.")
    count, _, rows = ledger.read_recent(limit=10)
    if count != 1 or rows[0]["event_type"] != "founder_approval.consumed":
        raise SystemExit("Approval receipt consumption was not durably audited.")
    print("PASS: Python verified the real CryptoKit Ed25519 signature and exact meeting/action binding.")
    print("PASS: the native founder approval receipt was accepted exactly once and replay was denied.")
PY

echo "[11/12] Confirm a different same-user executable is rejected"
if ! "$ROGUE_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" deny; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "[12/12] Confirm broker remains healthy after rejecting the rogue client"
if ! "$CLIENT_PATH" "$SERVICE_NAME" "$SERVICE_REQUIREMENT" allow; then
  cat "$WORK_DIR/service.stdout.log" "$WORK_DIR/service.stderr.log" 2>/dev/null || true
  exit 1
fi

echo "PASS: XPC accepted the pinned client CDHash, issued a request-bound request proof, produced a Swift-signed founder approval verified and consumed once by Python, rejected a different same-user executable, and remained healthy for a subsequent trusted call."
echo "LIMITATION: CI ad-hoc code signatures are a primitive proof; signed app packaging, App Group SIP, Keychain, Docker and founder-Mac acceptance remain separate gates."
