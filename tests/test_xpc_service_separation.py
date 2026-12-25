from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class XPCServiceSeparationContractTests(unittest.TestCase):
    def read(self, relative: str) -> str:
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_approval_broker_does_not_export_keychain_operations(self):
        source = self.read("macos/CallerIsolationPrototype/BrokerService.swift")
        self.assertIn("final class Broker: NSObject, QuantumXPCBrokerProtocol", source)
        self.assertIn("func issueFounderApproval(", source)
        self.assertIn("func authorizeRequest(", source)
        self.assertNotIn("func keychainGet(", source)
        self.assertNotIn("func keychainSet(", source)
        self.assertNotIn("func keychainDelete(", source)
        self.assertNotIn("isApprovedKeychainRecord", source)

    def test_keychain_broker_exports_only_the_keychain_protocol_and_requires_signed_client(self):
        source = self.read("macos/CallerIsolationPrototype/KeychainBrokerService.swift")
        self.assertIn("final class KeychainBroker: NSObject, QuantumAIKeychainBrokerProtocol", source)
        self.assertIn("NSXPCInterface(with: QuantumAIKeychainBrokerProtocol.self)", source)
        self.assertIn('Bundle.main.infoDictionary?["QuantumAITrustedClientRequirement"]', source)
        self.assertIn("newConnection.setCodeSigningRequirement(trustedClientRequirement)", source)
        self.assertNotIn("listener.setConnectionCodeSigningRequirement", source)
        delegate_start = source.index("func listener(")
        requirement_at = source.index("newConnection.setCodeSigningRequirement(trustedClientRequirement)", delegate_start)
        resume_at = source.index("newConnection.resume()", delegate_start)
        self.assertLess(requirement_at, resume_at)
        self.assertNotIn("issueFounderApproval", source)
        self.assertNotIn("authorizeRequest", source)

    def test_signed_keychain_helper_validates_parent_process_chain_before_connecting(self):
        source = self.read("macos/KeychainClient/KeychainClient.swift")
        validate_at = source.index("guard validateQuantumAIProcessChain(")
        connect_at = source.index("let connection = NSXPCConnection(serviceName: serviceName)")
        self.assertLess(validate_at, connect_at)
        self.assertIn("NSXPCInterface(with: QuantumAIKeychainBrokerProtocol.self)", source)
        self.assertIn("as? QuantumAIKeychainBrokerProtocol", source)
        self.assertNotIn("as? QuantumXPCBrokerProtocol", source)

    def test_embedded_bundle_assigns_disjoint_native_host_and_helper_requirements(self):
        builder = self.read("scripts/build-quantum-ai-app.sh")
        self.assertIn('KEYCHAIN_SERVICE_BUNDLE_ID="${APP_BUNDLE_ID}.keychain-broker"', builder)
        self.assertIn("QuantumAIKeychainBroker", builder)
        self.assertIn("verify_quantum_ai_app_bundle.py", builder)
        verifier = self.read("scripts/verify_quantum_ai_app_bundle.py")
        self.assertIn('_require(approval, "QuantumAITrustedClientRequirement", expected["host_requirement"]', verifier)
        self.assertIn('_require(keychain, "QuantumAITrustedClientRequirement", expected["keychain_client_requirement"]', verifier)
        self.assertIn('_require(app, "QuantumAIKeychainServiceName", expected["keychain_service_id"]', verifier)
        self.assertIn('"$KEYCHAIN_XPC_PATH/Contents/MacOS/QuantumAIKeychainBroker"', builder)
        self.assertGreaterEqual(builder.count('codesign --force'), 8)

    def test_founder_approval_requires_trusted_main_frame_and_native_confirmation(self):
        host = self.read("macos/DashboardHostPrototype/DashboardHost.swift")
        self.assertIn("guard message.frameInfo.isMainFrame", host)
        self.assertIn("guard isTrustedLocalPage(message.frameInfo)", host)
        alert_at = host.index('alert.messageText = "Approve this consequential action once?"')
        self.assertIn("Meeting: \\(approval.meetingID)", host)
        self.assertIn("Commitment type: \\(approval.commitmentType)", host)
        self.assertIn("Exact action:", host)
        confirmation_at = host.index("guard alert.runModal() == .alertFirstButtonReturn", alert_at)
        signer_at = host.index("proxy.issueFounderApproval(", confirmation_at)
        self.assertLess(alert_at, confirmation_at)
        self.assertLess(confirmation_at, signer_at)
        self.assertIn('alert.addButton(withTitle: "Approve once")', host)
        self.assertIn('alert.addButton(withTitle: "Cancel")', host)

    def test_release_xpc_service_identifiers_remain_in_the_app_group_namespace(self):
        builder = self.read("scripts/build-quantum-ai-app.sh")
        self.assertIn('SERVICE_BUNDLE_ID="${APP_GROUP_ID}.broker"', builder)
        self.assertIn('KEYCHAIN_SERVICE_BUNDLE_ID="${APP_GROUP_ID}.keychain-broker"', builder)
        self.assertIn('SERVICE_BUNDLE_ID="${APP_BUNDLE_ID}.broker"', builder)
        self.assertIn('KEYCHAIN_SERVICE_BUNDLE_ID="${APP_BUNDLE_ID}.keychain-broker"', builder)
        self.assertIn("verify_quantum_ai_app_bundle.py", builder)

    def test_approval_broker_checks_each_incoming_connection_before_resume(self):
        source = self.read("macos/CallerIsolationPrototype/BrokerService.swift")
        self.assertIn("init(trustedClientRequirement: String)", source)
        self.assertIn("newConnection.setCodeSigningRequirement(trustedClientRequirement)", source)
        self.assertNotIn("listener.setConnectionCodeSigningRequirement", source)
        start = source.index("func listener(")
        check = source.index("newConnection.setCodeSigningRequirement(trustedClientRequirement)", start)
        resume = source.index("newConnection.resume()", start)
        self.assertLess(check, resume)

    def test_keychain_broker_checks_each_incoming_connection_before_resume(self):
        source = self.read("macos/CallerIsolationPrototype/KeychainBrokerService.swift")
        self.assertIn("init(trustedClientRequirement: String)", source)
        self.assertIn("newConnection.setCodeSigningRequirement(trustedClientRequirement)", source)
        self.assertNotIn("listener.setConnectionCodeSigningRequirement", source)
        start = source.index("func listener(")
        check = source.index("newConnection.setCodeSigningRequirement(trustedClientRequirement)", start)
        resume = source.index("newConnection.resume()", start)
        self.assertLess(check, resume)

    def test_app_group_entitlement_is_limited_to_host_and_backend(self):
        builder = self.read("scripts/build-quantum-ai-app.sh")
        self.assertIn("quantum-ai-host-backend.entitlements.plist", builder)
        self.assertNotIn("quantum-ai.entitlements.plist", builder)

        signing = builder.split('echo "[6/7] Sign nested code before the enclosing app"', 1)[1]
        signing = signing.split('echo "[7/7] Verify bundle structure and embedded backend"', 1)[0]
        commands = []
        current = ""
        for line in signing.splitlines():
            current += (" " if current else "") + line.strip()
            if current.endswith("\\"):
                current = current[:-1].rstrip()
                continue
            if current.startswith("codesign "):
                commands.append(current)
            current = ""

        self.assertGreaterEqual(len(commands), 16)
        for command in commands:
            if any(
                target in command
                for target in (
                    "$CONTENTS/Helpers/QuantumAIKeychainClient",
                    "$XPC_PATH/Contents/MacOS/QuantumAIBroker",
                    '"$XPC_PATH"',
                    "$KEYCHAIN_XPC_PATH/Contents/MacOS/QuantumAIKeychainBroker",
                    '"$KEYCHAIN_XPC_PATH"',
                )
            ):
                self.assertNotIn("--entitlements", command, command)
            elif any(
                target in command
                for target in (
                    "$CONTENTS/Helpers/QuantumAIBackend",
                    "$CONTENTS/MacOS/QuantumAIHost",
                    '"$APP_PATH"',
                )
            ):
                self.assertIn("quantum-ai-host-backend.entitlements.plist", command, command)

    def test_native_host_passes_keychain_helper_only_the_dedicated_service_contract(self):
        host = self.read("macos/DashboardHostPrototype/DashboardHost.swift")
        self.assertIn('"QUANTUM_AI_KEYCHAIN_XPC_SERVICE_NAME": keychainServiceName', host)
        self.assertIn('"QUANTUM_AI_XPC_TRUSTED_KEYCHAIN_BROKER_REQUIREMENT": keychainBrokerRequirement', host)
        self.assertNotIn('"QUANTUM_AI_XPC_SERVICE_NAME": serviceName', host)
        self.assertNotIn('"QUANTUM_AI_XPC_TRUSTED_BROKER_REQUIREMENT": trustedServiceRequirement', host)

    def test_python_keyring_adapter_uses_dedicated_service_names_only(self):
        proxy = self.read("src/quantum_ai/mac_keychain_proxy.py")
        self.assertIn('os.environ.get("QUANTUM_AI_KEYCHAIN_XPC_SERVICE_NAME", "")', proxy)
        self.assertIn('os.environ.get("QUANTUM_AI_XPC_TRUSTED_KEYCHAIN_BROKER_REQUIREMENT", "")', proxy)
        self.assertIn("stderr=subprocess.PIPE", proxy)
        self.assertIn("Signed Keychain helper exited with status", proxy)
        self.assertIn("Signed Keychain helper exceeded", proxy)
        self.assertNotIn('os.environ.get("QUANTUM_AI_XPC_SERVICE_NAME", "")', proxy)
        self.assertNotIn('os.environ.get("QUANTUM_AI_XPC_TRUSTED_BROKER_REQUIREMENT", "")', proxy)

    def test_peer_isolation_harness_selects_its_explicit_launchd_listener_mode(self):
        harness = self.read("scripts/test-macos-xpc-peer-isolation.sh")
        broker = self.read("macos/CallerIsolationPrototype/BrokerService.swift")
        self.assertIn('"ProgramArguments": [executable, service_name, requirement, "--test-launchd"]', harness)
        self.assertIn('CommandLine.arguments[3] == "--test-launchd"', broker)
        self.assertIn("listener = NSXPCListener(machServiceName: CommandLine.arguments[1])", broker)

    def test_pyinstaller_entrypoint_keeps_cli_discoverable_and_keychain_probe_read_only(self):
        entrypoint = self.read("scripts/quantum_ai_backend_entrypoint.py")
        self.assertIn("from quantum_ai.cli import main", entrypoint)
        self.assertIn("raise SystemExit(main())", entrypoint)
        self.assertIn('backend.get_password("quantum-ai-google-meet", "founder")', entrypoint)
        self.assertNotIn("backend.set_password(", entrypoint)
        self.assertNotIn("backend.delete_password(", entrypoint)

    def test_bundle_workflow_executes_signed_helper_to_keychain_read_only_probe(self):
        workflow = self.read(".github/workflows/macos-app-bundle.yml")
        host = self.read("macos/DashboardHostPrototype/DashboardHost.swift")
        entrypoint = self.read("scripts/quantum_ai_backend_entrypoint.py")
        helper = self.read("macos/KeychainClient/KeychainClient.swift")

        self.assertIn('"/usr/bin/open", "-n", "-W", os.environ["APP_PATH"], "--args"', workflow)
        self.assertIn("--test-embedded-service", workflow)
        self.assertIn("--test-keychain-xpc", workflow)
        self.assertIn("subsystem == \"com.apple.launchservices\"", workflow)
        self.assertIn("runBundledKeychainXPCProbe()", host)
        self.assertIn('process.arguments = ["--internal-keychain-health-probe"]', host)
        self.assertIn('"QUANTUM_AI_KEYCHAIN_XPC_SERVICE_NAME": serviceName', host)
        self.assertIn('"QUANTUM_AI_XPC_TRUSTED_KEYCHAIN_BROKER_REQUIREMENT": brokerRequirement', host)
        self.assertIn("get_password(\"quantum-ai-google-meet\", \"founder\")", entrypoint)
        self.assertNotIn("set_password(", entrypoint)
        self.assertNotIn("delete_password(", entrypoint)
        self.assertIn("validateQuantumAIProcessChain(", helper)
        self.assertIn("process chain accepted; connecting to helper-only XPC service", helper)
        self.assertIn("XPC connection error:", helper)
        self.assertIn("XPC Keychain request timed out after 8 seconds", helper)
        self.assertIn("NSXPCInterface(with: QuantumAIKeychainBrokerProtocol.self)", helper)
        self.assertIn("PASS: signed Keychain helper reached the helper-only XPC broker", entrypoint)

    def test_dashboard_fails_closed_after_broker_restart_requires_fresh_session(self):
        host = self.read("macos/DashboardHostPrototype/DashboardHost.swift")
        broker = self.read("macos/CallerIsolationPrototype/BrokerService.swift")
        contract = self.read("macos/Shared/BrokerContract.swift")
        self.assertIn("onBrokerFailure: @escaping (String) -> Void", host)
        self.assertIn("onBrokerFailure(message)", host)
        self.assertIn("func setDashboardSessionID(_ sessionID: String, connection: NSXPCConnection)", host)
        self.assertIn("bridge.setDashboardSessionID(sessionID, connection: connection)", host)
        production_start = host.index("private func startDashboardBackend(")
        retained_session = host.index("bridge.setDashboardSessionID(sessionID, connection: connection)", production_start)
        dashboard_launch = host.index("self.launchDashboardProcess(", retained_session)
        self.assertNotIn("connection.invalidate()", host[retained_session:dashboard_launch])
        self.assertIn("private var brokerConnection: NSXPCConnection?", host)
        self.assertIn("connection.interruptionHandler", host)
        self.assertIn('errorCode == "session_not_found"', host)
        self.assertIn("The native authorization broker restarted or became unavailable.", host)
        self.assertIn("Quit and relaunch Quantum-AI to establish a fresh authenticated dashboard session.", host)
        self.assertIn("self?.failStartup(", host)
        self.assertIn("sessionSigningKeys", broker)
        self.assertIn('reply(nil, "session_not_found")', broker)
        self.assertIn("BROKER_UPGRADE_TEST", broker)
        self.assertIn("sessionID: String", contract)
        harness = self.read("scripts/test-macos-xpc-peer-isolation.sh")
        self.assertIn("SERVICE_V1_BACKUP", harness)
        self.assertIn("SERVICE_V2_PATH", harness)
        self.assertIn("quantum-ai-xpc-peer-authorized-v2", harness)
        self.assertIn("signed broker upgrade and rollback both rotated session keys", harness)

    def test_xpc_harness_restarts_crashed_broker_and_rejects_stale_session_proof(self):
        harness = self.read("scripts/test-macos-xpc-peer-isolation.sh")
        self.assertIn('launchctl kill SIGKILL "$DOMAIN/$LABEL"', harness)
        self.assertIn("RESTART_PROOF_JSON", harness)
        self.assertIn('verify_signature(after["public_key"], before)', harness)
        self.assertIn("A pre-crash proof signature remained valid under the restarted broker", harness)
        self.assertIn("launchd restarted the broker and it issued a fresh Ed25519 session key", harness)

    def test_swift_package_builds_two_distinct_xpc_service_executables(self):
        package = self.read("macos/Package.swift")
        self.assertIn('.executable(name: "QuantumAIBroker", targets: ["QuantumAIBroker"])', package)
        self.assertIn('.executable(name: "QuantumAIKeychainBroker", targets: ["QuantumAIKeychainBroker"])', package)
        self.assertIn('sources: ["BrokerService.swift"]', package)
        self.assertIn('sources: ["KeychainBrokerService.swift"]', package)


    def test_keychain_helper_diagnostics_use_swift_interpolation_and_newline_escapes(self):
        source = self.read("macos/KeychainClient/KeychainClient.swift")
        self.assertIn(r"process chain.\\n", source)
        self.assertIn(r"helper-only XPC service.\\n", source)
        self.assertIn(r"XPC connection error: \\(String(describing: error)).\\n", source)
        self.assertNotIn(r"process chain.\\\\n", source)
        self.assertNotIn(r"helper-only XPC service.\\\\n", source)
        self.assertNotIn(r"error)).\\\\n", source)


if __name__ == "__main__":
    unittest.main()
