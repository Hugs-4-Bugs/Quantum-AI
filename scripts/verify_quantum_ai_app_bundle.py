#!/usr/bin/env python3
"""Write and verify the Quantum-AI app and embedded XPC Info.plist contracts."""

from __future__ import annotations

import plistlib
import re
import sys
from pathlib import Path
from typing import Any


APP_BUNDLE_ID = "com.paragonel.quantumai"
KEYCHAIN_CLIENT_ID = f"{APP_BUNDLE_ID}.keychain-client"


def expected_contract(mode: str, team_id: str, app_group_id: str) -> dict[str, str]:
    if mode not in {"validation", "release"}:
        raise ValueError(f"Unsupported bundle mode: {mode}")

    if mode == "release":
        if not re.fullmatch(r"[A-Z0-9]{10}", team_id):
            raise ValueError("Release metadata needs a 10-character Apple Team ID.")
        if not app_group_id.startswith(team_id + ".") or app_group_id == "group.":
            raise ValueError("Release App Group ID must use the selected Team ID namespace.")
        service_prefix = app_group_id
        host_anchor = f' and anchor apple generic and certificate leaf[subject.OU] = "{team_id}"'
    else:
        if team_id or app_group_id:
            raise ValueError("Validation bundles must not claim a Team ID or App Group.")
        service_prefix = APP_BUNDLE_ID
        host_anchor = ""

    service_id = f"{service_prefix}.broker"
    keychain_service_id = f"{service_prefix}.keychain-broker"
    host_requirement = f'identifier "{APP_BUNDLE_ID}"{host_anchor}'
    backend_requirement = f'identifier "{APP_BUNDLE_ID}.backend"{host_anchor}'
    keychain_client_requirement = f'identifier "{KEYCHAIN_CLIENT_ID}"{host_anchor}'
    service_requirement = f'identifier "{service_id}"{host_anchor}'
    keychain_service_requirement = f'identifier "{keychain_service_id}"{host_anchor}'

    return {
        "app_id": APP_BUNDLE_ID,
        "service_id": service_id,
        "keychain_service_id": keychain_service_id,
        "host_requirement": host_requirement,
        "backend_requirement": backend_requirement,
        "keychain_client_requirement": keychain_client_requirement,
        "service_requirement": service_requirement,
        "keychain_service_requirement": keychain_service_requirement,
        "app_group_id": app_group_id,
        "mode": mode,
    }


def _require(mapping: dict[str, Any], key: str, expected: Any, label: str) -> None:
    actual = mapping.get(key)
    if actual != expected:
        raise ValueError(f"{label}.{key}: expected {expected!r}, found {actual!r}")


def verify_bundle_metadata(
    app: dict[str, Any],
    approval: dict[str, Any],
    keychain: dict[str, Any],
    mode: str,
    team_id: str,
    app_group_id: str,
) -> None:
    expected = expected_contract(mode, team_id, app_group_id)

    _require(app, "CFBundleIdentifier", expected["app_id"], "app")
    _require(app, "QuantumAIBundleMode", expected["mode"], "app")
    _require(app, "QuantumAIAppGroupIdentifier", expected["app_group_id"], "app")
    _require(app, "QuantumAIServiceName", expected["service_id"], "app")
    _require(app, "QuantumAIKeychainServiceName", expected["keychain_service_id"], "app")
    _require(app, "QuantumAITrustedHostRequirement", expected["host_requirement"], "app")
    _require(app, "QuantumAITrustedBackendRequirement", expected["backend_requirement"], "app")
    _require(app, "QuantumAITrustedKeychainClientRequirement", expected["keychain_client_requirement"], "app")
    _require(app, "QuantumAITrustedBrokerRequirement", expected["service_requirement"], "app")
    _require(app, "QuantumAITrustedKeychainBrokerRequirement", expected["keychain_service_requirement"], "app")

    _require(approval, "CFBundleIdentifier", expected["service_id"], "approval XPC")
    _require(approval, "CFBundleExecutable", "QuantumAIBroker", "approval XPC")
    _require(approval, "CFBundlePackageType", "XPC!", "approval XPC")
    _require(approval, "QuantumAITrustedClientRequirement", expected["host_requirement"], "approval XPC")
    if not isinstance(approval.get("XPCService"), dict):
        raise ValueError("approval XPC is missing its XPCService dictionary")

    _require(keychain, "CFBundleIdentifier", expected["keychain_service_id"], "Keychain XPC")
    _require(keychain, "CFBundleExecutable", "QuantumAIKeychainBroker", "Keychain XPC")
    _require(keychain, "CFBundlePackageType", "XPC!", "Keychain XPC")
    _require(keychain, "QuantumAITrustedClientRequirement", expected["keychain_client_requirement"], "Keychain XPC")
    if not isinstance(keychain.get("XPCService"), dict):
        raise ValueError("Keychain XPC is missing its XPCService dictionary")

    if "keychain-client" in approval["QuantumAITrustedClientRequirement"]:
        raise ValueError("Approval broker must not trust the Keychain helper.")
    if APP_BUNDLE_ID in keychain["QuantumAITrustedClientRequirement"].replace(KEYCHAIN_CLIENT_ID, ""):
        raise ValueError("Keychain broker must trust only the signed Keychain helper.")


def write_bundle_metadata(
    app_info_path: Path,
    approval_info_path: Path,
    keychain_info_path: Path,
    mode: str,
    team_id: str,
    app_group_id: str,
) -> None:
    expected = expected_contract(mode, team_id, app_group_id)

    app = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleExecutable": "QuantumAIHost",
        "CFBundleIdentifier": expected["app_id"],
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": "Quantum-AI",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "1.0.0",
        "CFBundleVersion": "1",
        "LSMinimumSystemVersion": "15.0",
        "NSHighResolutionCapable": True,
        "NSPrincipalClass": "NSApplication",
        "QuantumAIServiceName": expected["service_id"],
        "QuantumAITrustedBrokerRequirement": expected["service_requirement"],
        "QuantumAITrustedHostRequirement": expected["host_requirement"],
        "QuantumAITrustedBackendRequirement": expected["backend_requirement"],
        "QuantumAITrustedKeychainClientRequirement": expected["keychain_client_requirement"],
        "QuantumAIKeychainServiceName": expected["keychain_service_id"],
        "QuantumAITrustedKeychainBrokerRequirement": expected["keychain_service_requirement"],
        "QuantumAIAppGroupIdentifier": app_group_id,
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
    approval = {
        **service_common,
        "CFBundleExecutable": "QuantumAIBroker",
        "CFBundleIdentifier": expected["service_id"],
        "CFBundleName": "Quantum-AI Approval Broker",
        "QuantumAITrustedClientRequirement": expected["host_requirement"],
    }
    keychain = {
        **service_common,
        "CFBundleExecutable": "QuantumAIKeychainBroker",
        "CFBundleIdentifier": expected["keychain_service_id"],
        "CFBundleName": "Quantum-AI Keychain Broker",
        "QuantumAITrustedClientRequirement": expected["keychain_client_requirement"],
    }

    app_info_path.write_bytes(plistlib.dumps(app, fmt=plistlib.FMT_XML, sort_keys=True))
    approval_info_path.write_bytes(plistlib.dumps(approval, fmt=plistlib.FMT_XML, sort_keys=True))
    keychain_info_path.write_bytes(plistlib.dumps(keychain, fmt=plistlib.FMT_XML, sort_keys=True))

    # Validate the serialized values too, so the exact files that will be sealed
    # into the signed app are checked before codesign runs.
    verify_bundle_metadata(
        _load_plist(str(app_info_path)),
        _load_plist(str(approval_info_path)),
        _load_plist(str(keychain_info_path)),
        mode,
        team_id,
        app_group_id,
    )


def _load_plist(path: str) -> dict[str, Any]:
    with Path(path).open("rb") as handle:
        value = plistlib.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a plist dictionary: {path}")
    return value


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    verify_only = bool(args and args[0] == "--verify-only")
    if verify_only:
        args = args[1:]

    if len(args) != 6:
        operation = "[--verify-only] "
        print(
            "usage: verify_quantum_ai_app_bundle.py "
            + operation
            + "APP_INFO APPROVAL_XPC_INFO KEYCHAIN_XPC_INFO MODE TEAM_ID APP_GROUP_ID",
            file=sys.stderr,
        )
        return 64

    app_path, approval_path, keychain_path, mode, team_id, app_group_id = args
    try:
        if verify_only:
            # Read the sealed plists after signing. Never rewrite a signed bundle:
            # changing even an identical Info.plist invalidates its code signature.
            app = _load_plist(app_path)
            approval = _load_plist(approval_path)
            keychain = _load_plist(keychain_path)
            verify_bundle_metadata(app, approval, keychain, mode, team_id, app_group_id)
        else:
            write_bundle_metadata(
                Path(app_path),
                Path(approval_path),
                Path(keychain_path),
                mode,
                team_id,
                app_group_id,
            )
    except (OSError, plistlib.InvalidFileException, ValueError) as exc:
        print(f"Quantum-AI bundle metadata validation failed: {exc}", file=sys.stderr)
        return 1

    if verify_only:
        print("PASS: signed app and XPC Info.plists match the selected release/validation trust contract.")
    else:
        print("PASS: app and XPC Info.plists generated; App Group namespace, bundle IDs and peer requirements agree.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
