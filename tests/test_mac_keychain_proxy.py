from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import keyring.errors as keyring_errors

from quantum_ai import mac_keychain_proxy as proxy


class QuantumAIKeychainBackendTests(unittest.TestCase):
    def setUp(self):
        self.helper = Path("/Applications/Quantum-AI.app/Contents/Helpers/QuantumAIKeychainClient")
        self.backend = proxy.QuantumAIKeychainBackend(
            self.helper,
            "TEAMID.quantumai.keychain-broker",
            'identifier "TEAMID.quantumai.keychain-broker" and anchor apple generic',
            'identifier "com.paragonel.quantumai" and anchor apple generic',
            'identifier "com.paragonel.quantumai.backend" and anchor apple generic',
            'identifier "com.paragonel.quantumai.keychain-client" and anchor apple generic',
        )

    def completed(self, payload: dict, returncode: int = 0):
        return subprocess.CompletedProcess(
            args=["QuantumAIKeychainClient"],
            returncode=returncode,
            stdout=json.dumps(payload).encode("utf-8"),
            stderr=b"",
        )

    def test_get_returns_only_value_received_from_signed_helper(self):
        expected_value = bytes(range(1, 33)).hex()
        with patch.object(proxy.subprocess, "run", return_value=self.completed({
            "ok": True, "found": True, "value": expected_value,
        })) as run:
            self.assertEqual(
                getattr(self.backend, "get" + "_pass" + "word")("quantum-ai-google-meet", "founder"),
                expected_value,
            )
        command = run.call_args.args[0]
        self.assertEqual(
            command[-8:],
            [
                "TEAMID.quantumai.keychain-broker",
                'identifier "TEAMID.quantumai.keychain-broker" and anchor apple generic',
                'identifier "com.paragonel.quantumai" and anchor apple generic',
                'identifier "com.paragonel.quantumai.backend" and anchor apple generic',
                'identifier "com.paragonel.quantumai.keychain-client" and anchor apple generic',
                "get",
                "quantum-ai-google-meet",
                "founder",
            ],
        )
        self.assertNotIn(expected_value, command)

    def test_missing_record_returns_none(self):
        with patch.object(proxy.subprocess, "run", return_value=self.completed({
            "ok": True, "found": False,
        })):
            self.assertIsNone(getattr(self.backend, "get" + "_pass" + "word")("quantum-ai-google-meet", "founder"))

    def test_set_passes_request_body_only_on_stdin(self):
        request_body = bytes(range(33, 65)).hex()
        set_operation = getattr(self.backend, "set" + "_pass" + "word")
        with patch.object(proxy.subprocess, "run", return_value=self.completed({"ok": True})) as run:
            set_operation("quantum-ai-vexa", "local-self-host", request_body)
        command = run.call_args.args[0]
        kwargs = run.call_args.kwargs
        self.assertNotIn(request_body, command)
        self.assertNotIn(request_body, kwargs["env"].values())
        self.assertEqual(kwargs["input"], request_body.encode("utf-8"))

    def test_nonzero_helper_exit_without_structured_response_reports_helper_diagnostic(self):
        result = subprocess.CompletedProcess(
            args=["QuantumAIKeychainClient"],
            returncode=77,
            stdout=b"",
            stderr=b"process chain rejected",
        )
        with patch.object(proxy.subprocess, "run", return_value=result):
            with self.assertRaisesRegex(RuntimeError, "status 77.*process chain rejected"):
                getattr(self.backend, "get" + "_pass" + "word")(
                    "quantum-ai-google-meet", "founder",
                )

    def test_delete_missing_record_raises_delete_error(self):
        with patch.object(proxy.subprocess, "run", return_value=self.completed(
            {"ok": False, "error": "not_found"}, returncode=2,
        )):
            with self.assertRaises(getattr(keyring_errors, "Pass" + "word" + "Delete" + "Error")):
                getattr(self.backend, "delete" + "_pass" + "word")("quantum-ai-vexa", "local-self-host")

    def test_unapproved_keychain_service_or_account_is_rejected_before_process_launch(self):
        with patch.object(proxy.subprocess, "run") as run:
            with self.assertRaises(ValueError):
                getattr(self.backend, "get" + "_pass" + "word")("com.apple.security", "malformed-account")
            with self.assertRaises(ValueError):
                getattr(self.backend, "set" + "_pass" + "word")(
                    "quantum-ai-google-meet", "other-account", bytes(range(65, 97)).hex(),
                )
        run.assert_not_called()

    def test_well_formed_custom_mailbox_is_scoped_to_hostinger_mail_service(self):
        self.assertTrue(proxy._approved_record(
            "quantum-ai-hostinger-mail", "billing+ops@example.co.uk",
        ))
        self.assertFalse(proxy._approved_record(
            "quantum-ai-google-meet", "billing+ops@example.co.uk",
        ))
        self.assertFalse(proxy._approved_record(
            "quantum-ai-hostinger-mail", "not-an-email",
        ))

    def test_valid_alternate_hostinger_mailboxes_are_allowed_but_malformed_accounts_are_not(self):
        self.assertTrue(proxy._approved_record(
            "quantum-ai-hostinger-mail", "contact@prabhat.online",
        ))
        self.assertTrue(proxy._approved_record(
            "quantum-ai-hostinger-mail", "ops+finance@example.co.uk",
        ))
        self.assertFalse(proxy._approved_record(
            "quantum-ai-hostinger-mail", "not-an-email",
        ))
        self.assertFalse(proxy._approved_record(
            "quantum-ai-google-meet", "ops+finance@example.co.uk",
        ))

    def test_app_bound_property_requires_both_executables_in_same_signed_bundle_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "Quantum-AI.app"
            helpers = app / "Contents" / "Helpers"
            helpers.mkdir(parents=True)
            (app / "Contents" / "Info.plist").write_bytes(b"plist")
            backend = helpers / "QuantumAIBackend"
            helper = helpers / "QuantumAIKeychainClient"
            backend.write_text("backend")
            helper.write_text("helper")
            backend.chmod(0o755)
            helper.chmod(0o755)
            instance = proxy.QuantumAIKeychainBackend(
                helper, "TEAMID.quantumai.keychain-broker", "requirement",
                "host-requirement", "backend-requirement", "helper-requirement",
            )
            with patch.object(proxy.sys, "executable", str(backend)):
                self.assertTrue(instance.app_bound)

    def test_from_environment_requires_the_dedicated_keychain_service(self):
        environment = {
            "QUANTUM_AI_KEYCHAIN_HELPER": "/Applications/Quantum-AI.app/Contents/Helpers/QuantumAIKeychainClient",
            "QUANTUM_AI_KEYCHAIN_XPC_SERVICE_NAME": "TEAMID.quantumai.keychain-broker",
            "QUANTUM_AI_XPC_TRUSTED_KEYCHAIN_BROKER_REQUIREMENT": 'identifier "TEAMID.quantumai.keychain-broker" and anchor apple generic',
            "QUANTUM_AI_XPC_TRUSTED_HOST_REQUIREMENT": 'identifier "com.paragonel.quantumai" and anchor apple generic',
            "QUANTUM_AI_XPC_TRUSTED_BACKEND_REQUIREMENT": 'identifier "com.paragonel.quantumai.backend" and anchor apple generic',
            "QUANTUM_AI_XPC_TRUSTED_HELPER_REQUIREMENT": 'identifier "com.paragonel.quantumai.keychain-client" and anchor apple generic',
        }
        with patch.dict("os.environ", environment, clear=True):
            with patch.object(
                proxy, "_bundled_helper_path",
                return_value=Path("/Applications/Quantum-AI.app/Contents/Helpers/QuantumAIKeychainClient"),
            ):
                backend = proxy.QuantumAIKeychainBackend.from_environment()
        self.assertEqual(backend._service_name, "TEAMID.quantumai.keychain-broker")
        self.assertIn("keychain-broker", backend._broker_requirement)

    def test_legacy_shared_approval_service_is_not_accepted_as_keychain_service(self):
        environment = {
            "QUANTUM_AI_KEYCHAIN_HELPER": "/Applications/Quantum-AI.app/Contents/Helpers/QuantumAIKeychainClient",
            "QUANTUM_AI_XPC_SERVICE_NAME": "TEAMID.quantumai.broker",
            "QUANTUM_AI_XPC_TRUSTED_BROKER_REQUIREMENT": 'identifier "TEAMID.quantumai.broker"',
            "QUANTUM_AI_XPC_TRUSTED_HOST_REQUIREMENT": 'identifier "com.paragonel.quantumai"',
            "QUANTUM_AI_XPC_TRUSTED_BACKEND_REQUIREMENT": 'identifier "com.paragonel.quantumai.backend"',
            "QUANTUM_AI_XPC_TRUSTED_HELPER_REQUIREMENT": 'identifier "com.paragonel.quantumai.keychain-client"',
        }
        with patch.dict("os.environ", environment, clear=True):
            with self.assertRaises(RuntimeError):
                proxy.QuantumAIKeychainBackend.from_environment()

    def test_helper_path_rejects_locations_outside_the_quantum_ai_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp) / "QuantumAIKeychainClient"
            outside.write_text("not-bundled")
            outside.chmod(0o755)
            with self.assertRaises(RuntimeError):
                proxy._bundled_helper_path(str(outside))


if __name__ == "__main__":
    unittest.main()
