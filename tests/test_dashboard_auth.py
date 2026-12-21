from __future__ import annotations

import base64
import json
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from quantum_ai.dashboard_auth import (
    DashboardAuthorizationError,
    DashboardRequestVerifier,
    canonical_request_bytes,
    encode_authorization_envelope,
)


class DashboardRequestVerifierTests(unittest.TestCase):
    def setUp(self):
        self.now = 1_797_884_400
        self.private_key = Ed25519PrivateKey.generate()
        public_key = self.private_key.public_key().public_bytes(
            Encoding.Raw, PublicFormat.Raw,
        )
        self.verifier = DashboardRequestVerifier(public_key, clock=lambda: self.now)
        self.body = b'{"scope":"mail"}'
        self.nonce = bytes.fromhex("00112233445566778899aabbccddeeff")

    def proof(self, *, method="POST", target="/api/refresh", body=None, issued_at=None, nonce=None):
        actual_body = self.body if body is None else body
        timestamp = self.now if issued_at is None else issued_at
        actual_nonce = self.nonce if nonce is None else nonce
        signature = self.private_key.sign(
            canonical_request_bytes(method, target, actual_body, timestamp, actual_nonce)
        )
        return encode_authorization_envelope(
            issued_at=timestamp, nonce=actual_nonce, signature=signature,
        )

    def test_accepts_valid_signed_exact_request(self):
        header = self.proof()
        result = self.verifier.verify(
            method="POST", target="/api/refresh", body=self.body, authorization=header,
        )
        self.assertEqual(result.method, "POST")
        self.assertEqual(result.target, "/api/refresh")
        self.assertEqual(result.issued_at, self.now)

    def test_rejects_replay_of_an_already_accepted_request(self):
        header = self.proof()
        args = dict(method="POST", target="/api/refresh", body=self.body, authorization=header)
        self.verifier.verify(**args)
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(**args)

    def test_rejects_body_tampering(self):
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/refresh", body=b'{"scope":"all"}',
                authorization=self.proof(),
            )

    def test_rejects_target_tampering(self):
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/attendance/revoke", body=self.body,
                authorization=self.proof(),
            )

    def test_rejects_method_tampering(self):
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="GET", target="/api/snapshot", body=b"",
                authorization=self.proof(),
            )

    def test_rejects_expired_authorization(self):
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/refresh", body=self.body,
                authorization=self.proof(issued_at=self.now - 16, nonce=b"1" * 16),
            )

    def test_rejects_future_authorization_outside_skew(self):
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/refresh", body=self.body,
                authorization=self.proof(issued_at=self.now + 3, nonce=b"2" * 16),
            )

    def test_rejects_unknown_or_wrong_method_route(self):
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/admin", body=b"",
                authorization=self.proof(),
            )

    def test_rejects_absolute_form_and_path_ambiguity(self):
        for target in ("http://127.0.0.1/api/snapshot", "//127.0.0.1/api/snapshot",
                       "/api/snapshot#fragment", "/api//snapshot"):
            with self.subTest(target=target), self.assertRaises(DashboardAuthorizationError):
                self.verifier.verify(
                    method="GET", target=target, body=b"",
                    authorization=self.proof(method="GET", target="/api/snapshot", body=b""),
                )

    def test_rejects_malformed_envelope(self):
        malformed = base64.urlsafe_b64encode(b'{"v":1,"ts":1}').decode().rstrip("=")
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/refresh", body=self.body, authorization=malformed,
            )

    def test_rejects_oversized_envelope(self):
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/refresh", body=self.body, authorization="A" * 1025,
            )

    def test_replay_cache_is_bounded_and_fails_closed(self):
        public = self.private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        verifier = DashboardRequestVerifier(public, max_nonces=1, clock=lambda: self.now)
        first = self.proof()
        verifier.verify(method="POST", target="/api/refresh", body=self.body, authorization=first)
        second_nonce = bytes.fromhex("10112233445566778899aabbccddeeff")
        second = self.proof(nonce=second_nonce)
        with self.assertRaises(DashboardAuthorizationError):
            verifier.verify(
                method="POST", target="/api/refresh", body=self.body, authorization=second,
            )

    def test_nonce_is_not_consumed_when_signature_is_invalid(self):
        header = self.proof()
        raw = base64.urlsafe_b64decode(header + "=" * (-len(header) % 4))
        envelope = json.loads(raw)
        envelope["sig"] = base64.urlsafe_b64encode(b"x" * 64).decode().rstrip("=")
        bad = base64.urlsafe_b64encode(
            json.dumps(envelope, separators=(",", ":"), sort_keys=True).encode()
        ).decode().rstrip("=")
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/refresh", body=self.body, authorization=bad,
            )
        # A different valid authorization with the same nonce can still be used once.
        self.verifier.verify(
            method="POST", target="/api/refresh", body=self.body, authorization=header,
        )


    def test_rejects_noncanonical_base64url(self):
        malformed = "%%%not-base64%%%"
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/refresh", body=self.body, authorization=malformed,
            )

    def test_rejects_duplicate_json_envelope_keys(self):
        duplicate = base64.urlsafe_b64encode(
            b'{"v":1,"v":1,"ts":1797884400,"nonce":"ABEiM0RVZneImaq7zN3u_w","sig":"'
            + b"A" * 86 + b'"}'
        ).decode().rstrip("=")
        with self.assertRaises(DashboardAuthorizationError):
            self.verifier.verify(
                method="POST", target="/api/refresh", body=self.body, authorization=duplicate,
            )

    def test_concurrent_replay_has_exactly_one_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        header = self.proof()
        barrier = Barrier(8)

        def attempt():
            barrier.wait()
            try:
                self.verifier.verify(
                    method="POST", target="/api/refresh", body=self.body, authorization=header,
                )
                return "accepted"
            except DashboardAuthorizationError:
                return "rejected"

        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(lambda _index: attempt(), range(8)))
        self.assertEqual(results.count("accepted"), 1)
        self.assertEqual(results.count("rejected"), 7)



    def test_previous_dashboard_session_proof_is_invalid_after_key_rotation(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

        old_private_key = Ed25519PrivateKey.generate()
        old_public_key = old_private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        new_private_key = Ed25519PrivateKey.generate()
        new_public_key = new_private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        old_verifier = DashboardRequestVerifier(old_public_key, clock=lambda: self.now)
        new_verifier = DashboardRequestVerifier(new_public_key, clock=lambda: self.now)
        old_nonce = bytes.fromhex("20112233445566778899aabbccddeeff")
        signature = old_private_key.sign(canonical_request_bytes(
            "POST", "/api/refresh", self.body, self.now, old_nonce,
        ))
        old_proof = encode_authorization_envelope(
            issued_at=self.now, nonce=old_nonce, signature=signature,
        )
        with self.assertRaises(DashboardAuthorizationError):
            new_verifier.verify(
                method="POST", target="/api/refresh", body=self.body,
                authorization=old_proof,
            )
        # The old key remains valid only inside the old, already-retired verifier.
        old_verifier.verify(
            method="POST", target="/api/refresh", body=self.body,
            authorization=old_proof,
        )

    def test_packaged_host_and_keychain_helper_use_embedded_xpc_service_transport(self):
        from pathlib import Path

        root = Path(__file__).parents[1]
        host = (root / "macos" / "DashboardHostPrototype" / "DashboardHost.swift").read_text()
        helper = (root / "macos" / "KeychainClient" / "KeychainClient.swift").read_text()
        broker = (root / "macos" / "CallerIsolationPrototype" / "BrokerService.swift").read_text()

        # Launchd transport is intentionally retained only for the isolated CI
        # peer-identity harness. The actual app and helper connect to their
        # embedded XPC service by the bundle service name.
        self.assertIn("connection = NSXPCConnection(serviceName: serviceName)", host)
        self.assertIn("connection = NSXPCConnection(machServiceName: serviceName, options: [])", host)
        self.assertIn("NSXPCConnection(serviceName: serviceName)", helper)
        self.assertNotIn("NSXPCConnection(machServiceName:", helper)
        self.assertIn("NSXPCListener.service()", broker)

    def test_every_literal_dashboard_api_path_is_in_the_authenticated_route_allowlist(self):
        import re
        from pathlib import Path
        from quantum_ai.dashboard_auth import PROTECTED_ROUTES
        source = (Path(__file__).parents[1] / "src" / "quantum_ai" / "dashboard.py").read_text()
        dashboard_paths = set(re.findall(r"[\"'](/api/[A-Za-z0-9_/-]+)", source))
        protected_paths = set().union(*PROTECTED_ROUTES.values())
        self.assertEqual(dashboard_paths, protected_paths)
    def test_swift_broker_route_allowlist_matches_python_verifier(self):
        import re
        from pathlib import Path
        swift = (Path(__file__).parents[1] / "macos" / "CallerIsolationPrototype" / "BrokerService.swift").read_text()
        matches = re.findall(r'"(GET|POST)":\s*\[(.*?)\]', swift, flags=re.S)
        swift_routes = {
            method: set(re.findall(r'"(/api/[^"]+)"', block))
            for method, block in matches
        }
        self.assertEqual(set(swift_routes), set(("GET", "POST")))
        self.assertEqual(swift_routes, {method: set(routes) for method, routes in __import__(
            "quantum_ai.dashboard_auth", fromlist=["PROTECTED_ROUTES"]
        ).PROTECTED_ROUTES.items()})


if __name__ == "__main__":
    unittest.main()
