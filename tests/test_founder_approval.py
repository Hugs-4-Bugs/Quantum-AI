from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from quantum_ai.audit_ledger import AppendOnlyAuditLedger
from quantum_ai.founder_approval import (
    FounderApprovalReceiptError,
    FounderApprovalVerifier,
    canonical_approval_bytes,
    evidence_from_receipt,
)
from quantum_ai.policy import (
    Delegation, FounderApprovalEvidence, GateDecision, MeetingMode, may_make_commitment,
)
from quantum_ai.evidence_pipeline import MeetingEvidencePipeline
from quantum_ai.meeting_runtime import ConsentState, MeetingRuntime
from quantum_ai.meeting_supervisor import MeetingCaptureSupervisor


class FounderApprovalVerifierTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.root.chmod(0o700)
        self.audit = AppendOnlyAuditLedger(self.root / "audit.jsonl")
        self.private = Ed25519PrivateKey.generate()
        self.public = self.private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        self.principal = "uid:" + str(os.getuid()) if hasattr(os, "getuid") else "founder-test"
        self.verifier = FounderApprovalVerifier(
            self.public,
            founder_principal=self.principal,
            audit_ledger=self.audit,
            delegation_id="delegation-test",
            clock=lambda: self.now.timestamp(),
        )

    def evidence(self, *, meeting_id="meet-123", kind="pricing", summary="Offer up to USD 500 discount.", approved_at=None, principal=None, nonce=None, approval_id=None):
        approved_at = approved_at or self.now
        nonce = nonce or os.urandom(16)
        digest = hashlib.sha256(summary.strip().encode("utf-8")).hexdigest()
        evidence = FounderApprovalEvidence(
            approval_id=approval_id or str(uuid.uuid4()),
            meeting_id=meeting_id,
            commitment_type=kind,
            approved_at=approved_at,
            founder_principal=principal or self.principal,
            action_digest=digest,
            nonce=nonce,
        )
        signature = self.private.sign(canonical_approval_bytes(evidence))
        return FounderApprovalEvidence(
            approval_id=evidence.approval_id,
            meeting_id=evidence.meeting_id,
            commitment_type=evidence.commitment_type,
            approved_at=evidence.approved_at,
            founder_principal=evidence.founder_principal,
            action_digest=evidence.action_digest,
            nonce=evidence.nonce,
            signature=signature,
        )

    def test_valid_native_signed_receipt_is_accepted_once_and_audited(self):
        summary = "Offer up to USD 500 discount."
        evidence = self.evidence(summary=summary)
        result = may_make_commitment(
            "pricing",
            meeting_id="meet-123",
            founder_approval=evidence,
            approval_verifier=self.verifier,
            action_summary=summary,
            now=self.now,
        )
        self.assertEqual(result.decision, GateDecision.ALLOW)
        replay = may_make_commitment(
            "pricing",
            meeting_id="meet-123",
            founder_approval=evidence,
            approval_verifier=self.verifier,
            action_summary=summary,
            now=self.now,
        )
        self.assertEqual(replay.decision, GateDecision.BLOCK)
        count, _, rows = self.audit.read_recent(limit=10)
        self.assertEqual(count, 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["event_type"], "founder_approval.consumed")
        self.assertNotIn(summary, self.audit.path.read_text(encoding="utf-8"))

    def test_receipt_replay_is_blocked_after_verifier_reconstruction(self):
        summary = "Offer up to USD 500 discount."
        evidence = self.evidence(summary=summary)
        self.assertTrue(self.verifier(evidence))
        restarted_verifier = FounderApprovalVerifier(
            self.public,
            founder_principal=self.principal,
            audit_ledger=self.audit,
            delegation_id="delegation-test",
            clock=lambda: self.now.timestamp(),
        )
        self.assertFalse(restarted_verifier(evidence))
        self.assertEqual(self.audit.verify()[0], 1)

    def test_receipt_cannot_be_reused_for_another_action_summary(self):
        evidence = self.evidence()
        result = may_make_commitment(
            "pricing", meeting_id="meet-123", founder_approval=evidence,
            approval_verifier=self.verifier,
            action_summary="Offer an unlimited discount.",
            now=self.now,
        )
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertEqual(self.audit.verify()[0], 0)
        correct = may_make_commitment(
            "pricing", meeting_id="meet-123", founder_approval=evidence,
            approval_verifier=self.verifier,
            action_summary="Offer up to USD 500 discount.",
            now=self.now,
        )
        self.assertEqual(correct.decision, GateDecision.ALLOW)

    def test_tampered_signature_wrong_principal_and_expired_receipts_fail(self):
        evidence = self.evidence()
        tampered = FounderApprovalEvidence(
            approval_id=evidence.approval_id, meeting_id=evidence.meeting_id,
            commitment_type=evidence.commitment_type, approved_at=evidence.approved_at,
            founder_principal=evidence.founder_principal, action_digest=evidence.action_digest,
            nonce=evidence.nonce, signature=bytes([evidence.signature[0] ^ 1]) + evidence.signature[1:],
        )
        self.assertFalse(self.verifier(tampered))
        wrong_principal = self.evidence(principal="uid:other-user")
        self.assertFalse(self.verifier(wrong_principal))
        expired = self.evidence(approved_at=self.now - timedelta(minutes=6))
        self.assertFalse(self.verifier(expired))
        self.assertEqual(self.audit.verify()[0], 0)

    def test_receipt_parser_rejects_unknown_fields_and_noncanonical_encoding(self):
        evidence = self.evidence()
        import base64
        def enc(value):
            return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")
        payload = {
            "approval_id": evidence.approval_id,
            "meeting_id": evidence.meeting_id,
            "commitment_type": evidence.commitment_type,
            "action_digest": evidence.action_digest,
            "founder_principal": evidence.founder_principal,
            "approved_at": int(evidence.approved_at.timestamp()),
            "nonce": enc(evidence.nonce),
            "signature": enc(evidence.signature),
        }
        parsed = evidence_from_receipt(payload)
        self.assertEqual(parsed, evidence)
        invalid = dict(payload, unexpected="field")
        with self.assertRaises(FounderApprovalReceiptError):
            evidence_from_receipt(invalid)
        invalid = dict(payload, nonce=payload["nonce"] + "A")
        with self.assertRaises(FounderApprovalReceiptError):
            evidence_from_receipt(invalid)

    def test_capture_only_supervisor_never_authorizes_even_a_valid_native_receipt(self):
        summary = "Offer up to USD 500 discount."
        evidence = self.evidence(summary=summary)
        import base64
        def enc(value):
            return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")
        receipt = {
            "approval_id": evidence.approval_id,
            "meeting_id": evidence.meeting_id,
            "commitment_type": evidence.commitment_type,
            "action_digest": evidence.action_digest,
            "founder_principal": evidence.founder_principal,
            "approved_at": int(evidence.approved_at.timestamp()),
            "nonce": enc(evidence.nonce),
            "signature": enc(evidence.signature),
        }
        delegation = Delegation(
            delegation_id="capture-only-approval-test",
            meeting_id="meet-123",
            platform="google_meet",
            mode=MeetingMode.CAPTURE_ONLY,
            issued_at=self.now - timedelta(seconds=1),
            expires_at=self.now + timedelta(minutes=30),
            founder_principal="founder",
            authority_profile="capture-only",
        )
        runtime = MeetingRuntime(
            delegation,
            now=lambda: self.now,
            founder_approval_verifier=self.verifier,
        )
        runtime.begin_disclosure()
        runtime.disclosure_delivered()
        runtime.record_consent(ConsentState.GRANTED)
        pipeline = MeetingEvidencePipeline("meet-123")
        pipeline.grant_consent()
        supervisor = MeetingCaptureSupervisor(
            client=object(),
            runtime=runtime,
            pipeline=pipeline,
            meeting_url="https://meet.google.com/abc-defg-hij",
            meeting_started_at=self.now,
            audit_ledger=self.audit,
            delegation_id=delegation.delegation_id,
        )
        supervisor._started = True
        supervisor._remote_joined = True
        result = supervisor.request_commitment(
            commitment_type="pricing",
            action_summary=summary,
            native_receipt=receipt,
        )
        self.assertEqual(result.decision, GateDecision.BLOCK)
        self.assertIn("CAPTURE_ONLY", result.reason)
        count, _, events = self.audit.read_recent(limit=10)
        self.assertEqual(count, 1)
        self.assertEqual(events[0]["event_type"], "commitment.blocked")
        # The policy rejects before consuming the receipt or executing any action.
        self.assertEqual(supervisor.runtime.snapshot().state.value, "active")

    def test_missing_public_key_or_audit_ledger_fails_closed(self):
        evidence = self.evidence()
        self.assertFalse(FounderApprovalVerifier(None, audit_ledger=self.audit)(evidence))
        self.assertFalse(FounderApprovalVerifier(self.public, founder_principal=self.principal)(evidence))


if __name__ == "__main__":
    unittest.main()
