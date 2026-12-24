from pathlib import Path
import plistlib
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from verify_quantum_ai_app_bundle import expected_contract, main as verify_main, verify_bundle_metadata, write_bundle_metadata


class QuantumAIAppBundleMetadataTests(unittest.TestCase):
    def make_metadata(self, mode, team_id="", app_group_id=""):
        expected = expected_contract(mode, team_id, app_group_id)
        app = {
            "CFBundleIdentifier": expected["app_id"],
            "QuantumAIBundleMode": mode,
            "QuantumAIAppGroupIdentifier": app_group_id,
            "QuantumAIServiceName": expected["service_id"],
            "QuantumAIKeychainServiceName": expected["keychain_service_id"],
            "QuantumAITrustedHostRequirement": expected["host_requirement"],
            "QuantumAITrustedBackendRequirement": expected["backend_requirement"],
            "QuantumAITrustedKeychainClientRequirement": expected["keychain_client_requirement"],
            "QuantumAITrustedBrokerRequirement": expected["service_requirement"],
            "QuantumAITrustedKeychainBrokerRequirement": expected["keychain_service_requirement"],
        }
        approval = {
            "CFBundleIdentifier": expected["service_id"],
            "CFBundleExecutable": "QuantumAIBroker",
            "CFBundlePackageType": "XPC!",
            "XPCService": {"ServiceType": "Application"},
            "QuantumAITrustedClientRequirement": expected["host_requirement"],
        }
        keychain = {
            "CFBundleIdentifier": expected["keychain_service_id"],
            "CFBundleExecutable": "QuantumAIKeychainBroker",
            "CFBundlePackageType": "XPC!",
            "XPCService": {"ServiceType": "Application"},
            "QuantumAITrustedClientRequirement": expected["keychain_client_requirement"],
        }
        return app, approval, keychain

    def test_release_writer_creates_team_pinned_app_and_xpc_plists(self):
        team = "4VLYZ6PAG2"
        group = f"{team}.com.paragonel.quantumai"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app_path = root / "Info.plist"
            approval_path = root / "broker-Info.plist"
            keychain_path = root / "keychain-Info.plist"

            write_bundle_metadata(app_path, approval_path, keychain_path, "release", team, group)

            app, approval, keychain = [
                plistlib.loads(path.read_bytes())
                for path in (app_path, approval_path, keychain_path)
            ]
            verify_bundle_metadata(app, approval, keychain, "release", team, group)
            self.assertEqual(app["QuantumAIServiceName"], f"{group}.broker")
            self.assertEqual(approval["CFBundleIdentifier"], f"{group}.broker")
            self.assertEqual(keychain["CFBundleIdentifier"], f"{group}.keychain-broker")

    def test_validation_writer_creates_app_scoped_xpc_plists(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app_path = root / "Info.plist"
            approval_path = root / "broker-Info.plist"
            keychain_path = root / "keychain-Info.plist"

            write_bundle_metadata(app_path, approval_path, keychain_path, "validation", "", "")

            app, approval, keychain = [
                plistlib.loads(path.read_bytes())
                for path in (app_path, approval_path, keychain_path)
            ]
            verify_bundle_metadata(app, approval, keychain, "validation", "", "")
            self.assertEqual(app["QuantumAIServiceName"], "com.paragonel.quantumai.broker")

    def test_validation_bundle_uses_app_scoped_service_ids_and_requirements(self):
        app, approval, keychain = self.make_metadata("validation")
        verify_bundle_metadata(app, approval, keychain, "validation", "", "")

    def test_release_bundle_uses_app_group_scoped_service_ids_and_team_pinned_requirements(self):
        team = "4VLYZ6PAG2"
        group = f"{team}.com.paragonel.quantumai"
        app, approval, keychain = self.make_metadata("release", team, group)

        self.assertEqual(app["QuantumAIServiceName"], f"{group}.broker")
        self.assertEqual(app["QuantumAIKeychainServiceName"], f"{group}.keychain-broker")
        self.assertIn(f'certificate leaf[subject.OU] = "{team}"', approval["QuantumAITrustedClientRequirement"])
        self.assertIn(f'certificate leaf[subject.OU] = "{team}"', keychain["QuantumAITrustedClientRequirement"])
        verify_bundle_metadata(app, approval, keychain, "release", team, group)

    def test_release_rejects_host_scoped_services_outside_the_app_group(self):
        team = "4VLYZ6PAG2"
        group = f"{team}.com.paragonel.quantumai"
        app, approval, keychain = self.make_metadata("release", team, group)
        app["QuantumAIServiceName"] = "com.paragonel.quantumai.broker"

        with self.assertRaisesRegex(ValueError, "QuantumAIServiceName"):
            verify_bundle_metadata(app, approval, keychain, "release", team, group)

    def test_release_rejects_unpinned_development_style_peer_requirement(self):
        team = "4VLYZ6PAG2"
        group = f"{team}.com.paragonel.quantumai"
        app, approval, keychain = self.make_metadata("release", team, group)
        approval["QuantumAITrustedClientRequirement"] = 'identifier "com.paragonel.quantumai"'

        with self.assertRaisesRegex(ValueError, "QuantumAITrustedClientRequirement"):
            verify_bundle_metadata(app, approval, keychain, "release", team, group)

    def test_verify_only_release_cli_accepts_team_pinned_metadata_without_mutating_signed_plists(self):
        team = "4VLYZ6PAG2"
        group = f"{team}.com.paragonel.quantumai"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app_path = root / "Info.plist"
            approval_path = root / "broker-Info.plist"
            keychain_path = root / "keychain-Info.plist"
            write_bundle_metadata(app_path, approval_path, keychain_path, "release", team, group)
            paths = (app_path, approval_path, keychain_path)
            before = tuple(path.read_bytes() for path in paths)

            result = verify_main([
                "--verify-only",
                str(app_path),
                str(approval_path),
                str(keychain_path),
                "release",
                team,
                group,
            ])

            self.assertEqual(result, 0)
            self.assertEqual(tuple(path.read_bytes() for path in paths), before)

    def test_build_script_uses_mode_aware_verifier_after_codesigning(self):
        builder = (ROOT / "scripts" / "build-quantum-ai-app.sh").read_text(encoding="utf-8")
        verification = builder.split('echo "[7/7] Verify bundle structure and embedded backend"', 1)[1]
        self.assertIn('verify_quantum_ai_app_bundle.py', verification)
        self.assertIn('--verify-only', verification)
        self.assertNotIn('expected_approval = app_id + ".broker"', verification)
        self.assertNotIn('assert approval["QuantumAITrustedClientRequirement"]', verification)

    def test_release_rejects_keychain_broker_that_trusts_the_host(self):
        team = "4VLYZ6PAG2"
        group = f"{team}.com.paragonel.quantumai"
        app, approval, keychain = self.make_metadata("release", team, group)
        keychain["QuantumAITrustedClientRequirement"] = app["QuantumAITrustedHostRequirement"]

        with self.assertRaisesRegex(ValueError, "QuantumAITrustedClientRequirement"):
            verify_bundle_metadata(app, approval, keychain, "release", team, group)


if __name__ == "__main__":
    unittest.main()
